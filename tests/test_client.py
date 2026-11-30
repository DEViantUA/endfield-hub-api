import json
import os
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from endfield_hub_api import EndfieldClient, ProtocolError
from endfield_hub_api.client import _identity_footer


UID = '1234567890'
OPERATORS = ('chr_one', 'chr_two', 'chr_three')
API = '/api/endfield/v1'
SHOWCASE = API + '/enka/uid/' + UID


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, mime, data, **headers):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        for name, value in headers.items():
            self.send_header(name.replace('_', '-'), value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        uri = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(uri.query).items()}
        self.server.queries.append((uri.path, query))
        if uri.path == SHOWCASE:
            data = {'profile': {'uid': UID, 'nickname': 'Ім’я гравця'}, 'ttl': 30,
                    'operators': [{'operator': {'id': op}, 'build': {
                        'operator_id': op, 'level': self.server.level}} for op in OPERATORS]
                                 + [{'operator': {'id': 'chr_hidden'}, 'build': None}]}
        elif uri.path == API + '/openapi.json':
            params = [{'name': key} for key in ('hide_nickname', 'hide_uid')] if self.server.advertise_privacy else []
            data = {'paths': {'/card.png': {'post': {'parameters': params}}}}
        elif uri.path == API + '/builds':
            offset = int(query['offset'])
            data = {'items': [{'id': ('build_one', 'build_two')[offset]}], 'has_more': not offset}
        elif uri.path == SHOWCASE + '/card.png' or uri.path in (
                API + '/builds/build_one/card.png', API + '/builds/build_two/card.png'):
            if self.server.limit_next == query.get('operator') and self.server.limit_next is not None:
                self.server.limit_next = None
                self.reply(429, 'application/json', b'{"error":"png_rate_limited"}', Retry_After='1')
                return
            identity = (f'hide_nickname={query.get("hide_nickname", "0")};'
                        f'hide_uid={query.get("hide_uid", "0")}')
            headers = {'X_Endfield_Card_Privacy': identity} if self.server.confirm_privacy else {}
            self.reply(200, 'image/png', self.server.png, **headers)
            return
        else:
            self.reply(404, 'application/json', b'{"error":"not_found"}')
            return
        self.reply(200, 'application/json', json.dumps(data).encode())

    def do_POST(self):
        uri = urlsplit(self.path)
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.drafts.append((uri.path, data))
        if uri.path == API + '/card.png':
            if self.server.limit_next == data.get('operator_id') and self.server.limit_next is not None:
                self.server.limit_next = None
                self.reply(429, 'application/json', b'{"error":"png_rate_limited"}', Retry_After='1')
                return
            self.reply(200, 'image/png', self.server.png)
        else:
            self.reply(404, 'application/json', b'{"error":"not_found"}')


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Fixture)
        self.server.queries = []
        self.server.drafts = []
        self.server.level = 60
        self.server.limit_next = None
        self.server.confirm_privacy = True
        self.server.advertise_privacy = True
        with BytesIO() as stream:
            Image.new('RGB', (400, 240), (240, 180, 32)).save(stream, 'PNG')
            self.server.png = stream.getvalue()
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)
        self.api = EndfieldClient(f'http://127.0.0.1:{self.server.server_port}',
                                   hide_nickname=True, hide_uid=True)

    def test_downloads_all_visible_cards_and_waits_for_rate_limit(self):
        self.server.limit_next = OPERATORS[1]
        with TemporaryDirectory() as tmp, patch('endfield_hub_api.client.sleep') as pause:
            folder = Path(tmp) / 'all cards'
            paths = self.api.download_uid_cards(UID, folder, template='expedition')
            self.assertEqual(tuple(paths), OPERATORS)
            self.assertEqual(set(folder.iterdir()), set(paths.values()))
            self.assertTrue(all(path.read_bytes() == self.server.png for path in paths.values()))
            pause.assert_called_once_with(1)
        self.assertEqual([data['operator_id'] for _, data in self.server.drafts],
                         [OPERATORS[0], OPERATORS[1], *OPERATORS[1:]])
        self.assertTrue(all(path == API + '/card.png' for path, _ in self.server.drafts))
        self.assertEqual(self.server.queries, [(SHOWCASE, {})])

    def test_decoded_images_outlive_the_response_and_allow_independent_overrides(self):
        image = self.api.get_uid_card_image(UID, OPERATORS[0], hide_uid=False)
        self.assertIsInstance(image, Image.Image)
        self.assertEqual(image.getpixel((0, 0)), (240, 180, 32))
        self.assertEqual(image.resize((6, 3)).size, (6, 3))
        self.assertEqual(self.server.queries[-1][1]['hide_nickname'], '1')
        self.assertEqual(self.server.queries[-1][1]['hide_uid'], '0')
        with TemporaryDirectory() as tmp:
            images = self.api.get_uid_card_images(UID, output_dir=tmp, hide_nickname=False)
            self.assertEqual(tuple(images), OPERATORS)
            file = Path(tmp) / 'transformed.png'
            images[OPERATORS[2]].convert('RGBA').save(file)
            with Image.open(file) as saved:
                self.assertEqual(saved.mode, 'RGBA')
        self.assertEqual(self.server.queries[-1][1]['hide_nickname'], '0')
        self.assertEqual(self.server.queries[-1][1]['hide_uid'], '1')

    def test_missing_privacy_confirmation_never_saves_an_unfiltered_image(self):
        self.server.confirm_privacy = False
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / 'card.png'
            with self.assertRaisesRegex(ProtocolError, 'did not confirm'):
                self.api.get_uid_card_png(UID, output=file, hide_uid=False)
            self.assertFalse(file.exists())
            self.api.get_uid_card_png(UID, output=file, hide_nickname=False, hide_uid=False)
            self.assertTrue(file.exists())

    def test_hub_download_follows_all_pages(self):
        with TemporaryDirectory() as tmp:
            cards = self.api.get_uid_cards_png(UID, source='hub', output_dir=tmp)
            self.assertEqual(tuple(cards), ('build_one', 'build_two'))
            self.assertEqual(len(list(Path(tmp).glob('*.png'))), 2)
        pages = [query['offset'] for path, query in self.server.queries if path == API + '/builds']
        self.assertEqual(pages, ['0', '1'])

    def test_legacy_server_renders_without_player_and_keeps_only_allowed_identity(self):
        self.server.advertise_privacy = False
        uid = self.api.get_uid_card_png(UID, OPERATORS[0])
        self.assertEqual(uid, self.server.png)
        with patch('endfield_hub_api.client._identity_footer', wraps=_identity_footer) as footer:
            with_name = self.api.get_uid_card_image(UID, OPERATORS[0], hide_nickname=False)
            with_uid = self.api.get_uid_card_image(UID, OPERATORS[0], hide_uid=False)
            self.assertEqual([c.args[1] for c in footer.call_args_list], ['Ім’я гравця', f'UID {UID}'])
        self.assertEqual(with_name.width, 400)
        self.assertGreater(with_name.height, 240)
        self.assertEqual(with_uid.size, with_name.size)
        self.assertEqual(with_name.getpixel((0, 0)), (240, 180, 32, 255))
        self.assertEqual(with_uid.getpixel((0, 0)), (240, 180, 32, 255))
        # All three visibility combinations use the same server draft; distinct
        # final images are cached independently by their visible player fields.
        self.assertEqual(self.server.drafts, [(API + '/card.png', {
            'operator_id': OPERATORS[0], 'level': 60})] * 3)
        self.assertFalse(any(path.endswith('/card.png') for path, _ in self.server.queries))
        self.assertEqual([p for p, _ in self.server.queries].count(API + '/openapi.json'), 1)

    def test_menu_and_selected_card_reuse_public_profile_and_png(self):
        menu = self.api.search_uid(UID)
        menu['operators'][0]['build']['level'] = 1  # Client code may customize its copy.
        operator = OPERATORS[0]
        image = self.api.get_uid_card_image(UID, operator)
        self.assertIsInstance(image, Image.Image)
        self.assertEqual(self.api.get_uid_cards_png(UID, limit=1), {operator: self.server.png})
        self.assertEqual(self.server.queries, [(SHOWCASE, {})])
        self.assertEqual(self.server.drafts, [(API + '/card.png', {'operator_id': operator, 'level': 60})])

    def test_disk_cache_reuses_the_png_across_clients_and_checks_build_and_expiry(self):
        with TemporaryDirectory() as tmp:
            def new_client():
                return EndfieldClient(self.api.base_url, hide_nickname=True, hide_uid=True, cache_dir=tmp)

            operator = OPERATORS[0]
            first = new_client()
            self.assertEqual(first.get_uid_card_png(UID, operator), self.server.png)
            second = new_client()
            self.assertEqual(second.get_uid_card_png(UID, operator), self.server.png)
            self.assertEqual(len(self.server.drafts), 1)
            self.server.level = 80
            self.assertEqual(second.search_uid(UID, refresh=True)['operators'][0]['build']['level'], 80)
            self.assertEqual(second.get_uid_card_png(UID, operator), self.server.png)
            self.assertEqual(len(self.server.drafts), 2)
            self.assertEqual(self.server.drafts[-1][1]['level'], 80)
            for file in Path(tmp).rglob('*.png'):
                old = time() - 301
                os.utime(file, (old, old))
            self.assertEqual(new_client().get_uid_card_png(UID, operator), self.server.png)
            self.assertEqual(len(self.server.drafts), 3)
