"""HTTP parity for the signed credential, reversal and idempotent receipts."""
from http.server import ThreadingHTTPServer
import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from support import Room
from sweepslate.http import handler
from sweepslate.permit import read_file
from sweepslate.workshop import Workshop

from test_slate_chain import example


class TestHttpBench(Room):
    def setUp(self):
        super().setUp()
        self.shop.plans.register(example('plate.json'))
        for part in (example('page-b.json'), example('page-a.json')):
            self.shop.pages.ingest('slate', part)
        self.shop.office.issue('slate', 'pair')
        self.shop.office.export('slate', self.home/'pass.json')
        self.shop.fixture.install('chase', read_file(self.home/'pass.json'))
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(str(self.home/'apparatus')))
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'

    def call(self, route):
        with urlopen(f'{self.base}/{route}', timeout=5) as answer:
            return json.loads(answer.read())

    def post(self, route, payload, status=200):
        request = Request(f'{self.base}/{route}', data=json.dumps(payload).encode(), method='POST')
        try:
            with urlopen(request, timeout=5) as answer:
                assert answer.status == status
                return json.loads(answer.read())
        except HTTPError as error:
            assert error.code == status, error.read()
            return json.loads(error.read())

    def test_health_and_wrong_request_leave_blank_untouched(self):
        self.assertTrue(self.call('healthz')['ready'])
        wrong = self.post('cut', example('wrong.json'))
        self.assertEqual(wrong['state'], 'wrong-sweep')
        self.assertEqual(wrong['observed'][:2], [2, 2])
        piece = self.call('piece/chase/left')
        self.assertEqual((piece['count'], piece['confirmed']), (0, False))
        self.assertEqual(self.call('tally/chase')['pieces'], [])

    def test_http_first_reverse_resume_matches_cold_read_and_is_idempotent(self):
        first = self.post('cut', example('first.json'))
        self.assertEqual(first['state'], 'advanced')
        flip = self.post('reverse', example('reverse.json'))
        self.assertEqual(flip['fixture']['polarity'], -1)
        resumed = self.post('cut', example('resume.json'))
        self.assertEqual(resumed['state'], 'confirmed')
        self.assertEqual(resumed['observed'], [2, 2, 4])
        self.assertEqual(Workshop(self.home).station.receipt('chase', 'resume'), resumed)
        receipts = self.call('history/chase')
        before = len(receipts)
        self.assertEqual(self.post('cut', example('resume.json')), resumed)
        self.assertEqual(self.post('cut', example('first.json')), first)
        self.assertEqual(self.post('reverse', example('reverse.json')), flip)
        self.assertEqual(len(self.call('history/chase')), before)
        self.assertEqual(self.call('tally/chase')['pieces'], ['left'])
        self.assertEqual(self.call('inventory/chase')['total_executed_moves'], 2)
