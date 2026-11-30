**English** · [Українська](README.md)

![Endfield Hub API — Python SDK for Arknights: Endfield](docs/images/endfield-hub-api.png)

# Endfield Hub API

Look up a public **Arknights: Endfield** showcase by UID, inspect operator builds, and download their cards as PNG files or Pillow images. You can also render a saved build from JSON offline.

[Endfield Hub](https://wuwahub.onrender.com/endfield/home) · [HTTP API](https://wuwahub.onrender.com/endfield/api) · [PyPI](https://pypi.org/project/endfield-hub-api/)

## Installation

Use **Python 3.10 or later**. Install the release and check its version:

```bash
python -m pip install "endfield-hub-api==0.3.2"
python -c "from importlib.metadata import version; print(version('endfield-hub-api'))"
```

The second command should print `0.3.2`. Depending on your system, the Python command may be `py` on Windows or `python3` on macOS and Linux.

To run the example scripts or edit the SDK, clone the repository and create a virtual environment:

```bash
git clone https://github.com/DEViantUA/endfield-hub-api.git
cd endfield-hub-api
python -m venv .venv
```

| Platform | Activate the environment | Install the local SDK |
| --- | --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` | `python -m pip install -e .` |
| macOS or Linux | `source .venv/bin/activate` | `python -m pip install -e .` |

## Download cards by UID

Replace the sample UID with a public showcase UID. This script writes one PNG per available operator build to `cards/`, uses English card labels, and hides the player's nickname and UID on the images.

```python
import asyncio

from endfield_hub_api import AsyncEndfieldClient


async def main():
    async with AsyncEndfieldClient(
        lang="en",
        renderer="remote",
        timeout=90,
        png_timeout=60,
        hide_nickname=True,
        hide_uid=True,
        cache_dir=".endfield-cache",
    ) as client:
        cards = await client.download_uid_cards("4727743200", "cards")
        for operator_id, path in cards.items():
            print(operator_id, path)


asyncio.run(main())
```

To select one operator, call `await client.search_uid(uid)` to inspect the showcase, then `await client.get_uid_card_image(uid, operator_id)` for a Pillow image or `await client.get_uid_card_png(uid, operator_id)` for PNG bytes. In a bot, reuse one async client across requests. The synchronous `EndfieldClient` is also available for scripts that use the website API.

| Renderer | How it works |
| --- | --- |
| `remote` | Endfield Hub renders the cards. Bulk exports use ZIP when the server supports it and individual PNGs otherwise. |
| `local` | The SDK reads public showcases from Enka and renders in a local browser. A saved build can be rendered offline. |
| `auto` | Starts with Endfield Hub and can fall back to Enka and local rendering. |

## Render a saved build offline

From the repository root, install a Chromium browser for Playwright once. The SDK can also use Chrome or Edge on Windows, or a browser selected with `ENDFIELD_BROWSER_PATH` or the client's `browser_path` argument. Linux users may also need [Chromium system dependencies](https://playwright.dev/python/docs/browsers#install-system-dependencies).

```bash
python -m playwright install --only-shell chromium
python examples/render_build.py examples/si-build.json --lang en --template panorama --out out/panorama
python examples/render_build.py examples/si-build.json --lang en --template talos --compact --out out/talos
```

Each output directory will contain a PNG card and a JSON file with the operator data. These previews show the same [sample Si build](examples/si-build.json) in both layouts.

| Panorama | Compact Talos |
| --- | --- |
| [![Si operator card in the Panorama layout](examples/output/si-panorama.png)](examples/output/si-panorama.png) | [![Si operator card in the compact Talos layout](examples/output/si-talos-compact.png)](examples/output/si-talos-compact.png) |

## Examples and reference

The runnable scripts have English command-line help. For example, run `python examples/get_card.py --help`.

| Task | Script |
| --- | --- |
| List operators in a showcase | [list_operators.py](examples/list_operators.py) |
| Download one card and its data | [get_card.py](examples/get_card.py) |
| Download all available cards | [get_cards.py](examples/get_cards.py) |
| Render a saved build | [render_build.py](examples/render_build.py) |

The [SDK method reference](docs/API.md), [module guide](docs/MODULES.md), [changelog](CHANGELOG.md), and [packaging guide](docs/PUBLISHING.md) are in Ukrainian.

## License

The SDK's original code and documentation are available under the [MIT License](LICENSE). Game artwork, icons, and third-party data belong to their respective rights holders. See [NOTICE.md](NOTICE.md) for sources and attribution.
