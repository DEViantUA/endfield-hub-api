# Endfield Hub API

Async Python SDK for **Arknights: Endfield**. Look up public showcases by UID and render operator cards as PNG bytes or Pillow images. If the site cannot return a PNG, the SDK uses the bundled site Canvas templates and artwork in a local browser.

```python
import asyncio
from endfield_hub_api import AsyncEndfieldClient

async def main():
    async with AsyncEndfieldClient(renderer="remote", hide_uid=True, hide_nickname=True,
                                   timeout=90, png_timeout=60) as client:
        files = await client.download_uid_cards("4727743200", "cards")
        print(files)

asyncio.run(main())
```

Use `renderer="local"` to read public profiles from Enka directly and render on your machine. An already available build can be rendered with `await client.render_card_image(build, renderer="local")` without a network connection. The older synchronous `EndfieldClient` remains available.

With `renderer="remote"`, bulk UID methods use the site's paginated ZIP export. Older deployments remain compatible and return individual PNGs.

Python 3.10+. Local rendering uses Chrome, Edge, or Playwright Chromium
(`python -m playwright install --only-shell chromium`). For API methods and
examples, see `docs/API.md` and `examples/` in the source distribution.
See also the [Endfield Hub HTTP API reference](https://wuwahub.onrender.com/endfield/api).
