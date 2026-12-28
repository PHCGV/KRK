"""Explicit, provenance-preserving lyrics providers for experimental preparation.

The providers return text only after the caller identifies the exact recording.
They never claim copyright authorization or independent correctness.
"""
from html.parser import HTMLParser
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class LyricsSourceError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class _GeniusParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self._depth = 0
        self._capture = False
        self._parts = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'div' and attributes.get('data-lyrics-container') == 'true':
            self._capture = True
            self._depth = 1
            self._parts = []
        elif self._capture and tag == 'div':
            self._depth += 1
        if self._capture and tag == 'br':
            self._parts.append('\n')

    def handle_startendtag(self, tag, attrs):
        if self._capture and tag == 'br':
            self._parts.append('\n')

    def handle_endtag(self, tag):
        if not self._capture:
            return
        if tag != 'div':
            return
        self._depth -= 1
        if self._depth == 0:
            self.blocks.append(''.join(self._parts))
            self._capture = False
            self._parts = []

    def handle_data(self, data):
        if self._capture:
            self._parts.append(data)


def _clean_blocks(blocks):
    lines = []
    started = False
    for block in blocks:
        for raw in block.splitlines():
            line = ' '.join(raw.split())
            if not line:
                continue
            # Genius puts contributor controls and the page title in the first block.
            if not started and not line.startswith('['):
                continue
            if line.startswith('['):
                started = True
                continue
            if line in {'Translations', 'Romanization', 'English', 'Português'}:
                continue
            lines.append(line)
    return '\n'.join(lines)


def _validate_source(url):
    parsed = urlsplit(url.strip())
    if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise LyricsSourceError('unsupported-source', 'A fonte de letras precisa usar HTTPS sem credenciais.')
    host = (parsed.hostname or '').lower()
    if host == 'genius.com':
        return 'genius'
    if host == 'www.uta-net.com':
        return 'uta-net'
    raise LyricsSourceError('unsupported-source', 'Fonte de letras não allowlisted.')


def parse_lyrics_document(url, document):
    provider = _validate_source(url)
    if provider == 'genius':
        parser = _GeniusParser()
        parser.feed(document)
        text = _clean_blocks(parser.blocks)
    else:
        # Uta-Net exposes the lyric lines in the page body. Keep extraction
        # conservative: callers may still review/edit the resulting text.
        from html import unescape
        import re
        match = re.search(r'<div[^>]+class="(?:medium|song-title|hiragana)[^"]*"[^>]*>(.*?)</div>', document, re.S)
        text = unescape(re.sub(r'<br\s*/?>', '\n', re.sub(r'<[^>]+>', '', match.group(1)))) if match else ''
        text = '\n'.join(' '.join(line.split()) for line in text.splitlines() if line.strip())
    if not text or len(text) > 100_000:
        raise LyricsSourceError('lyrics-unavailable', 'A fonte não apresentou texto de letra utilizável.')
    return {'provider': provider, 'url': url.strip(), 'text': text,
            'authorized': False,
            'conditions': 'Texto consultado para uso pessoal experimental; direitos permanecem com os titulares; revisão de autorização e precisão pendente.'}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, newurl):
        raise LyricsSourceError('source-redirected', 'A fonte redirecionou a consulta; confirme a URL antes de continuar.')


def fetch_lyrics(url, *, opener=None):
    provider = _validate_source(url)
    if provider == 'uta-net':
        # Uta-Net's terms do not grant automated extraction or caching. Keep
        # the parser available for user-provided, already-authorized exports,
        # but never fetch the page from the product.
        raise LyricsSourceError(
            'provider-restricted',
            'A fonte Uta-Net não autoriza raspagem ou cache automatizado; forneça um texto autorizado localmente.',
        )
    if opener is None:
        opener = build_opener(_NoRedirect)
    try:
        request = Request(url.strip(), headers={'User-Agent': 'KRK/0.2 (personal local catalog)'})
        with opener.open(request, timeout=20) as response:
            document = response.read(2_000_001)
    except LyricsSourceError:
        raise
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        raise LyricsSourceError('source-unavailable', f'Não foi possível consultar a fonte {provider}.') from error
    if len(document) > 2_000_000:
        raise LyricsSourceError('response-too-large', 'A resposta da fonte de letras excede o limite local.')
    try:
        decoded = document.decode('utf-8')
    except UnicodeDecodeError as error:
        raise LyricsSourceError('invalid-response', 'A fonte de letras não retornou UTF-8 válido.') from error
    return parse_lyrics_document(url, decoded)


def write_manifest(result, manifest_path, text_path, *, source_sha256):
    """Write a text-only manifest atomically through the existing storage helper."""
    from krk_lab.storage import write_json
    text_path.write_text(result['text'] + '\n', encoding='utf-8')
    manifest = {'schema': 'krk.stage1/v1', 'kind': 'lyrics', 'authorized': result['authorized'],
                'source': result['url'], 'provider': result['provider'],
                'conditions': result['conditions'], 'source_sha256': source_sha256,
                'text_file': text_path.name}
    write_json(manifest_path, manifest)
    return manifest
