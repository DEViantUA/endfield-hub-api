import asyncio
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import httpx
from PIL import Image, ImageChops

from endfield_hub_api import APIError, AsyncEndfieldClient, ProtocolError
from endfield_hub_api._offline import enka


UID = '4727743200'
SI = 'chr_0036_jsspsi'
YVONNE = 'chr_0017_yvonne'
RAW = {
    'uid': UID, 'region': 'asia', 'ttl': 60, 'playerInfo': {
        'businessCard': {'name': 'Test Nickname', 'charList': [{'templateId': 'chr_0004_pelica', 'level': 40}]},
        'charData': [{'templateId': SI, 'level': 90}, {'templateId': YVONNE, 'level': 70}],
    },
}
BUILD = {'operator_id': SI, 'level': 90}


def fake_enka(request):
    assert request.url.host == 'enka.network'
    assert request.url.path == '/api/ef/uid/' + UID
    assert 'cookie' not in request.headers and 'x-csrf-token' not in request.headers
    return httpx.Response(200, json=RAW)


def unavailable(_request):
    return httpx.Response(503, json={'error': 'unavailable'})


def png_fixture():
    stream = BytesIO()
    Image.new('RGB', (10, 5)).save(stream, 'PNG')
    return stream.getvalue()


def zip_response(ids, png, *, offset=0, next_offset=None, hide_nickname=True, hide_uid=True):
    buffer = BytesIO()
    with ZipFile(buffer, 'w') as file:
        for operator in ids:
            file.writestr(operator + '.png', png)
        file.writestr('manifest.json', json.dumps({'schema': 'endfield.cards.v1',
            'offset': offset, 'next_offset': next_offset, 'ttl': 60,
            'hide_nickname': hide_nickname, 'hide_uid': hide_uid}))
    return httpx.Response(200, content=buffer.getvalue(), headers={'Content-Type': 'application/zip'})


class AsyncClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_site_outage_uses_enka_and_renders_all_public_cards_locally(self):
        hub_calls = []

        def hub(request):
            hub_calls.append(request.url.path)
            return unavailable(request)

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'cards'
            async with AsyncEndfieldClient(hub_transport=httpx.MockTransport(hub),
                                           enka_transport=httpx.MockTransport(fake_enka),
                                           hide_uid=True, hide_nickname=True) as client:
                profile = await client.search_uid(UID)
                self.assertEqual(profile['profile']['uid'], UID)
                images = await client.get_uid_card_images(UID, output_dir=folder)
                stats = await client.get_uid_card_data(UID, SI)
            self.assertEqual(list(images), [SI, YVONNE])
            for operator, image in images.items():
                self.assertEqual(image.info['endfield.renderer'], 'local')
                self.assertEqual(image.info['endfield.renderer_engine'], 'site-canvas')
                self.assertNotIn(UID, str(image.info))
                self.assertTrue((folder / f'{operator}.png').is_file())
            self.assertGreater(stats['loadout_stats']['values']['health'], 0)
            self.assertEqual(hub_calls, ['/api/endfield/v1/enka/uid/' + UID])

    async def test_invalid_image_falls_back_after_successful_profile_lookup(self):
        calls = []

        def hub(request):
            calls.append(request.url.path)
            if request.url.path.endswith('/card.png'):
                return httpx.Response(200, headers={'Content-Type': 'image/png'}, content=b'not a png')
            return httpx.Response(200, json=enka.normalize_profile(UID, RAW))

        with TemporaryDirectory() as tmp:
            async with AsyncEndfieldClient(hub_transport=httpx.MockTransport(hub),
                                           enka_transport=httpx.MockTransport(lambda _: self.fail('Unexpected Enka call')),
                                           cache_dir=tmp, hide_uid=True, hide_nickname=True) as client:
                await client.search_uid(UID)
                image = await client.get_uid_card_image(UID, SI)
                self.assertEqual(image.info['endfield.renderer'], 'local')
                self.assertEqual(image.info['endfield.renderer_engine'], 'site-canvas')
                self.assertEqual(image.width, 1680)
                await client.get_uid_card_image(UID, SI)
            self.assertEqual(calls, ['/api/endfield/v1/enka/uid/' + UID, '/api/endfield/v1/card.png'])
            self.assertEqual(len(list(Path(tmp).rglob('*.png'))), 1)

    async def test_waiting_for_remote_png_is_nonblocking_and_has_a_total_timeout(self):
        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def hub(_request):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        async with AsyncEndfieldClient(hub_transport=httpx.MockTransport(hub), png_timeout=0.15) as client:
            task = asyncio.create_task(client.render_card_image(BUILD))
            await asyncio.wait_for(started.wait(), timeout=1)
            self.assertFalse(task.done())
            image = await asyncio.wait_for(task, timeout=4)
            self.assertTrue(cancelled.is_set())
            self.assertEqual(image.info['endfield.renderer'], 'local')

    async def test_local_draft_does_not_use_network_and_respects_visibility(self):
        def fail(_request):
            self.fail('Local renderer must not make any HTTP requests')

        async with AsyncEndfieldClient(renderer='local', hub_transport=httpx.MockTransport(fail),
                                       enka_transport=httpx.MockTransport(fail), hide_uid=True,
                                       hide_nickname=True) as client:
            player = {'uid': UID, 'nickname': 'Visible name'}
            options = {'player': player, 'template': 'panorama'}
            hidden = await client.render_card_image(BUILD, **options)
            named = await client.render_card_image(BUILD, **options, hide_nickname=False)
            uid = await client.render_card_image(BUILD, **options, hide_uid=False)
        self.assertEqual(hidden.size, named.size)
        for image in (named, uid):
            diff = ImageChops.difference(hidden.convert('RGB'), image.convert('RGB')).getbbox()
            self.assertIsNotNone(diff)
            self.assertGreater(diff[0], 1100)
            self.assertGreater(diff[1], image.height - 32)
        self.assertNotEqual(named.tobytes(), uid.tobytes())

    async def test_offline_canvas_preserves_the_site_template_dimensions(self):
        async with AsyncEndfieldClient(renderer='local') as client:
            for template, expected in (('panorama', 1680), ('talos', 1280), ('expedition', 1440)):
                image = await client.render_card_image(BUILD, template=template)
                self.assertEqual(image.width, expected)
                self.assertEqual(image.info['endfield.renderer_engine'], 'site-canvas')
            compact = await client.render_card_image(BUILD, template='panorama', compact=True, scale=2)
            self.assertEqual(compact.width, 1440)

    async def test_remote_mode_delivers_valid_server_png_and_reports_server_errors(self):
        stream = BytesIO()
        Image.new('RGB', (10, 5), (8, 16, 24)).save(stream, 'PNG')
        async with AsyncEndfieldClient(renderer='remote', hub_transport=httpx.MockTransport(
            lambda _: httpx.Response(200, content=stream.getvalue(), headers={'Content-Type': 'image/png'})
        )) as client:
            image = await client.render_card_image(BUILD)
            self.assertEqual(image.size, (10, 5))
            self.assertNotIn('endfield.renderer', image.info)
        async with AsyncEndfieldClient(renderer='remote', hub_transport=httpx.MockTransport(unavailable)) as client:
            with self.assertRaises(APIError) as error:
                await client.render_card_png(BUILD)
            self.assertEqual(error.exception.status_code, 503)

    async def test_remote_archive_downloads_every_card_once_and_reuses_a_fresh_disk_cache(self):
        requests = []
        png = png_fixture()

        def hub(request):
            requests.append(request)
            self.assertEqual(request.url.path, '/api/endfield/v1/enka/uid/' + UID)
            self.assertEqual(request.url.params['format'], 'cards.zip')
            self.assertEqual(request.url.params['hide_uid'], '0')
            return zip_response([SI, YVONNE], png, hide_uid=False)

        def options(tmp):
            return dict(renderer='remote', hide_nickname=True, hide_uid=False, cache_dir=tmp,
                        hub_transport=httpx.MockTransport(hub),
                        enka_transport=httpx.MockTransport(lambda _: self.fail('Remote must use the site only')))

        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'cards'
            async with AsyncEndfieldClient(**options(tmp)) as client:
                output = await client.download_uid_cards(UID, folder)
            self.assertEqual(list(output), [SI, YVONNE])
            self.assertEqual([path.read_bytes() for path in output.values()], [png, png])
            async with AsyncEndfieldClient(**options(tmp)) as client:
                self.assertEqual(await client.get_uid_cards_png(UID), {SI: png, YVONNE: png})
        self.assertEqual(len(requests), 1)

    async def test_archive_cursor_and_legacy_profile_share_the_same_uid_route(self):
        png = png_fixture()
        requests = []

        def hub(request):
            offset = int(request.url.params['offset'])
            requests.append(offset)
            if offset == 0:
                return zip_response([SI], png, next_offset=1)
            return zip_response([YVONNE], png, offset=1)

        async with AsyncEndfieldClient(renderer='remote', hide_nickname=True, hide_uid=True,
                                       hub_transport=httpx.MockTransport(hub)) as client:
            self.assertEqual(await client.get_uid_cards_png(UID, limit=2), {SI: png, YVONNE: png})
        self.assertEqual(requests, [0, 1])

        calls = []

        def legacy(request):
            calls.append(request.method)
            if request.method == 'GET':
                return httpx.Response(200, json=enka.normalize_profile(UID, RAW))
            return httpx.Response(200, content=png, headers={'Content-Type': 'image/png'})

        async with AsyncEndfieldClient(renderer='remote', hide_nickname=True, hide_uid=True,
                                       hub_transport=httpx.MockTransport(legacy)) as client:
            self.assertEqual(await client.get_uid_cards_png(UID), {SI: png, YVONNE: png})
        self.assertEqual(calls, ['GET', 'POST', 'POST'])

    async def test_archive_does_not_save_cards_with_mismatched_privacy_or_unsafe_names(self):
        png = png_fixture()
        for response in (zip_response([SI], png, hide_uid=False), zip_response(['../oops'], png)):
            with TemporaryDirectory() as tmp:
                async with AsyncEndfieldClient(renderer='remote', hide_nickname=True, hide_uid=True,
                        hub_transport=httpx.MockTransport(lambda _: response)) as client:
                    with self.assertRaises(ProtocolError):
                        await client.download_uid_cards(UID, tmp)
                self.assertEqual(list(Path(tmp).rglob('*.png')), [])
