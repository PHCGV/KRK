"""Explicit, project-local model acquisition. Never called during inference."""
import hashlib
import json
import os
import shutil
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

from .storage import digest

UVR_HASH_BYTES = 10_000 * 1024


def uvr_model_hash(path):
    """Return UVR's model identifier: MD5 of the last 10 MiB (or the whole file)."""
    path = Path(path)
    with path.open('rb') as stream:
        stream.seek(max(0, path.stat().st_size - UVR_HASH_BYTES))
        hasher = hashlib.md5(usedforsecurity=False)
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def validate_url(url):
    parsed = urllib.parse.urlsplit(url)
    hosts = {'huggingface.co', 'github.com', 'api.github.com', 'raw.githubusercontent.com',
             'release-assets.githubusercontent.com', 'cdn-lfs.huggingface.co', 'cdn-lfs.hf.co',
             'us.aws.cdn.hf.co', 'us.gcp.cdn.hf.co', 'cdn-lfs-us-1.hf.co', 'cdn-lfs-eu-1.hf.co',
             'cas-server.xethub-eu.hf.co', 'transfer.xethub-eu.hf.co'}
    if (parsed.scheme != 'https' or parsed.username or parsed.password or parsed.port not in {None, 443}
        or not (parsed.hostname in hosts or (parsed.hostname or '').endswith('.xethub.hf.co'))):
        raise ValueError('Model downloads require an allowlisted HTTPS origin')


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(request, fp, code, message, headers, newurl)


def open_url(url):
    validate_url(url)
    request = urllib.request.Request(url, headers={'User-Agent': 'krk-stage1-model-setup'})
    return urllib.request.build_opener(Redirects()).open(request, timeout=60)


def fetch(url, target, *, sha256=None, uvr_md5=None, size=None, git_sha1=None, opener=open_url):
    validate_url(url)
    target = Path(target)
    if size is not None and (size <= 0 or size > 4_000_000_000):
        raise ValueError('Invalid model resource size')
    def verify(path):
        if size is not None and path.stat().st_size != size:
            raise ValueError(f'Unexpected resource size: {target.name}')
        actual = digest(path)
        if sha256 and actual != sha256:
            raise ValueError(f'Model checksum mismatch: {target.name}')
        if uvr_md5 and uvr_model_hash(path) != uvr_md5:
            raise ValueError(f'UVR model hash mismatch: {target.name}')
        if git_sha1:
            hasher = hashlib.sha1(f'blob {path.stat().st_size}\0'.encode())
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    hasher.update(block)
            if hasher.hexdigest() != git_sha1:
                raise ValueError(f'Model Git blob mismatch: {target.name}')
        return actual
    if target.exists():
        return verify(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    for partial in sorted(target.parent.glob('*.download.partial')):
        if partial.is_symlink() or not partial.is_file():
            continue
        try:
            verify(partial)
        except (OSError, ValueError):
            continue
        try:
            os.link(partial, target)
        except FileExistsError:
            return verify(target)
        partial.unlink(missing_ok=True)
        return verify(target)
    if shutil.disk_usage(target.parent).free < (size or 10_000_000) + 100_000_000:
        raise OSError('Insufficient free space for model resource')
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix='.download.partial', delete=False) as stream:
        temporary = Path(stream.name)
        with opener(url) as response:
            count = 0
            while block := response.read(1024 * 1024):
                count += len(block)
                if count > (size or 2_000_000_000):
                    raise ValueError('Download exceeded expected size')
                stream.write(block)
        stream.flush()
        os.fsync(stream.fileno())
    actual = verify(temporary)
    # Leave failed partial files for diagnosis; never replace a valid artifact.
    # Atomic no-replace publication: rename() could overwrite a file created
    # between an existence check and publication on POSIX.
    os.link(temporary, target)
    temporary.unlink()
    return actual
