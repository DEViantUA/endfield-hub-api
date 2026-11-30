"""Build the offline Canvas bundle from the site's modules and pinned art."""
from __future__ import annotations

import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

from PIL import Image


ROOT = Path(__file__).resolve().parents[3]
STATIC = ROOT / 'static/endfield'
TARGET = ROOT / 'sdk/python/src/endfield_hub_api/_offline'
MODULES = (
    'card.mjs', 'card-scene.mjs', 'expedition-scene.mjs', 'game-icons.mjs',
    'loadout-stats.mjs', 'panorama-model.mjs', 'panorama-motion.mjs', 'panorama-scene.mjs',
    'ui.mjs', 'wiki.mjs',
)
HTTP_LIMIT = 8 * 1024 * 1024
HOST = 'raw.githubusercontent.com'
SOURCE_REVISIONS = {
    '/Lieyuan621/Endaxis/8f21099b77cd2a9154d3121866283fd162ccc6a7/',
    '/555me/EndfieldAssets/444cd59e43dd2171a98c51950759a7f47b0a2bad/',
}


def fetch_asset(url: str, scale: int) -> tuple[str, str]:
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != HOST or not any(
            parsed.path.startswith(prefix) for prefix in SOURCE_REVISIONS):
        raise ValueError(f'Unpinned art URL: {url}')
    name = f'art/source/{sha256(url.encode()).hexdigest()[:32]}.webp'
    destination = TARGET / name
    if not destination.is_file():
        for attempt in range(2):
            try:
                with urlopen(Request(url, headers={'User-Agent': 'EndfieldHub-SDK-assets/0.3.1'}), timeout=18) as r:
                    if r.geturl() != url:
                        raise ValueError('Unexpected image redirect')
                    raw = r.read(HTTP_LIMIT + 1)
                if not raw or len(raw) > HTTP_LIMIT:
                    raise ValueError('Image has an unexpected size')
                with Image.open(BytesIO(raw), formats=('PNG', 'WEBP')) as original:
                    original.load()
                    # Scale to at least the displayed size at 2x, preserving alpha.
                    if original.format == 'WEBP' and max(original.size) <= scale:
                        destination.write_bytes(raw)
                    else:
                        sprite = original.convert('RGBA')
                        sprite.thumbnail((scale, scale), Image.Resampling.LANCZOS)
                        sprite.save(destination, 'WEBP', lossless=True, method=4)
                break
            except (OSError, ValueError):
                if attempt:
                    raise
    return url, name


def main() -> None:
    if not STATIC.is_dir():
        raise SystemExit('Run in the website checkout; the release wheel already bundles the assets.')
    sys.path.insert(0, str(ROOT))
    from endfield.catalog import table

    web = TARGET / 'web'
    web.mkdir(parents=True, exist_ok=True)
    for name in MODULES:
        shutil.copy2(STATIC / name, web / name)
    shutil.copytree(STATIC / 'art', TARGET / 'art', dirs_exist_ok=True)
    (TARGET / 'art/source').mkdir(exist_ok=True)
    assets, requested = {}, {}

    def add(value: str | None, size: int) -> None:
        if not value or value in assets:
            return
        if value.startswith('/static/endfield/art/'):
            relative = unquote(value.removeprefix('/static/endfield/'))
            if not (TARGET / relative).is_file():
                raise FileNotFoundError(relative)
            assets[value] = relative
        else:
            requested[value] = max(requested.get(value, 0), size)

    for op in table('operators').values():
        for field in ('icon', 'art', 'wide', 'panorama_art'):
            add(op.get(field), 384)
        if op.get('panorama_art'):
            # The site's Panorama WebP is already an optimized version of the same art.
            assets[op['splash']] = assets[op['panorama_art']]
        else:
            add(op.get('splash'), 1280)
        for entry in op['skills'] + op['combat_talents']:
            add(entry.get('icon'), 128)
    for kind, size in (('weapons', 280), ('gear', 156)):
        for item in table(kind).values():
            add(item.get('icon'), size)
    for name in ('card-icons.webp', 'panorama-icons.webp', 'essence.webp'):
        add('/static/endfield/art/' + name, 512)

    print(f'{len(assets)} local mappings, {len(requested)} pinned sprites to collect', flush=True)
    errors = []
    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = {pool.submit(fetch_asset, url, size): url for url, size in requested.items()}
        for index, future in enumerate(as_completed(futures), 1):
            try:
                url, file = future.result()
                assets[url] = file
            except (OSError, ValueError) as error:
                errors.append((futures[future], str(error)))
            if index % 50 == 0 or index == len(futures):
                print(f'{index}/{len(futures)} sprites, {len(errors)} errors', flush=True)
    if errors:
        for url, error in errors[:15]:
            print(f'{url}: {error}', file=sys.stderr)
        raise SystemExit('The offline art bundle is incomplete. Rerun to retry missing images.')
    (TARGET / 'card_assets.json').write_text(json.dumps(assets, sort_keys=True, separators=(',', ':')) + '\n',
                                            encoding='utf-8')


if __name__ == '__main__':
    main()
