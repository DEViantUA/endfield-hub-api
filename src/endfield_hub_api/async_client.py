"""Asynchronous Endfield API client with an independent local card renderer."""
from __future__ import annotations

import asyncio
import json
from collections import OrderedDict
from collections.abc import AsyncIterator, Mapping
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from re import fullmatch
from time import monotonic
from typing import Any, Literal, overload
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZIP_STORED, ZipFile

import httpx
from PIL import Image

from ._cache import PNG_END, PNG_HEADER, PublicArchiveCache, PublicPngCache
from ._local_render import SiteCanvas, local_card_data
from ._offline import catalog as snapshot
from ._offline import enka
from .client import (
    API, BASE_URL, ERROR_LIMIT, MAX_RETRY_AFTER, RESPONSE_LIMIT, VERSION,
    APIError, EndfieldClient, HubError, JSON, ProtocolError, Scale, Source, Template, TransportError,
    _card_file, _identity_footer, _part, _source, _to_image, _uid, _write_png,
)


Renderer = Literal['auto', 'remote', 'local']
ARCHIVE_PAGE_SIZE = 4
ARCHIVE_CARD_BYTES = 16 * 1024 * 1024
ARCHIVE_CACHE_TTL = 30


def _mode(renderer: Renderer) -> Renderer:
    if renderer not in ('auto', 'remote', 'local'):
        raise ValueError("renderer must be 'auto', 'remote' or 'local'")
    return renderer


def _can_use_enka(error: HubError) -> bool:
    if not isinstance(error, APIError):
        return True
    if error.code in ('enka_private', 'enka_not_found', 'enka_bad_uid'):
        return False
    return error.status_code >= 500 or error.status_code in (401, 403, 404, 405, 408, 410, 429)


def _card_data(build: Mapping[str, Any], template: Template | None) -> JSON:
    try:
        return deepcopy(local_card_data(build, template))
    except snapshot.Invalid as error:
        raise APIError(422, {'error': error.code, 'field': error.field}) from error


def _verify_png(data: bytes) -> None:
    if not data.startswith(PNG_HEADER) or not data.endswith(PNG_END):
        raise ProtocolError('Expected a complete PNG from the site')
    try:
        with Image.open(BytesIO(data), formats=('PNG',)) as image:
            image.verify()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ProtocolError('The site returned a damaged PNG') from error


def _card_archive(data: bytes, offset: int, limit: int, hide_nickname: bool,
                  hide_uid: bool) -> tuple[list[tuple[str, bytes]], int | None, int]:
    try:
        with ZipFile(BytesIO(data)) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            if len(names) != len(infos) or not 1 <= len(infos) <= limit + 1 or 'manifest.json' not in names:
                raise ProtocolError('Invalid card archive entries')
            if any(info.compress_type != ZIP_STORED or info.flag_bits & 1 or
                   info.file_size > (2048 if info.filename == 'manifest.json' else ARCHIVE_CARD_BYTES)
                   for info in infos):
                raise ProtocolError('Invalid card archive format or size')
            manifest = json.loads(archive.read('manifest.json'))
            if (not isinstance(manifest, dict) or manifest.get('schema') != 'endfield.cards.v1'
                    or type(manifest.get('offset')) is not int or manifest['offset'] != offset
                    or manifest.get('hide_nickname') is not hide_nickname or manifest.get('hide_uid') is not hide_uid):
                raise ProtocolError('Invalid card archive manifest or privacy flags')
            next_offset = manifest.get('next_offset')
            if next_offset is not None and (type(next_offset) is not int or len(infos) == 1
                    or next_offset != offset + len(infos) - 1 or next_offset >= enka.MAX_OPERATORS):
                raise ProtocolError('Invalid card archive pagination')
            cards = []
            for info in infos:
                if info.filename == 'manifest.json':
                    continue
                filename = fullmatch(r'([A-Za-z0-9_-]{1,120})\.png', info.filename)
                if filename is None:
                    raise ProtocolError('Invalid operator ID in card archive')
                png = archive.read(info)
                _verify_png(png)
                cards.append((filename[1], png))
            ttl = manifest.get('ttl')
            return cards, next_offset, ttl if type(ttl) is int else 0
    except (BadZipFile, EOFError, OSError, RuntimeError, ValueError, RecursionError) as error:
        raise ProtocolError('The site returned a damaged card archive') from error


