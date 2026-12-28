"""Fetch one public lyrics page into the managed, hash-keyed lyrics store."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workers'))
sys.path.insert(0, str(ROOT / 'experiments/stage-1'))

from krk_lab.storage import digest
from lyrics import fetch_lyrics, write_manifest
from official_lyrics import import_official_lyrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', required=True)
    parser.add_argument('--source', type=Path, required=True,
                        help='Exact managed original used to identify this lyric')
    parser.add_argument('--root', type=Path, default=ROOT / '.local/data/lyrics')
    parser.add_argument('--official', action='store_true', help='Importar uma letra ou legenda autorizada')
    parser.add_argument('--file', type=Path, help='Arquivo autorizado obtido da fonte informada')
    parser.add_argument('--permission', help='Licença ou registro de autorização para guardar e exibir a letra no KRK')
    parser.add_argument('--confirm-recording', action='store_true', help='Confirmar a versão original e o relógio da legenda')
    parser.add_argument('--replace', action='store_true', help='Substituir a legenda oficial já vinculada à gravação')
    args = parser.parse_args()
    source = args.source.resolve()
    if not source.is_file():
        raise SystemExit(f'Arquivo original não encontrado: {source}')
    if args.official:
        if not args.confirm_recording or not args.permission:
            parser.error('O modo oficial exige confirmar a gravação e informar a autorização de uso.')
        try:
            path, entry = import_official_lyrics(source, args.root, source=args.url,
                                                permission=args.permission, asset=args.file, replace=args.replace)
        except (ValueError, OSError) as error:
            raise SystemExit(str(error)) from error
        print(f'Legenda armazenada: {path}')
        print(f'Trechos com tempo: {len(entry["cues"])}')
        return
    if args.file or args.permission or args.confirm_recording or args.replace:
        parser.error('Use --official para registrar arquivos ou permissões de uso.')
    result = fetch_lyrics(args.url)
    args.root.mkdir(parents=True, exist_ok=True)
    source_hash = digest(source)
    text_path = args.root / f'{source_hash}.txt'
    manifest_path = args.root / f'{source_hash}.json'
    write_manifest(result, manifest_path, text_path, source_sha256=source_hash)
    print(f'Manifesto: {manifest_path}')
    print(f'Caracteres: {len(result["text"])}; provedor: {result["provider"]}')


if __name__ == '__main__':
    main()
