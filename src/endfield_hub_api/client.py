"""Python client for the Endfield Hub API."""
from __future__ import annotations

import json
import re
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping
from copy import deepcopy
from hashlib import sha256
from http.client import HTTPException
from http.cookiejar import CookieJar
from io import BytesIO
from itertools import islice
from pathlib import Path
from threading import Lock
from time import monotonic, sleep
from typing import Any, Literal, TypeVar, overload
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

from PIL import Image, ImageDraw, ImageFont

from ._cache import PNG_HEADER, PublicPngCache


BASE_URL = 'https://wuwahub.onrender.com'
API = '/api/endfield/v1'
VERSION = '0.3.2'
PRIVACY_HEADER = 'X-Endfield-Card-Privacy'
RESPONSE_LIMIT = 32 * 1024 * 1024
ERROR_LIMIT = 256 * 1024
MAX_RETRY_AFTER = 65
Source = Literal['enka', 'hub']
Template = Literal['panorama', 'talos', 'expedition']
Scale = Literal[1, 2]
JSON = dict[str, Any]
T = TypeVar('T')


class HubError(Exception):
    """Base class for client and API failures."""


class APIError(HubError):
    """HTTP failure from the API, including structured error fields."""
    def __init__(self, status_code: int, payload: JSON | None = None, retry_after: int | None = None):
        self.status_code = status_code
        self.payload = payload or {}
        self.code = str(self.payload.get('error') or 'http_error')
        self.field = self.payload.get('field')
        self.retry_after = retry_after
        field = f' ({self.field})' if self.field else ''
        super().__init__(f'HTTP {status_code}: {self.code}{field}')


class TransportError(HubError):
    """The server could not be reached or the connection was interrupted."""