class AsyncEndfieldClient:
    """Use with async with. In auto mode a failed remote card is rendered locally."""

    def __init__(self, base_url: str = BASE_URL, *, lang: str = 'uk', timeout: float = 12,
                 png_timeout: float = 12, hide_nickname: bool = False, hide_uid: bool = False,
                 renderer: Renderer = 'auto', png_retries: int = 2, profile_cache_ttl: int = 60,
                 card_cache_ttl: int = 300, cache_dir: str | Path | None = None, trust_env: bool = True,
                 browser_path: str | Path | None = None,
                 hub_transport: httpx.AsyncBaseTransport | None = None,
                 enka_transport: httpx.AsyncBaseTransport | None = None):
        parsed = urlsplit(base_url)
        local = parsed.hostname in ('localhost', '127.0.0.1', '::1')
        if (not parsed.hostname or (parsed.scheme != 'https' and not (local and parsed.scheme == 'http'))
                or parsed.username is not None or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
            raise ValueError('base_url must be an HTTPS origin or a local HTTP origin')
        if lang not in ('uk', 'en', 'ja') or timeout <= 0 or png_timeout <= 0:
            raise ValueError('Expected lang uk, en or ja and positive timeouts')
        if type(hide_nickname) is not bool or type(hide_uid) is not bool:
            raise ValueError('hide_nickname and hide_uid must be booleans')
        if any(type(v) is not int or v < 0 for v in (profile_cache_ttl, card_cache_ttl, png_retries)):
            raise ValueError('Cache lifetimes and png_retries must be non-negative integers')
        self.base_url = base_url.rstrip('/')
        self.lang, self.timeout, self.png_timeout = lang, timeout, png_timeout
        self.hide_nickname, self.hide_uid = hide_nickname, hide_uid
        self.renderer, self.png_retries = _mode(renderer), png_retries
        self._profile_ttl = profile_cache_ttl
        self._profiles: OrderedDict[str, tuple[float, JSON]] = OrderedDict()
        self._cache = PublicPngCache(card_cache_ttl, cache_dir)
        self._archives = PublicArchiveCache(min(profile_cache_ttl, card_cache_ttl, ARCHIVE_CACHE_TTL), cache_dir)
        self._csrf: str | None = None
        self._hub_backoff = 0.0
        self._png_backoff = 0.0
        self._remote_slot = asyncio.Semaphore(1)
        self._canvas = SiteCanvas(browser_path)
        # Separate clients: portal session cookies and CSRF headers never go to Enka.
        self._transports = {False: hub_transport, True: enka_transport}
        self._trust_env = trust_env
        self._sessions: dict[bool, httpx.AsyncClient] = {}
        self._closed = False

    async def __aenter__(self) -> AsyncEndfieldClient:
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        self._closed = True
        await asyncio.gather(self._canvas.aclose(), *(session.aclose() for session in self._sessions.values()))

    def _selected(self, renderer: Renderer | None) -> Renderer:
        if self._closed:
            raise RuntimeError('The Endfield client is already closed')
        return _mode(self.renderer if renderer is None else renderer)

    def _session(self, enka_request: bool) -> httpx.AsyncClient:
        if self._closed:
            raise RuntimeError('The Endfield client is already closed')
        if enka_request not in self._sessions:
            headers = {'User-Agent': f'EndfieldHub-Python/{VERSION} (+https://wuwahub.onrender.com/endfield/api)'}
            try:
                self._sessions[enka_request] = httpx.AsyncClient(
                    base_url='' if enka_request else self.base_url, headers=headers,
                    transport=self._transports[enka_request], timeout=self.timeout,
                    follow_redirects=False, trust_env=self._trust_env)
            except ImportError as error:
                raise TransportError('The configured SOCKS proxy requires httpx[socks]') from error
        return self._sessions[enka_request]

    @overload
    async def _request(self, path: str, *, params: Mapping[str, Any] | None = None,
                       archive: Literal[True]) -> JSON | bytes: ...

    @overload
    async def _request(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                       body: Mapping[str, Any] | None = None, auth: bool = False, png: Literal[False] = False,
                       enka_request: bool = False) -> JSON: ...

    @overload
    async def _request(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                       body: Mapping[str, Any] | None = None, auth: bool = False, png: Literal[True],
                       enka_request: bool = False) -> bytes: ...

    async def _request(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                       body: Mapping[str, Any] | None = None, auth: bool = False, png: bool = False,
                       enka_request: bool = False, archive: bool = False) -> JSON | bytes:
        headers = {'Accept': 'application/zip, application/json' if archive else
                   'image/png' if png else 'application/json'}
        if auth:
            if enka_request:
                raise ValueError('Portal authentication cannot be used with Enka')
            if not self._csrf:
                await self.account()
            if not self._csrf:
                raise ProtocolError('Missing CSRF token in the account response')
            headers['X-CSRF-Token'] = self._csrf
        query = {k: v for k, v in (params or {}).items() if v is not None and v != ''}
        session = self._session(enka_request)
        timeout = max(self.png_timeout, self.timeout) if archive else self.png_timeout if png else self.timeout

        async def fetch() -> tuple[int, httpx.Headers, bytes]:
            async with session.stream(method, path, headers=headers, params=query,
                                      json=dict(body) if body is not None else None, timeout=timeout) as response:
                success = response.is_success
                limit = (enka.MAX_RESPONSE if enka_request else RESPONSE_LIMIT) if success else ERROR_LIMIT
                received = bytearray()
                async for part in response.aiter_bytes(chunk_size=65536):
                    if len(received) + len(part) > limit:
                        if success:
                            raise ProtocolError('Response exceeded the size limit')
                        break
                    received.extend(part)
                return response.status_code, response.headers, bytes(received)

        try:
            status, response_headers, data = await asyncio.wait_for(fetch(), timeout=timeout)
        except (httpx.RequestError, asyncio.TimeoutError) as error:
            host = 'Enka' if enka_request else 'Endfield Hub'
            raise TransportError(f'{host}: connection failed or timed out') from error
        if not 200 <= status < 300:
            try:
                payload = json.loads(data)
            except (ValueError, UnicodeError, RecursionError):
                payload = {}
            payload = payload if isinstance(payload, dict) else {}
            retry = response_headers.get('Retry-After', '')
            seconds = payload.get('retry_after')
            delay = int(retry) if len(retry) <= 9 and retry.isascii() and retry.isdecimal() else (
                seconds if type(seconds) is int else None)
            raise APIError(status, payload, delay)
        media = response_headers.get('Content-Type', '').partition(';')[0].strip().lower()
        if archive and media == 'application/zip':
            return data
        if png:
            if media != 'image/png':
                raise ProtocolError('The site did not return image/png')
            await asyncio.to_thread(_verify_png, data)
            return data
        try:
            result = json.loads(data)
        except (ValueError, UnicodeError, RecursionError) as error:
            raise ProtocolError('Expected a JSON response') from error
        if not isinstance(result, dict):
            raise ProtocolError('Expected a JSON object')
        return result

    async def request_json(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                           body: Mapping[str, Any] | None = None, auth: bool = False) -> JSON:
        if not path.startswith('/') or path.startswith('//') or any(c in path for c in '?#\\'):
            raise ValueError("Use an Endfield API path such as '/catalog'; pass query arguments as params")
        return await self._request(API + path, method=method, params=params, body=body, auth=auth)

    async def _direct_enka(self, uid: str) -> JSON:
        try:
            data = await self._request(enka.URL + uid, enka_request=True)
        except APIError as error:
            codes = {400: (422, 'enka_bad_uid'), 404: (404, 'enka_not_found'),
                     429: (429, 'enka_rate_limited')}
            status, code = codes.get(error.status_code, (502, 'enka_unavailable'))
            raise APIError(status, {'error': code}, error.retry_after) from error
        try:
            return await asyncio.to_thread(enka.normalize_profile, uid, data)
        except enka.EnkaError as error:
            raise APIError(error.status, {'error': error.code}, error.retry_after) from error

    async def search_uid(self, uid: str | int, *, source: Source = 'enka', refresh: bool = False,
                         renderer: Renderer | None = None) -> JSON:
        uid = _uid(uid)
        if _source(source) == 'hub':
            return await self.search_profiles(uid=uid)
        mode = self._selected(renderer)
        item = self._profiles.get(uid)
        if not refresh and item is not None and item[0] > monotonic():
            self._profiles.move_to_end(uid)
            return deepcopy(item[1])
        self._profiles.pop(uid, None)
        if mode == 'local' or (mode == 'auto' and self._hub_backoff > monotonic()):
            result = await self._direct_enka(uid)
        else:
            try:
                result = await self.request_json('/enka/uid/' + uid)
                if not isinstance(result.get('operators'), list):
                    raise ProtocolError('Invalid public showcase response')
            except HubError as error:
                if mode != 'auto' or not _can_use_enka(error):
                    raise
                self._hub_backoff = monotonic() + 30
                result = await self._direct_enka(uid)
        self._remember_profile(uid, result)
        return result

    def _remember_profile(self, uid: str, result: JSON) -> None:
        ttl = result.get('ttl')
        ttl = min(self._profile_ttl, ttl) if type(ttl) is int else self._profile_ttl
        if ttl > 0:
            self._profiles[uid] = (monotonic() + ttl, deepcopy(result))
            self._profiles.move_to_end(uid)
            while len(self._profiles) > 64:
                self._profiles.popitem(last=False)

    async def account(self) -> JSON:
        result = await self._request('/api/account/me')
        self._csrf = result.get('csrf')
        return result

    async def login(self, identity: str, password: str) -> JSON:
        result = await self._request('/api/account/login', method='POST', auth=True,
                                     body={'identity': identity, 'password': password})
        self._csrf = result.get('csrf')
        return result

    async def logout(self) -> JSON:
        result = await self._request('/api/account/logout', method='POST', auth=True, body={})
        self._csrf = result.get('csrf')
        return result

    async def search_profiles(self, *, uid: str | int | None = None, nickname: str | None = None) -> JSON:
        if (uid is None) == (nickname is None):
            raise ValueError('Supply a UID or a nickname')
        return await self.request_json('/profiles', params={'uid': _uid(uid) if uid is not None else None,
                                                            'nickname': nickname})

    async def get_profile(self, login: str) -> JSON:
        return await self.request_json('/profiles/' + _part(login))

    async def my_profile(self) -> JSON:
        return await self.request_json('/me/profile')

    async def set_profile(self, *, uid: str | int = '', nickname: str = '', region: str = '') -> JSON:
        return await self.request_json('/me/profile', method='PUT', auth=True,
                                       body={'uid': _uid(uid) if uid != '' else '', 'nickname': nickname, 'region': region})

    async def list_builds(self, *, uid: str | int | None = None, operator_id: str | None = None,
                          q: str | None = None, login: str | None = None, collection: str = 'public',
                          sort: str = 'newest', offset: int = 0, limit: int = 24) -> JSON:
        return await self.request_json('/builds', params={'uid': _uid(uid) if uid is not None else None,
            'operator': operator_id, 'q': q, 'login': login, 'collection': collection, 'sort': sort,
            'offset': offset, 'limit': limit})

    async def iter_builds(self, **filters: Any) -> AsyncIterator[JSON]:
        offset, limit = filters.pop('offset', 0), filters.pop('limit', 60)
        while True:
            page = await self.list_builds(**filters, offset=offset, limit=limit)
            for row in page['items']:
                yield row
            if not page['has_more'] or not page['items']:
                return
            offset += len(page['items'])

    async def get_build(self, build_id: str) -> JSON:
        return await self.request_json('/builds/' + _part(build_id))

    async def preview_build(self, build: Mapping[str, Any], *, renderer: Renderer | None = None) -> JSON:
        mode = self._selected(renderer)
        if mode == 'remote' or (mode == 'auto' and self._hub_backoff <= monotonic()):
            try:
                return await self.request_json('/card', method='POST', body=build)
            except HubError as error:
                if mode != 'auto' or not _can_use_enka(error):
                    raise
        return await asyncio.to_thread(_card_data, build, None)

    async def create_build(self, build: Mapping[str, Any], *, published: bool = False) -> JSON:
        return await self.request_json('/builds', method='POST', auth=True,
                                       body={'build': dict(build), 'published': published})

    async def update_build(self, build_id: str, build: Mapping[str, Any], *, published: bool | None = None) -> JSON:
        if published is None:
            published = (await self.get_build(build_id))['item']['published']
        return await self.request_json('/builds/' + _part(build_id), method='PUT', auth=True,
                                       body={'build': dict(build), 'published': published})

    async def delete_build(self, build_id: str) -> JSON:
        return await self.request_json('/builds/' + _part(build_id), method='DELETE', auth=True)

    async def set_like(self, build_id: str, enabled: bool = True) -> JSON:
        return await self.request_json('/builds/' + _part(build_id) + '/like',
                                       method='PUT' if enabled else 'DELETE', auth=True)

    async def set_bookmark(self, build_id: str, enabled: bool = True) -> JSON:
        return await self.request_json('/builds/' + _part(build_id) + '/save',
                                       method='PUT' if enabled else 'DELETE', auth=True)

    async def _hub_build_id(self, uid: str | int, operator_id: str | None) -> str:
        rows = (await self.list_builds(uid=uid, operator_id=operator_id, limit=1))['items']
        if not rows:
            raise APIError(404, {'error': 'build_not_found'})
        return rows[0]['id']

    async def get_uid_card_data(self, uid: str | int, operator_id: str | None = None, *,
                                source: Source = 'enka', template: Template | None = None,
                                renderer: Renderer | None = None) -> JSON:
        if _source(source) == 'hub':
            data = (await self.get_build(await self._hub_build_id(uid, operator_id)))['card']
            return await self.preview_build({**data['build'], 'template': template}, renderer=renderer) if template else data
        profile = await self.search_uid(uid, renderer=renderer)
        build, _ = EndfieldClient._showcase_loadout(profile, operator_id)
        return await self.preview_build({**build, 'template': template or 'panorama'}, renderer=renderer)

    async def create_build_from_uid(self, uid: str | int, operator_id: str, *, template: Template = 'panorama',
                                    title: str | None = None, published: bool = False) -> JSON:
        profile = await self.search_uid(uid)
        build, _ = EndfieldClient._showcase_loadout(profile, operator_id)
        build = {**build, 'template': template}
        if title is not None:
            build['title'] = title
        return await self.create_build(build, published=published)

    async def _remote_png(self, build: Mapping[str, Any], params: JSON, mode: Renderer) -> bytes:
        for attempt in range(self.png_retries + 1):
            try:
                return await self._request(API + '/card.png', method='POST', body=build, params=params, png=True)
            except APIError as error:
                delay = error.retry_after
                if (mode != 'remote' or error.status_code != 429 or attempt == self.png_retries
                        or delay is None or not 0 <= delay <= MAX_RETRY_AFTER):
                    raise
                await asyncio.sleep(max(1, delay))
        raise AssertionError('Unreachable retry loop')

    async def _remote_archive(self, uid: str, params: JSON) -> JSON | bytes:
        async with self._remote_slot:
            for attempt in range(self.png_retries + 1):
                try:
                    # Servers without the ZIP export return their usual showcase JSON here.
                    return await self._request(API + '/enka/uid/' + uid, params=params, archive=True)
                except APIError as error:
                    delay = error.retry_after
                    if (error.status_code != 429 or attempt == self.png_retries or delay is None
                            or not 0 <= delay <= MAX_RETRY_AFTER):
                        raise
                    await asyncio.sleep(max(1, delay))
        raise AssertionError('Unreachable retry loop')

    async def _render(self, build: Mapping[str, Any], *, player: Mapping[str, Any] | None = None,
                      template: Template | None = None, compact: bool = False, scale: Scale = 1,
                      output: str | Path | None = None, hide_nickname: bool | None = None, hide_uid: bool | None = None,
                      renderer: Renderer | None = None, public: bool = False) -> bytes:
        if type(scale) is not int or scale not in (1, 2):
            raise ValueError('scale must be 1 or 2')
        if type(compact) is not bool:
            raise ValueError('compact must be a boolean')
        if template is not None and template not in snapshot.CARD_TEMPLATES:
            raise ValueError('Unknown card template')
        mode = self._selected(renderer)
        hide_nickname = self.hide_nickname if hide_nickname is None else hide_nickname
        hide_uid = self.hide_uid if hide_uid is None else hide_uid
        if type(hide_nickname) is not bool or type(hide_uid) is not bool:
            raise ValueError('hide_nickname and hide_uid must be booleans')
        player = player or {}
        nickname = '' if hide_nickname else str(player.get('nickname') or '')[:96]
        uid = '' if hide_uid else str(player.get('uid') or '')[:20]
        body = dict(build)
        cache_key = None
        if public and self._cache.ttl:
            payload = (VERSION, 'async', self.base_url, body, template, self.lang, compact, scale, nickname, uid, mode)
            cache_key = sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            cached = await asyncio.to_thread(self._cache.get, cache_key)
            if cached is not None:
                return await asyncio.to_thread(_write_png, cached, output)
        data = None
        if mode != 'local':
            async with self._remote_slot:
                if mode == 'remote' or max(self._hub_backoff, self._png_backoff) <= monotonic():
                    try:
                        # This endpoint renders a guest draft without player identity.
                        data = await self._remote_png(body, {'template': template, 'lang': self.lang,
                            'layout': 'compact' if compact else 'wide', 'scale': scale}, mode)
                    except HubError as error:
                        if mode == 'remote':
                            raise
                        if not isinstance(error, APIError) or error.status_code not in (400, 422):
                            delay = error.retry_after if isinstance(error, APIError) and error.status_code == 429 else None
                            self._png_backoff = monotonic() + (min(60, max(1, delay)) if delay is not None else 30)
        if data is None:
            try:
                data = await self._canvas.render(body, template=template, lang=self.lang,
                                                 compact=compact, scale=scale, nickname=nickname, uid=uid)
            except snapshot.Invalid as error:
                raise APIError(422, {'error': error.code, 'field': error.field}) from error
        elif nickname or uid:
            label = '  ·  '.join(part for part in (nickname, f'UID {uid}' if uid else '') if part)
            data = await asyncio.to_thread(_identity_footer, data, label, scale)
        if cache_key is not None:
            await asyncio.to_thread(self._cache.put, cache_key, data)
        return await asyncio.to_thread(_write_png, data, output)

    async def render_card_png(self, build: Mapping[str, Any], **options: Any) -> bytes:
        """Render build input to PNG bytes. With renderer='local', no connection is needed."""
        return await self._render(build, **options)

    async def get_build_png(self, build_id: str, **options: Any) -> bytes:
        item = (await self.get_build(build_id))['item']
        return await self._render(item['build'], player=item.get('player'), **options)

    async def get_uid_card_png(self, uid: str | int, operator_id: str | None = None, *,
                               source: Source = 'enka', template: Template | None = None,
                               renderer: Renderer | None = None, **options: Any) -> bytes:
        if _source(source) == 'hub':
            build_id = await self._hub_build_id(uid, operator_id)
            return await self.get_build_png(build_id, template=template, renderer=renderer, **options)
        profile = await self.search_uid(uid, renderer=renderer)
        build, player = EndfieldClient._showcase_loadout(profile, operator_id)
        return await self._render(build, player=player, template=template or 'panorama', renderer=renderer,
                                  public=True, **options)

    async def iter_uid_cards_png(self, uid: str | int, *, source: Source = 'enka',
                                 template: Template | None = None, limit: int | None = None,
                                 output_dir: str | Path | None = None, renderer: Renderer | None = None,
                                 **options: Any) -> AsyncIterator[tuple[str, bytes]]:
        uid, source = _uid(uid), _source(source)
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError('limit must be a non-negative integer or None')
        if limit == 0:
            return
        folder = Path(output_dir) if output_dir is not None else None
        if folder is not None:
            await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)

        legacy_profile = None
        if (source == 'enka' and self._selected(renderer) == 'remote'
                and options.keys() <= {'compact', 'scale', 'hide_nickname', 'hide_uid'}):
            final_template, compact, scale = template or 'panorama', options.get('compact', False), options.get('scale', 1)
            hide_nickname, hide_uid = options.get('hide_nickname'), options.get('hide_uid')
            hide_nickname = self.hide_nickname if hide_nickname is None else hide_nickname
            hide_uid = self.hide_uid if hide_uid is None else hide_uid
            if final_template not in snapshot.CARD_TEMPLATES:
                raise ValueError('Unknown card template')
            if type(scale) is not int or scale not in (1, 2):
                raise ValueError('scale must be 1 or 2')
            if type(compact) is not bool:
                raise ValueError('compact must be a boolean')
            if type(hide_nickname) is not bool or type(hide_uid) is not bool:
                raise ValueError('hide_nickname and hide_uid must be booleans')
            params = {'format': 'cards.zip', 'template': final_template, 'lang': self.lang,
                      'layout': 'compact' if compact else 'wide', 'scale': scale,
                      'hide_nickname': int(hide_nickname), 'hide_uid': int(hide_uid)}
            offset, seen = 0, set()
            while True:
                size = ARCHIVE_PAGE_SIZE if limit is None else min(ARCHIVE_PAGE_SIZE, limit - offset)
                query = {**params, 'offset': offset, 'limit': size}
                key = sha256(json.dumps((self.base_url, uid, query), sort_keys=True).encode()).hexdigest()
                cached = await asyncio.to_thread(self._archives.get, key) if offset == 0 else None
                decoded = None
                if cached is not None:
                    try:
                        decoded = await asyncio.to_thread(_card_archive, cached, offset, size, hide_nickname, hide_uid)
                    except ProtocolError:
                        pass  # A damaged local cache must not prevent a fresh download.
                if decoded is None:
                    result = await self._remote_archive(uid, query)
                    if isinstance(result, dict):
                        if offset or not isinstance(result.get('operators'), list):
                            raise ProtocolError('Invalid public showcase response during card download')
                        legacy_profile = result
                        self._remember_profile(uid, result)
                        break
                    decoded = await asyncio.to_thread(_card_archive, result, offset, size, hide_nickname, hide_uid)
                    if offset == 0 and decoded[1] is None and decoded[2] >= ARCHIVE_CACHE_TTL:
                        await asyncio.to_thread(self._archives.put, key, result)
                cards, next_offset, _ = decoded
                if offset + len(cards) > enka.MAX_OPERATORS or seen.intersection(identifier for identifier, _ in cards):
                    raise ProtocolError('Invalid operators across card archive pages')
                for identifier, data in cards:
                    seen.add(identifier)
                    output = _card_file(folder, identifier) if folder is not None else None
                    yield identifier, await asyncio.to_thread(_write_png, data, output)
                if next_offset is None or (limit is not None and next_offset >= limit):
                    return
                offset = next_offset

        async def rows() -> AsyncIterator[tuple[str, JSON, JSON]]:
            if source == 'hub':
                async for row in self.iter_builds(uid=uid):
                    yield row['id'], row['build'], row.get('player') or {}
            else:
                profile = legacy_profile if legacy_profile is not None else await self.search_uid(uid, renderer=renderer)
                player = profile.get('profile') or {}
                for row in profile['operators']:
                    if row['build'] is not None:
                        yield row['operator']['id'], row['build'], player

        index = 0
        async for identifier, build, player in rows():
            output = _card_file(folder, identifier) if folder is not None else None
            data = await self._render(build, player=player, output=output, renderer=renderer,
                template=(template or 'panorama') if source == 'enka' else template, public=source == 'enka', **options)
            yield identifier, data
            index += 1
            if limit is not None and index >= limit:
                break

    async def get_uid_cards_png(self, uid: str | int, **options: Any) -> dict[str, bytes]:
        return {identifier: data async for identifier, data in self.iter_uid_cards_png(uid, **options)}

    async def download_uid_cards(self, uid: str | int, output_dir: str | Path, **options: Any) -> dict[str, Path]:
        folder = Path(output_dir)
        return {identifier: _card_file(folder, identifier)
                async for identifier, _ in self.iter_uid_cards_png(uid, output_dir=folder, **options)}

    async def render_card_image(self, build: Mapping[str, Any], **options: Any) -> Image.Image:
        return await asyncio.to_thread(_to_image, await self.render_card_png(build, **options))

    async def get_build_image(self, build_id: str, **options: Any) -> Image.Image:
        return await asyncio.to_thread(_to_image, await self.get_build_png(build_id, **options))

    async def get_uid_card_image(self, uid: str | int, operator_id: str | None = None, **options: Any) -> Image.Image:
        return await asyncio.to_thread(_to_image, await self.get_uid_card_png(uid, operator_id, **options))

    async def iter_uid_card_images(self, uid: str | int, **options: Any) -> AsyncIterator[tuple[str, Image.Image]]:
        async for identifier, data in self.iter_uid_cards_png(uid, **options):
            yield identifier, await asyncio.to_thread(_to_image, data)

    async def get_uid_card_images(self, uid: str | int, **options: Any) -> dict[str, Image.Image]:
        return {identifier: image async for identifier, image in self.iter_uid_card_images(uid, **options)}

    async def catalog(self) -> JSON:
        return await self.request_json('/catalog')

    async def list_catalog(self, kind: str, *, q: str | None = None, filter_by: str | None = None,
                           offset: int = 0, limit: int = 60) -> JSON:
        return await self.request_json('/catalog/' + _part(kind),
                                       params={'q': q, 'filter': filter_by, 'offset': offset, 'limit': limit})

    async def get_catalog_item(self, kind: str, item_id: str) -> JSON:
        return await self.request_json('/catalog/' + _part(kind) + '/' + _part(item_id))

    async def materials(self, kind: str, item_id: str, *, start: int = 1, target: int = 90) -> JSON:
        return await self.request_json('/materials/' + _part(kind) + '/' + _part(item_id),
                                       params={'start': start, 'target': target})

    async def banners(self) -> JSON:
        return await self.request_json('/banners')

    async def announcements(self, *, region: str = 'asia') -> JSON:
        return await self.request_json('/announcements', params={'region': region, 'lang': self.lang})

    async def openapi(self) -> JSON:
        return await self.request_json('/openapi.json')
