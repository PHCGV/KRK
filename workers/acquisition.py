"""Public identification and explicit YouTube acquisition; no account credentials."""
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request


class SourceError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def parse_link(url):
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port not in (None, 443):
            raise ValueError()
        host, parts = parsed.hostname, [part for part in parsed.path.split('/') if part]
        if host in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be'}:
            video = (parts[0] if parts and host == 'youtu.be' else
                     parts[1] if len(parts) == 2 and parts[0] in {'shorts', 'live'} else
                     parse_qs(parsed.query).get('v', [''])[0] if parts == ['watch'] else '')
            if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video):
                raise SourceError('collection-not-supported', 'Selecione o link de uma gravação do YouTube, não uma coleção.')
            return {'provider': 'youtube', 'id': video, 'url': 'https://www.youtube.com/watch?v=' + video}
        if host == 'open.spotify.com':
            if parts and re.fullmatch(r'intl-[a-z]{2}', parts[0]):
                parts = parts[1:]
            if len(parts) != 2 or parts[0] != 'track' or not re.fullmatch(r'[A-Za-z0-9]{22}', parts[1]):
                raise SourceError('collection-not-supported', 'Use o link de uma faixa do Spotify.')
            return {'provider': 'spotify', 'id': parts[1], 'url': 'https://open.spotify.com/track/' + parts[1]}
        if host == 'music.apple.com' and len(parts) >= 3 and re.fullmatch(r'[a-z]{2}', parts[0]):
            track = parse_qs(parsed.query).get('i', [''])[0] if parts[1] == 'album' else parts[-1] if parts[1] == 'song' else ''
            if not re.fullmatch(r'\d+', track):
                raise SourceError('collection-not-supported', 'Selecione uma faixa específica do Apple Music.')
            return {'provider': 'apple', 'id': track, 'country': parts[0], 'url': url.strip()}
    except SourceError:
        raise
    except (ValueError, AttributeError):
        pass
    raise SourceError('unsupported-link', 'Link não suportado. Use uma faixa HTTPS do YouTube, Spotify ou Apple Music.')


def classify_error(message):
    value = message.lower()
    if any(word in value for word in ('429', '403', 'sign in', 'login', 'bot', 'age-restricted', 'geo')):
        return 'access-limited'
    if any(word in value for word in ('unavailable', '404', 'private video', 'removed', 'not found')):
        return 'source-unavailable'
    if any(word in value for word in ('timeout', 'timed out')):
        return 'timeout'
    if any(word in value for word in ('interrupt', 'cancel')):
        return 'download-interrupted'
    return 'network-error'


MESSAGES = {
    'access-limited': 'A fonte limitou o acesso. Tente mais tarde ou use um arquivo local.',
    'source-unavailable': 'A gravação está indisponível. Escolha outra fonte.',
    'timeout': 'A fonte demorou demais para responder. Tente novamente.',
    'download-interrupted': 'O download foi interrompido. Você pode tentar novamente.',
    'network-error': 'Falha de conexão com a fonte. Confira a rede e tente novamente.',
}