class ProtocolError(HubError):
    """The API returned a response that was not JSON or PNG as expected."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _part(value: str | int) -> str:
    value = str(value)
    if value in ('', '.', '..'):
        raise ValueError('Expected a non-empty identifier')
    return quote(value, safe='')


def _uid(value: str | int) -> str:
    uid = str(value).strip()
    if not re.fullmatch(r'[0-9]{1,20}', uid):
        raise ValueError('Endfield UID must contain 1–20 digits')
    return uid


def _source(value: Source) -> Source:
    if value not in ('enka', 'hub'):
        raise ValueError("source must be 'enka' or 'hub'")
    return value


def _write_png(data: bytes, path: str | Path | None) -> bytes:
    if path is not None:
        Path(path).write_bytes(data)
    return data


def _card_file(folder: Path, identifier: str) -> Path:
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,120}', identifier):
        raise ProtocolError('The API returned an invalid card identifier')
    return folder / f'{identifier}.png'


def _to_image(data: bytes) -> Image.Image:
    try:
        with BytesIO(data) as stream, Image.open(stream, formats=('PNG',)) as image:
            image.load()
            return image
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise ProtocolError('The API returned a PNG that Pillow could not decode') from error


def _identity_footer(data: bytes, label: str, scale: Scale) -> bytes:
    # Older servers render drafts without any identity. Draw only the allowed field.
    label = ' '.join(label.split())
    if not label:
        return data
    size = 18 * scale
    wide_text = any('\u3000' <= char <= '\u9fff' or '\uac00' <= char <= '\ud7af' for char in label)
    fonts = ('NotoSansCJK-Regular.ttc', 'meiryo.ttc', 'msyh.ttc', 'malgun.ttf') if wide_text else ()
    font = ImageFont.load_default(size=size)
    for name in (*fonts, 'DejaVuSans.ttf', 'arial.ttf'):
        try:
            font = ImageFont.truetype(name, size)
            break
        except OSError:
            continue
    original = _to_image(data)
    width, height = original.size
    footer = 34 * scale
    image = Image.new('RGBA', (width, height + footer), (19, 24, 29, 255))
    image.paste(original, (0, 0))
    draw = ImageDraw.Draw(image)
    draw.line((0, height, width, height), fill=(98, 105, 110, 255), width=scale)
    margin = 20 * scale
    if draw.textlength(label, font=font) > width - 2 * margin:
        while label and draw.textlength(label + '…', font=font) > width - 2 * margin:
            label = label[:-1]
        label += '…'
    draw.text((width - margin, height + footer // 2), label, font=font, fill=(237, 241, 245, 255), anchor='rm')
    with BytesIO() as stream:
        image.save(stream, 'PNG')
        return stream.getvalue()


class EndfieldClient:
    """Public APIs work as a guest. Log in once to use private account APIs."""

    def __init__(self, base_url: str = BASE_URL, *, lang: str = 'uk', timeout: float = 60,
                 png_timeout: float = 75, hide_nickname: bool = False, hide_uid: bool = False,
                 png_retries: int = 5, profile_cache_ttl: int = 60, card_cache_ttl: int = 300,
                 cache_dir: str | Path | None = None):
        parsed = urlsplit(base_url)
        local = parsed.hostname in ('localhost', '127.0.0.1', '::1')
        if (not parsed.hostname or (parsed.scheme != 'https' and not (local and parsed.scheme == 'http'))
                or parsed.username is not None or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
            raise ValueError('base_url must be an HTTPS origin or a local HTTP origin')
        if lang not in ('uk', 'en', 'ja') or timeout <= 0 or png_timeout <= 0:
            raise ValueError('Expected lang uk, en or ja and positive timeouts')
        if type(hide_nickname) is not bool or type(hide_uid) is not bool:
            raise ValueError('hide_nickname and hide_uid must be booleans')
        if type(png_retries) is not int or png_retries < 0:
            raise ValueError('png_retries must be a non-negative integer')
        if any(type(ttl) is not int or ttl < 0 for ttl in (profile_cache_ttl, card_cache_ttl)):
            raise ValueError('Cache lifetimes must be non-negative integers in seconds')
        self.base_url = base_url.rstrip('/')
        self.lang = lang
        self.timeout, self.png_timeout = timeout, png_timeout
        self.hide_nickname, self.hide_uid = hide_nickname, hide_uid
        self.png_retries = png_retries
        self._profile_ttl = profile_cache_ttl
        self._profiles: OrderedDict[tuple[str, str], tuple[float, JSON]] = OrderedDict()
        self._profile_lock = Lock()
        self._public_pngs = PublicPngCache(card_cache_ttl, cache_dir)
        self._native_privacy: bool | None = None
        self._csrf: str | None = None
        self._http = build_opener(_NoRedirect(), HTTPCookieProcessor(CookieJar()))

    @overload
    def _request(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                 body: Mapping[str, Any] | None = None, auth: bool = False, png: Literal[False] = False) -> JSON: ...
    @overload
    def _request(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                 body: Mapping[str, Any] | None = None, auth: bool = False, png: Literal[True],
                 privacy: str | None = None) -> bytes: ...

    def _request(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                 body: Mapping[str, Any] | None = None, auth: bool = False, png: bool = False,
                 privacy: str | None = None) -> bytes | JSON:
        url = self.base_url + path
        if params:
            query = urlencode({k: v for k, v in params.items() if v is not None and v != ''})
            if query:
                url += '?' + query
        headers = {'User-Agent': f'EndfieldHub-Python/{VERSION}', 'Accept': 'image/png' if png else 'application/json'}
        if auth:
            if not self._csrf:
                self.account()
            if not self._csrf:
                raise ProtocolError('Missing CSRF token in the account response')
            headers['X-CSRF-Token'] = self._csrf
        data = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(dict(body), ensure_ascii=False, allow_nan=False).encode('utf-8')
        try:
            with self._http.open(Request(url, data=data, headers=headers, method=method),
                                 timeout=self.png_timeout if png else self.timeout) as response:
                if privacy is not None and response.headers.get(PRIVACY_HEADER) != privacy:
                    raise ProtocolError('The server did not confirm the card privacy settings; no image was returned')
                raw = response.read(RESPONSE_LIMIT + 1)
                mime = response.headers.get_content_type()
        except HTTPError as error:
            with error:
                raw = error.read(ERROR_LIMIT)
                retry = error.headers.get('Retry-After', '')
            try:
                value = json.loads(raw)
                payload = value if isinstance(value, dict) else {}
            except (ValueError, UnicodeError):
                payload = {}
            seconds = payload.get('retry_after')
            retry_after = int(retry) if re.fullmatch(r'[0-9]{1,9}', retry) else seconds if type(seconds) is int else None
            raise APIError(error.code, payload, retry_after) from None
        except (URLError, OSError, HTTPException) as error:
            raise TransportError(f'{method} {path}: connection failed') from error

        if len(raw) > RESPONSE_LIMIT:
            raise ProtocolError('Response exceeded the size limit')
        if png:
            if mime != 'image/png' or not raw.startswith(PNG_HEADER):
                raise ProtocolError('Expected an image/png response')
            return raw
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError) as error:
            raise ProtocolError('Expected a JSON response') from error
        if not isinstance(result, dict):
            raise ProtocolError('Expected a JSON object')
        return result

    def _retry_rate_limit(self, request: Callable[[], T]) -> T:
        for attempt in range(self.png_retries + 1):
            try:
                return request()
            except APIError as error:
                delay = error.retry_after
                if (error.status_code != 429 or attempt == self.png_retries
                        or delay is None or not 0 <= delay <= MAX_RETRY_AFTER):
                    raise
                sleep(max(1, delay))
        raise AssertionError('Unreachable retry loop')

    def request_json(self, path: str, *, method: str = 'GET', params: Mapping[str, Any] | None = None,
                     body: Mapping[str, Any] | None = None, auth: bool = False) -> JSON:
        """Request an Endfield API path such as '/catalog' and return its JSON unchanged."""
        if not path.startswith('/') or path.startswith('//') or any(c in path for c in '?#\\'):
            raise ValueError("Use an Endfield API path such as '/catalog'; pass query arguments as params")
        return self._request(API + path, method=method, params=params, body=body, auth=auth)

    def account(self) -> JSON:
        data = self._request('/api/account/me')
        self._csrf = data.get('csrf')
        return data

    def login(self, identity: str, password: str) -> JSON:
        """Start a session using your portal login or email and password."""
        data = self._request('/api/account/login', method='POST', auth=True,
                             body={'identity': identity, 'password': password})
        self._csrf = data.get('csrf')
        return data

    def logout(self) -> JSON:
        data = self._request('/api/account/logout', method='POST', auth=True, body={})
        self._csrf = data.get('csrf')
        return data

    def search_uid(self, uid: str | int, *, source: Source = 'enka', refresh: bool = False) -> JSON:
        """Find a public showcase. Use refresh=True to bypass the in-memory Enka cache."""
        uid = _uid(uid)
        if _source(source) == 'hub':
            return self.search_profiles(uid=uid)
        key = (self.base_url, uid)
        if self._profile_ttl:
            with self._profile_lock:
                cached = self._profiles.get(key)
                if not refresh and cached is not None and cached[0] > monotonic():
                    self._profiles.move_to_end(key)
                    return deepcopy(cached[1])
                self._profiles.pop(key, None)
        result = self.request_json('/enka/uid/' + uid)
        server_ttl = result.get('ttl')
        ttl = self._profile_ttl
        if type(server_ttl) is int:
            ttl = min(ttl, server_ttl)
        if ttl > 0:
            with self._profile_lock:
                self._profiles[key] = (monotonic() + ttl, deepcopy(result))
                self._profiles.move_to_end(key)
                while len(self._profiles) > 64:
                    self._profiles.popitem(last=False)
        return result

    def search_profiles(self, *, uid: str | int | None = None, nickname: str | None = None) -> JSON:
        if (uid is None) == (nickname is None):
            raise ValueError('Supply a UID or a nickname')
        return self.request_json('/profiles', params={'uid': _uid(uid) if uid is not None else None,
                                                      'nickname': nickname})

    def get_profile(self, login: str) -> JSON:
        return self.request_json('/profiles/' + _part(login))

    def my_profile(self) -> JSON:
        return self.request_json('/me/profile')

    def set_profile(self, *, uid: str | int = '', nickname: str = '', region: str = '') -> JSON:
        return self.request_json('/me/profile', method='PUT', auth=True,
                                 body={'uid': _uid(uid) if uid != '' else '', 'nickname': nickname, 'region': region})

    def list_builds(self, *, uid: str | int | None = None, operator_id: str | None = None,
                    q: str | None = None, login: str | None = None, collection: str = 'public',
                    sort: str = 'newest', offset: int = 0, limit: int = 24) -> JSON:
        return self.request_json('/builds', params={'uid': _uid(uid) if uid is not None else None,
            'operator': operator_id, 'q': q, 'login': login, 'collection': collection, 'sort': sort,
            'offset': offset, 'limit': limit})

    def iter_builds(self, **filters: Any) -> Iterator[JSON]:
        """Iterate over all pages of a build collection."""
        offset = filters.pop('offset', 0)
        limit = filters.pop('limit', 60)
        while True:
            page = self.list_builds(**filters, offset=offset, limit=limit)
            yield from page['items']
            if not page['has_more'] or not page['items']:
                return
            offset += len(page['items'])

    def get_build(self, build_id: str) -> JSON:
        """Return a saved build's metadata and full resolved card JSON."""
        return self.request_json('/builds/' + _part(build_id))

    def preview_build(self, build: Mapping[str, Any]) -> JSON:
        """Validate a draft and return its resolved card JSON without saving."""
        return self.request_json('/card', method='POST', body=build)

    def create_build(self, build: Mapping[str, Any], *, published: bool = False) -> JSON:
        """Save a build to your account. Private unless published=True."""
        return self.request_json('/builds', method='POST', auth=True, body={'build': dict(build), 'published': published})

    def update_build(self, build_id: str, build: Mapping[str, Any], *, published: bool | None = None) -> JSON:
        if published is None:
            published = self.get_build(build_id)['item']['published']
        return self.request_json('/builds/' + _part(build_id), method='PUT', auth=True,
                                 body={'build': dict(build), 'published': published})

    def delete_build(self, build_id: str) -> JSON:
        return self.request_json('/builds/' + _part(build_id), method='DELETE', auth=True)

    def set_like(self, build_id: str, enabled: bool = True) -> JSON:
        return self.request_json('/builds/' + _part(build_id) + '/like', method='PUT' if enabled else 'DELETE', auth=True)

    def set_bookmark(self, build_id: str, enabled: bool = True) -> JSON:
        return self.request_json('/builds/' + _part(build_id) + '/save', method='PUT' if enabled else 'DELETE', auth=True)

    @staticmethod
    def _showcase_loadout(showcase: JSON, operator_id: str | None) -> tuple[JSON, JSON]:
        for row in showcase['operators']:
            if row['build'] is not None and (operator_id is None or row['operator']['id'] == operator_id):
                return row['build'], showcase.get('profile') or {}
        raise APIError(404, {'error': 'operator_build_not_found'})

    def _enka_build(self, uid: str | int, operator_id: str | None) -> JSON:
        return self._showcase_loadout(self.search_uid(uid), operator_id)[0]

    def _saved_loadout(self, build_id: str) -> tuple[JSON, JSON]:
        item = self._retry_rate_limit(lambda: self.get_build(build_id))['item']
        return item['build'], item.get('player') or {}

    def _supports_native_privacy(self) -> bool:
        if self._native_privacy is None:
            try:
                spec = self._retry_rate_limit(self.openapi)
            except APIError as error:
                if error.status_code != 404:
                    raise
                spec = {}
            draft = spec.get('paths', {}).get('/card.png', {}).get('post', {})
            names = {item.get('name') for item in draft.get('parameters', []) if isinstance(item, dict)}
            self._native_privacy = {'hide_nickname', 'hide_uid'} <= names
        return self._native_privacy

    def _hub_build_id(self, uid: str | int, operator_id: str | None) -> str:
        rows = self.list_builds(uid=uid, operator_id=operator_id, limit=1)['items']
        if not rows:
            raise APIError(404, {'error': 'build_not_found'})
        return rows[0]['id']

    def get_uid_card_data(self, uid: str | int, operator_id: str | None = None, *,
                          source: Source = 'enka', template: Template | None = None) -> JSON:
        """Return full card JSON for the selected operator at a public UID."""
        if _source(source) == 'hub':
            result = self.get_build(self._hub_build_id(uid, operator_id))['card']
            return self.preview_build({**result['build'], 'template': template}) if template else result
        return self.preview_build({**self._enka_build(uid, operator_id), 'template': template or 'panorama'})

    def create_build_from_uid(self, uid: str | int, operator_id: str, *, template: Template = 'panorama',
                              title: str | None = None, published: bool = False) -> JSON:
        """Save a copy of a public Enka loadout to your signed-in account."""
        build = {**self._enka_build(uid, operator_id), 'template': template}
        if title is not None:
            build['title'] = title
        return self.create_build(build, published=published)

    def _png(self, path: str, *, template: Template | None = None, compact: bool = False, scale: Scale = 1,
             output: str | Path | None = None, body: Mapping[str, Any] | None = None,
             operator_id: str | None = None, hide_nickname: bool | None = None,
             hide_uid: bool | None = None, loadout: Callable[[], tuple[JSON, JSON]] | None = None,
             public_showcase: bool = False) -> bytes:
        if type(scale) is not int or scale not in (1, 2):
            raise ValueError('scale must be 1 or 2')
        hide_nickname = self.hide_nickname if hide_nickname is None else hide_nickname
        hide_uid = self.hide_uid if hide_uid is None else hide_uid
        if type(hide_nickname) is not bool or type(hide_uid) is not bool:
            raise ValueError('hide_nickname and hide_uid must be booleans')
        params = {'template': template, 'lang': self.lang, 'layout': 'compact' if compact else 'wide',
                  'operator': operator_id, 'scale': scale}
        privacy = None
        label = ''
        if hide_nickname or hide_uid:
            # A draft render has no player fields, so an anonymous Enka card does
            # not need to probe server capabilities before rendering.
            anonymous_showcase = public_showcase and hide_nickname and hide_uid
            if not anonymous_showcase and self._supports_native_privacy():
                params.update(hide_nickname=int(hide_nickname), hide_uid=int(hide_uid))
                privacy = f'hide_nickname={int(hide_nickname)};hide_uid={int(hide_uid)}'
            elif loadout is not None:
                body, player = loadout()
                params['operator'] = None
                if path.startswith('/enka/') and template is None:
                    params['template'] = 'panorama'
                path = '/card.png'
                if not hide_nickname:
                    label = player.get('nickname') or ''
                elif not hide_uid and player.get('uid'):
                    label = f"UID {player['uid']}"
            elif path != '/card.png':
                raise ProtocolError('No private render is available for this card')
        cache_key = None
        if public_showcase and self._public_pngs.ttl:
            render = (VERSION, self.base_url, path, params, body, privacy, label, hide_nickname, hide_uid)
            cache_key = sha256(json.dumps(render, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            cached = self._public_pngs.get(cache_key)
            if cached is not None:
                return _write_png(cached, output)
        data = self._retry_rate_limit(lambda: self._request(
            API + path, method='POST' if body is not None else 'GET',
            params=params, body=body, png=True, privacy=privacy))
        if label:
            data = _identity_footer(data, label, scale)
        if cache_key is not None:
            self._public_pngs.put(cache_key, data)
        return _write_png(data, output)

    def render_card_png(self, build: Mapping[str, Any], *, template: Template | None = None,
                        compact: bool = False, scale: Scale = 1, output: str | Path | None = None,
                        hide_nickname: bool | None = None, hide_uid: bool | None = None) -> bytes:
        """Render an unsaved draft to PNG."""
        return self._png('/card.png', template=template, compact=compact, scale=scale, output=output, body=build,
                         hide_nickname=hide_nickname, hide_uid=hide_uid)

    def get_build_png(self, build_id: str, *, template: Template | None = None,
                      compact: bool = False, scale: Scale = 1, output: str | Path | None = None,
                      hide_nickname: bool | None = None, hide_uid: bool | None = None) -> bytes:
        """Render a public saved build or a private build you own."""
        return self._png('/builds/' + _part(build_id) + '/card.png',
                         template=template, compact=compact, scale=scale, output=output,
                         hide_nickname=hide_nickname, hide_uid=hide_uid,
                         loadout=lambda: self._saved_loadout(build_id))

    def get_uid_card_png(self, uid: str | int, operator_id: str | None = None, *, source: Source = 'enka',
                         template: Template | None = None, compact: bool = False, scale: Scale = 1,
                         output: str | Path | None = None, hide_nickname: bool | None = None,
                         hide_uid: bool | None = None) -> bytes:
        """Render one build by UID. Defaults to the first available Enka build or newest Hub build."""
        if _source(source) == 'hub':
            return self.get_build_png(self._hub_build_id(uid, operator_id), template=template,
                                      compact=compact, scale=scale, output=output,
                                      hide_nickname=hide_nickname, hide_uid=hide_uid)
        uid = _uid(uid)
        return self._png('/enka/uid/' + uid + '/card.png', operator_id=operator_id,
                         template=template, compact=compact, scale=scale, output=output,
                         hide_nickname=hide_nickname, hide_uid=hide_uid,
                         loadout=lambda: self._showcase_loadout(
                             self._retry_rate_limit(lambda: self.search_uid(uid)), operator_id),
                         public_showcase=True)

    def iter_uid_cards_png(self, uid: str | int, *, source: Source = 'enka', template: Template | None = None,
                           compact: bool = False, scale: Scale = 1, limit: int | None = None,
                           output_dir: str | Path | None = None, hide_nickname: bool | None = None,
                           hide_uid: bool | None = None) -> Iterator[tuple[str, bytes]]:
        """Yield each public PNG; optionally write it to output_dir before yielding."""
        uid, source = _uid(uid), _source(source)
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError('limit must be a non-negative integer or None')
        if limit == 0:
            return
        if source == 'hub':
            rows = self.iter_builds(uid=uid)
        else:
            showcase = self._retry_rate_limit(lambda: self.search_uid(uid))
            rows = (row for row in showcase['operators'] if row['build'] is not None)
        folder = Path(output_dir) if output_dir is not None else None
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)
        for row in islice(rows, limit):
            if source == 'hub':
                identifier = row['id']
                path, operator = '/builds/' + _part(identifier) + '/card.png', None
                player = row.get('player') or {}
            else:
                identifier = row['operator']['id']
                path, operator = '/enka/uid/' + uid + '/card.png', identifier
                player = showcase.get('profile') or {}
            output = _card_file(folder, identifier) if folder is not None else None
            png = self._png(path, template=template, compact=compact, scale=scale, output=output,
                            operator_id=operator, hide_nickname=hide_nickname, hide_uid=hide_uid,
                            loadout=lambda row=row, player=player: (row['build'], player),
                            public_showcase=source == 'enka')
            yield identifier, png

    def get_uid_cards_png(self, uid: str | int, *, source: Source = 'enka', template: Template | None = None,
                          compact: bool = False, scale: Scale = 1, limit: int | None = None,
                          output_dir: str | Path | None = None, hide_nickname: bool | None = None,
                          hide_uid: bool | None = None) -> dict[str, bytes]:
        """Return every public PNG keyed by operator ID (Enka) or build ID (Hub)."""
        return dict(self.iter_uid_cards_png(uid, source=source, template=template, compact=compact,
                    scale=scale, limit=limit, output_dir=output_dir, hide_nickname=hide_nickname, hide_uid=hide_uid))

    def download_uid_cards(self, uid: str | int, output_dir: str | Path, **options: Any) -> dict[str, Path]:
        """Save every public PNG and return its path. Options match iter_uid_cards_png."""
        folder = Path(output_dir)
        return {identifier: _card_file(folder, identifier)
                for identifier, _ in self.iter_uid_cards_png(uid, output_dir=folder, **options)}

    def render_card_image(self, build: Mapping[str, Any], **options: Any) -> Image.Image:
        """Render a draft as a loaded Pillow image. Options match render_card_png."""
        return _to_image(self.render_card_png(build, **options))

    def get_build_image(self, build_id: str, **options: Any) -> Image.Image:
        """Render a saved build as a loaded Pillow image. Options match get_build_png."""
        return _to_image(self.get_build_png(build_id, **options))

    def get_uid_card_image(self, uid: str | int, operator_id: str | None = None, **options: Any) -> Image.Image:
        """Return a loaded Pillow image. Options match get_uid_card_png."""
        return _to_image(self.get_uid_card_png(uid, operator_id, **options))

    def iter_uid_card_images(self, uid: str | int, **options: Any) -> Iterator[tuple[str, Image.Image]]:
        """Yield each public card as a loaded Pillow image; same options as iter_uid_cards_png."""
        for identifier, png in self.iter_uid_cards_png(uid, **options):
            yield identifier, _to_image(png)

    def get_uid_card_images(self, uid: str | int, **options: Any) -> dict[str, Image.Image]:
        """Return every public card as a loaded Pillow image keyed by ID."""
        return dict(self.iter_uid_card_images(uid, **options))

    def catalog(self) -> JSON:
        return self.request_json('/catalog')

    def list_catalog(self, kind: str, *, q: str | None = None, filter_by: str | None = None,
                     offset: int = 0, limit: int = 60) -> JSON:
        return self.request_json('/catalog/' + _part(kind),
                                 params={'q': q, 'filter': filter_by, 'offset': offset, 'limit': limit})

    def get_catalog_item(self, kind: str, item_id: str) -> JSON:
        return self.request_json('/catalog/' + _part(kind) + '/' + _part(item_id))

    def materials(self, kind: str, item_id: str, *, start: int = 1, target: int = 90) -> JSON:
        return self.request_json('/materials/' + _part(kind) + '/' + _part(item_id),
                                 params={'start': start, 'target': target})

    def banners(self) -> JSON:
        return self.request_json('/banners')

    def announcements(self, *, region: str = 'asia') -> JSON:
        return self.request_json('/announcements', params={'region': region, 'lang': self.lang})

    def openapi(self) -> JSON:
        return self.request_json('/openapi.json')
