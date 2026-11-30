"""Card artwork exported from the Endfield 1.6 Android client."""

from pathlib import Path

ASSETS_REVISION = '444cd59e43dd2171a98c51950759a7f47b0a2bad'
ASSETS_REPO = '555me/EndfieldAssets'
SPRITES = (f'https://raw.githubusercontent.com/{ASSETS_REPO}/{ASSETS_REVISION}'
           '/assets/beyond/dynamicassets/gameplay/ui/sprites')
SOURCE = {'name': 'Endfield Assets 1.6', 'use': 'card_art_source',
          'url': f'https://github.com/{ASSETS_REPO}/tree/{ASSETS_REVISION}'}
PANORAMA_ART = Path(__file__).with_name('art') / 'panorama'


def operator_art(operator_id):
    result = {
        'splash': f'{SPRITES}/characterportrait/{operator_id}.png',
        'wide': f'{SPRITES}/charhorheadicon/{operator_id}.png',
    }
    # This optimized copy is used only by Panorama; other templates keep their original art.
    if (PANORAMA_ART / f'{operator_id}.webp').is_file():
        result['panorama_art'] = f'/static/endfield/art/panorama/{operator_id}.webp'
    return result