def candidate(info):
    url = parse_link('https://www.youtube.com/watch?v=' + str(info.get('id', '')))['url']
    title = str(info.get('title') or 'Título não informado')[:500]
    apparent = []
    for expression, label in [(r'\blive\b|ao vivo|ライブ', 'ao vivo'), (r'\bcover\b|歌ってみた', 'cover'),
                              (r'remix', 'remix'), (r'instrumental|karaoke|カラオケ', 'instrumental/karaokê')]:
        if re.search(expression, title, re.I):
            apparent.append(label)
    seconds = info.get('duration')
    if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds <= 0:
        seconds = None
    return {'url': url, 'title': title, 'artist': info.get('artist'),
        'channel': info.get('channel') or info.get('uploader'), 'duration': seconds,
        'version': ', '.join(apparent) + ' (aparente)' if apparent else 'Versão não identificada'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SourceError('access-limited', 'O provedor redirecionou a consulta pública; complete a identificação.')


def public_json(url):
    # Callers construct only two fixed, public provider endpoints; never user URLs.
    with build_opener(NoRedirect).open(Request(url, headers={'User-Agent': 'KRK/0.2 (local music catalog)'}), timeout=20) as response:
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise SourceError('invalid-response', 'Resposta excessiva do provedor.')
        return json.loads(data)


def public_identity(source):
    if source['provider'] == 'spotify':
        data = public_json('https://open.spotify.com/oembed?' + urlencode({'url': source['url']}))
        return {'title': data.get('title'), 'artist': None, 'provider': 'spotify-oembed'}
    data = public_json('https://itunes.apple.com/lookup?' + urlencode({'id': source['id'], 'country': source['country'], 'entity': 'song'}))
    for item in data.get('results', []):
        if str(item.get('trackId')) == source['id'] and item.get('kind') == 'song':
            return {'title': item.get('trackName'), 'artist': item.get('artistName'),
                    'duration': item.get('trackTimeMillis', 0) / 1000, 'provider': 'itunes-lookup'}
    return {'title': None, 'artist': None, 'provider': 'itunes-lookup'}


def youtube_info(target, config, download=False, video=False):
    import yt_dlp
    node = config.get('acquisition', {}).get('node') or shutil.which('node')
    if not node:
        raise SourceError('missing-runtime', 'Instale Node.js 22 ou superior para consultar o YouTube.')
    options = {'quiet': True, 'no_warnings': False, 'noplaylist': True,
        'socket_timeout': 20, 'retries': 2, 'fragment_retries': 2,
        'extractor_retries': 2, 'cachedir': False, 'overwrites': False,
        'js_runtimes': {'node': {'path': node}}, 'remote_components': set(),
        'outtmpl': str(Path.cwd() / 'source.%(ext)s'),
        'format': 'bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/best' if video else 'bestaudio/best',
        'merge_output_format': 'mp4', 'max_filesize': 1024 * 1024 * 1024,
        'extract_flat': 'in_playlist' if not download else False}
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            result = downloader.extract_info(target, download=download)
        if not result:
            raise SourceError('source-unavailable', MESSAGES['source-unavailable'])
        return result
    except SourceError:
        raise
    except Exception as error:
        code = classify_error(str(error))
        raise SourceError(code, MESSAGES[code]) from error


def identify(job):
    source = parse_link(job['url']) if job.get('url') else None
    provided = {field: str(job.get(field) or '').strip() for field in ('title', 'artist')}
    identity, provider_error = {}, None
    # A user-supplied YouTube fallback still preserves the initial Spotify/Apple URL.
    fallback = parse_link(job['youtube_url']) if job.get('youtube_url') else None
    if fallback and fallback['provider'] != 'youtube':
        raise SourceError('unsupported-link', 'A fonte alternativa precisa ser uma gravação do YouTube.')
    direct = fallback or (source if source and source['provider'] == 'youtube' else None)
    if source and source['provider'] != 'youtube':
        try:
            identity = public_identity(source)
        except Exception as error:
            provider_error = getattr(error, 'code', classify_error(str(error)))
    title, artist = (provided[field] or identity.get(field) or '' for field in ('title', 'artist'))
    result = {'requested': source, 'provided': provided, 'public_identity': identity,
        'provider_error': provider_error, 'candidates': [], 'status': 'identification-incomplete',
        'message': 'Complete o título/artista ou indique o YouTube correspondente para procurar gravações.'}
    if not direct and not title:
        return result
    info = youtube_info(direct['url'] if direct else 'ytsearch5:' + title + ' ' + artist, job['config'])
    candidates = []
    for entry in info.get('entries', [info]):
        if not entry or entry.get('is_live'):
            continue
        try:
            item = candidate(entry)
        except SourceError:
            continue
        if item['url'] not in {value['url'] for value in candidates}:
            candidates.append(item)
    result.update(candidates=candidates, status='awaiting-confirmation' if candidates else 'no-match',
        message='Confira intérprete, duração e versão antes de confirmar.' if candidates else 'Nenhuma gravação encontrada. Refine o título/artista ou indique o link do YouTube.')
    return result


def download(job):
    from krk_lab.media import command, decode, probe
    from krk_lab.storage import write_json
    source = parse_link(job['confirmed']['url'])
    if source['provider'] != 'youtube':
        raise SourceError('unsupported-link', 'Somente áudio confirmado do YouTube pode ser obtido.')
    expected = job['confirmed'].get('duration')
    if expected and expected > job['config'].get('acquisition', {}).get('max_duration_seconds', 3600):
        raise SourceError('duration-limit', 'A gravação excede o limite de uma hora para importação por link.')
    if shutil.disk_usage(Path.cwd()).free < 512 * 1024 * 1024:
        raise SourceError('no-space', 'Libere pelo menos 512 MB para iniciar o download.')
    info = youtube_info(source['url'], job['config'], download=True, video=job.get('video', False))
    if info.get('id') != source['id'] or info.get('is_live'):
        raise SourceError('recording-changed', 'A fonte não corresponde mais à gravação confirmada.')
    files = [path for path in Path.cwd().glob('source.*') if path.suffix not in {'.part', '.ytdl', '.json'}]
    if len(files) != 1:
        raise SourceError('download-interrupted', MESSAGES['download-interrupted'])
    audio, video = files[0], None
    if job.get('video'):
        video = Path('video.mp4')
        command(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(audio), '-map', '0:v:0', '-map', '0:a:0',
                 '-c:v', 'copy', '-c:a', 'aac', '-movflags', '+faststart', '-n', str(video)])
        extracted = Path('audio.m4a')
        command(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-vn', '-c:a', 'copy', '-n', str(extracted)])
        audio = extracted
    media = probe(audio)
    decode(audio)
    if expected and abs(media['duration'] - expected) > max(2, expected * .03):
        raise SourceError('recording-changed', 'A duração obtida não corresponde à gravação confirmada.')
    import importlib.metadata
    versions = {name: importlib.metadata.version(name) for name in ('yt-dlp', 'yt-dlp-ejs')}
    node = job['config'].get('acquisition', {}).get('node') or shutil.which('node')
    versions['node'] = subprocess.check_output([node, '--version'], text=True, timeout=10).strip()
    result = {'audio': audio.name, 'video': str(video) if video else None,
        'source': source, 'confirmed': candidate(info), 'versions': versions,
        'license': info.get('license'), 'conditions': 'Disponibilidade da fonte não substitui autorização de uso; origem preservada.',
        'media': media}
    write_json(Path('source.json'), result)
    return result
