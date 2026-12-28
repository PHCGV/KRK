"""Import a publisher's authorized UTF-8 lyric or caption file."""
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
from ipaddress import ip_address
from pathlib import Path
import os
import socket
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from krk_lab.storage import digest, write_json
from krk_lab.media import probe
from reference_files import parse_caption_text


MAX_BYTES = 512 * 1024
FORMATS = {'.txt', '.lrc', '.elrc', '.srt', '.vtt', '.ttml'}


def https_url(value):
    url = urlsplit(value)
    if (url.scheme != 'https' or not url.hostname or url.username is not None or url.password is not None
            or url.port not in (None, 443) or url.fragment or url.query
            or any(ord(c) <= 32 or ord(c) == 127 or c == '\\' for c in value)):
        raise ValueError('Informe um link HTTPS direto, sem credenciais nem parâmetros privados.')
    return url


def _connect_public(host, timeout):
    last_error = None
    for family, kind, protocol, _, address in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        ip = ip_address(address[0])
        if not ip.is_global or ip.is_multicast:
            continue
        connection = socket.socket(family, kind, protocol)
        try:
            connection.settimeout(timeout)
            connection.connect(address)
            return connection
        except OSError as error:
            last_error = error
            connection.close()
    raise ValueError('O link precisa levar a um servidor público acessível.') from last_error


class _PublicHTTPS(HTTPSConnection):
    def connect(self):
        # Use the checked address directly while validating TLS against the source hostname.
        self.sock = _connect_public(self.host, self.timeout)
        try:
            self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)
        except OSError:
            self.sock.close()
            raise


def download_caption(url, *, connection_factory=_PublicHTTPS):
    connection = connection_factory(url.hostname, timeout=15)
    try:
        connection.request('GET', url.path or '/', headers={'User-Agent': 'KRK (local caption import)'})
        with connection.getresponse() as response:
            if response.status != 200 or response.getheader('Content-Type', '').split(';')[0].strip().lower() == 'text/html':
                raise ValueError('O endereço precisa entregar o arquivo diretamente, sem página nem redirecionamento.')
            return response.read(MAX_BYTES + 1)
    except (OSError, HTTPException) as error:
        raise ValueError('Não foi possível obter a legenda pela conexão HTTPS.') from error
    finally:
        connection.close()


def import_official_lyrics(recording, root, *, source, permission, asset=None, replace=False):
    url = https_url(source)
    extension = Path(asset if asset is not None else url.path).suffix.lower()
    if extension not in FORMATS or not 0 < len(permission.strip()) <= 500 or any(ord(c) < 32 for c in permission):
        raise ValueError('Informe a autorização de uso e um arquivo TXT, LRC, ELRC, SRT, VTT ou TTML.')
    managed = Path(root)
    identity = digest(recording)
    duration = probe(recording)['duration']
    if asset is None:
        data = download_caption(url)
    else:
        with Path(asset).open('rb') as stream:
            data = stream.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Arquivo vazio ou acima de 512 KiB.')
    text = data.decode('utf-8-sig').strip()
    if not text or '\x00' in text or text.lower().startswith(('<!doctype html', '<html')):
        raise ValueError('O arquivo precisa conter letra ou legenda UTF-8.')
    cues = []
    if extension != '.txt':
        parsed = parse_caption_text(text, extension, duration)
        cues = [{'text': line['surface'], 'start': line['start'], 'end': line['end'],
                 'end_inferred': line.get('end_inferred', False)} for line in parsed['lines']]
        text = '\n'.join(cue['text'] for cue in cues)
    if len(text.encode('utf-8')) > MAX_BYTES or len(cues) > 3000:
        raise ValueError('A legenda ultrapassa o tamanho aceito pelo catálogo.')
    if digest(recording) != identity:
        raise ValueError('A gravação mudou durante a importação.')
    entry = {'schema': 'krk.official-lyrics/v1', 'source_sha256': identity, 'duration': duration,
             'source': source, 'authorization': permission.strip(), 'asset_sha256': sha256(data).hexdigest(),
             'text': text, 'cues': cues}
    managed.mkdir(parents=True, exist_ok=True)
    path = managed / f'{identity}.official.json'
    if replace:
        write_json(path, entry)
    else:
        with TemporaryDirectory(prefix='.official-', dir=managed) as scratch:
            temporary = Path(scratch) / path.name
            write_json(temporary, entry)
            try:
                os.link(temporary, path)
            except FileExistsError as error:
                raise ValueError('Já existe uma legenda oficial para esta gravação.') from error
    return path, entry
