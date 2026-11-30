"""Bundle the project's checked-in Endfield data and art for offline rendering."""
from pathlib import Path
from shutil import copy2

ROOT = Path(__file__).resolve().parents[3]
TARGET = ROOT / 'sdk/python/src/endfield_hub_api/_offline'


def bundle():
    source = ROOT / 'endfield'
    if not (source / 'catalog.py').is_file():
        raise SystemExit('Run from the original Endfield project; the SDK release already includes the assets.')
    TARGET.mkdir(parents=True, exist_ok=True)
    (TARGET / '__init__.py').write_text('"""Bundled Endfield catalog and Enka normalizer."""\n', encoding='utf-8')
    for name in ('catalog.py', 'loadout_stats.py', 'labels.py'):
        copy2(source / name, TARGET / name)
    artwork = (source / 'artwork.py').read_text(encoding='utf-8')
    (TARGET / 'artwork.py').write_text(artwork.replace(
        "Path(__file__).resolve().parent.parent / 'static/endfield/art/panorama'",
        "Path(__file__).with_name('art') / 'panorama'"), encoding='utf-8')
    enka = (source / 'enka.py').read_text(encoding='utf-8').split('\ndef fetch_profile(uid):', 1)[0]
    start = enka.index('class NoRedirect(')
    enka = enka[:start] + enka[enka.index('@lru_cache(maxsize=1)', start):]
    unused = ('import threading', 'import time', 'from collections import OrderedDict',
              'from http.client import HTTPException', 'from urllib.error import HTTPError, URLError',
              'from urllib.request import HTTPRedirectHandler, Request, build_opener')
    (TARGET / 'enka.py').write_text('\n'.join(line for line in enka.splitlines() if line not in unused)
                                    .rstrip() + '\n', encoding='utf-8')
    data = TARGET / 'data'
    data.mkdir(exist_ok=True)
    for file in (source / 'data').glob('*.json'):
        copy2(file, data / file.name)


if __name__ == '__main__':
    bundle()
