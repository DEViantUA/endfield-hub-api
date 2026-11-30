"""Run the site's actual Canvas export against an offline origin."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
from base64 import b64decode
from functools import lru_cache
from pathlib import Path
from struct import pack
from typing import TYPE_CHECKING, Any, Mapping
from urllib.parse import unquote, urlsplit
from zlib import crc32

from ._cache import PNG_HEADER, PNG_END
from ._offline import catalog
from ._offline.labels import STRINGS
from .client import HubError

if TYPE_CHECKING:
    from playwright.async_api import Browser, BrowserContext, Page, Playwright, Route


ASSETS = Path(__file__).with_name('_offline').resolve()
ORIGIN = 'https://endfield-canvas.invalid'
HOST = 'endfield-canvas.invalid'
STATIC = '/static/endfield/'
SITE_ART = ASSETS / 'art'
SITE_WEB = ASSETS / 'web'
PNG_LIMIT = 16 * 1024 * 1024
ART_FIELDS = frozenset(('icon', 'art', 'splash', 'wide', 'panorama_art'))

# The synthetic page never loads website HTML, accounts, or interactive controls.
HTML = ('<!doctype html><html><meta charset="utf-8"><body>'
        '<dialog id="ef-dialog"></dialog><main id="ef-view"></main>'
        '<script type="application/json" id="ef-config">{}</script></body></html>')
CSP = "default-src 'none'; script-src 'self'; img-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'"
EVALUATE = """async ({card, player, compact, scale, limit}) => {
  const { renderCardPNG } = await import('/static/endfield/card.mjs');
  const blob = await renderCardPNG(card, player, compact, scale);
  if (blob.size > limit) throw new Error('PNG exceeds the size limit');
  return await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',', 2)[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}"""


class LocalRenderError(HubError):
    """The local Canvas engine or one of its bundled resources is unavailable."""


def local_card_data(build: Mapping[str, Any], template: str | None = None) -> dict[str, Any]:
    raw = dict(build)
    if template is not None:
        raw['template'] = template
    return catalog.build_card(catalog.normalize_build(raw))


@lru_cache(maxsize=1)
def _image_map() -> dict[str, str]:
    return json.loads((ASSETS / 'card_assets.json').read_text(encoding='utf-8'))


def _offline_card(value: Any) -> Any:
    if isinstance(value, list):
        return [_offline_card(x) for x in value]
    if isinstance(value, dict):
        assets = _image_map()
        return {key: (STATIC + assets[item] if item in assets else None)
                if key in ART_FIELDS and isinstance(item, str) else _offline_card(item)
                for key, item in value.items()}
    return value


def _png_tag(data: bytes, tag: str, value: str) -> bytes:
    payload = tag.encode('latin-1') + b'\x00' + value.encode('latin-1')
    chunk = b'tEXt' + payload
    offset = 33  # The signature and the fixed-length IHDR chunk.
    return data[:offset] + pack('>I', len(payload)) + chunk + pack('>I', crc32(chunk)) + data[offset:]


def _browser_options(path: str | Path | None) -> list[dict[str, str]]:
    if path or os.getenv('ENDFIELD_BROWSER_PATH'):
        return [{'executable_path': os.fspath(path or os.environ['ENDFIELD_BROWSER_PATH'])}]
    variants = [{}]  # Playwright-managed Chromium, if installed.
    if sys.platform == 'win32':
        variants.extend({'channel': name} for name in ('msedge', 'chrome'))
        # Chrome and Edge can also be installed for just the current Windows user.
        local = os.getenv('LOCALAPPDATA')
        if local:
            for suffix in ('Google/Chrome/Application/chrome.exe', 'Microsoft/Edge/Application/msedge.exe'):
                exe = Path(local) / suffix
                if exe.is_file():
                    variants.append({'executable_path': str(exe)})
    else:
        variants.append({'channel': 'chrome'})
        for name in ('chromium-headless-shell', 'chromium', 'google-chrome-stable', 'microsoft-edge'):
            if executable := shutil.which(name):
                variants.append({'executable_path': executable})
    return variants


class SiteCanvas:
    """One lazily launched browser per client. The page and decoded art are reused."""

    def __init__(self, browser_path: str | Path | None = None):
        self._path = browser_path
        self._lock = asyncio.Lock()
        self._driver: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._lang = ''

    async def _launch(self) -> None:
        try:
            from playwright.async_api import Error, async_playwright
        except ImportError as error:
            raise LocalRenderError('Install the SDK with its Playwright dependency for local Canvas rendering') from error
        if self._browser is not None and self._browser.is_connected():
            return
        if self._driver is None:
            try:
                self._driver = await async_playwright().start()
            except Error as error:
                raise LocalRenderError('Could not start Playwright for local Canvas rendering') from error
        last_error = None
        for options in _browser_options(self._path):
            try:
                self._browser = await self._driver.chromium.launch(
                    headless=True, timeout=7000, args=['--disable-dev-shm-usage'], **options)
                return
            except Error as error:
                last_error = error
        raise LocalRenderError(
            'Could not start local Chrome or Edge. Install Chromium with '
            'python -m playwright install --only-shell chromium, or set ENDFIELD_BROWSER_PATH.'
        ) from last_error

    async def _browser_page(self, lang: str) -> Page:
        page = self._page
        if self._browser is not None and self._browser.is_connected() and page is not None:
            if not page.is_closed() and self._lang == lang:
                return page
        await self._close_context()
        await self._launch()
        assert self._browser is not None
        context = self._context = await self._browser.new_context(service_workers='block', locale=lang)
        config = json.dumps({'ui': STRINGS[lang], 'locale': lang, 'meta': {}}, ensure_ascii=False).replace('<', '\\u003c')

        async def serve(route: Route) -> None:
            request = route.request
            url = urlsplit(request.url)
            if request.method != 'GET' or url.scheme != 'https' or url.netloc != HOST:
                return await route.abort()
            if url.path == '/' and request.resource_type == 'document':
                return await route.fulfill(body=HTML.format(config), content_type='text/html; charset=utf-8',
                                           headers={'Content-Security-Policy': CSP})
            if url.path.startswith(STATIC):
                name = unquote(url.path.removeprefix(STATIC))
                if name.startswith('art/'):
                    candidate = (ASSETS / name).resolve()
                    if candidate.is_relative_to(SITE_ART) and candidate.suffix == '.webp' and candidate.is_file():
                        return await route.fulfill(path=candidate, content_type='image/webp')
                if name in _MODULE_NAMES:
                    return await route.fulfill(path=SITE_WEB / name, content_type='text/javascript; charset=utf-8')
            await route.abort()

        await context.route('**/*', serve)
        self._page = page = await context.new_page()
        await page.goto(ORIGIN + '/', wait_until='domcontentloaded', timeout=4500)
        self._lang = lang
        return page

    async def _close_context(self) -> None:
        context, self._context, self._page = self._context, None, None
        if context is not None:
            from playwright.async_api import Error
            try:
                await context.close()
            except Error:
                pass  # A disconnected browser has already dropped the context.

    async def aclose(self) -> None:
        async with self._lock:
            await self._close_context()
            browser, self._browser = self._browser, None
            driver, self._driver = self._driver, None
            try:
                if browser is not None:
                    await browser.close()
            finally:
                if driver is not None:
                    await driver.stop()

    async def render(self, build: Mapping[str, Any], *, template: str | None, lang: str, compact: bool, scale: int,
                     nickname: str = '', uid: str = '') -> bytes:
        try:
            card = await asyncio.to_thread(lambda: _offline_card(local_card_data(build, template)))
        except (OSError, json.JSONDecodeError) as error:
            raise LocalRenderError('The offline Canvas assets are missing or damaged. Reinstall the wheel.') from error
        async with self._lock:
            try:
                page = await self._browser_page(lang)
                encoded = await asyncio.wait_for(page.evaluate(EVALUATE, {
                    'card': card, 'player': {'nickname': nickname, 'uid': uid}, 'compact': compact,
                    'scale': scale, 'limit': PNG_LIMIT,
                }), timeout=15)
                data = b64decode(encoded, validate=True)
                if len(data) > PNG_LIMIT or not data.startswith(PNG_HEADER) or not data.endswith(PNG_END):
                    raise ValueError('Invalid PNG')
            except LocalRenderError:
                raise
            except asyncio.CancelledError:
                await self._close_context()
                raise
            except Exception as error:
                await self._close_context()
                raise LocalRenderError(f'Local Canvas could not export a PNG: {str(error).splitlines()[0] if str(error) else "timeout"}') from error
        data = _png_tag(data, 'endfield.renderer', 'local')
        data = _png_tag(data, 'endfield.renderer_engine', 'site-canvas')
        return _png_tag(data, 'endfield.catalog', card['catalog_version'])


_MODULE_NAMES = frozenset(
    ('card.mjs', 'card-scene.mjs', 'expedition-scene.mjs', 'game-icons.mjs', 'loadout-stats.mjs',
     'panorama-model.mjs', 'panorama-motion.mjs', 'panorama-scene.mjs', 'ui.mjs', 'wiki.mjs'))
