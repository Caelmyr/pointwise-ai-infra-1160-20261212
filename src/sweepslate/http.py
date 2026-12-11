"""HTTP for the independent workbench."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import unquote, urlsplit

from .etch import Station
from .fixture import Fixture, Inventory
from .storage import Files, Hold, canonical


def handler(room):
    files = Files(room)
    fixture, inventory, station = Fixture(files), Inventory(files), Station(files)
    gets = {'healthz': (0, lambda: {'ready': True}), 'fixture': (1, fixture.status),
            'inventory': (1, inventory.overview), 'piece': (2, inventory.inspect),
            'receipt': (2, station.receipt), 'tally': (1, station.tally), 'history': (1, station.history)}
    posts = {'/cut': station.cut, '/reverse': station.reverse}

    class Endpoint(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def respond(self, status, data):
            payload = canonical(data).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def call(self, fn, *args):
            try:
                answer = fn(*args)
            except Hold as error:
                self.respond(409, {'error': str(error)})
            else:
                self.respond(200, answer)

        def do_GET(self):
            group, *parts = [unquote(s) for s in urlsplit(self.path).path.lstrip('/').split('/')]
            target = gets.get(group)
            if target is None or len(parts) != target[0]:
                self.respond(404, {'error': 'unknown workbench route'})
                return
            self.call(target[1], *parts)

        def do_POST(self):
            target = posts.get(urlsplit(self.path).path)
            if target is None:
                self.respond(404, {'error': 'unknown workbench route'})
                return
            try:
                width = int(self.headers.get('Content-Length', '0'))
                if not 1 <= width <= 262144:
                    raise Hold('invalid request payload size')
                value = json.loads(self.rfile.read(width))
            except (ValueError, UnicodeDecodeError) as error:
                self.respond(400, {'error': str(error)})
                return
            self.call(target, value)

    return Endpoint


def serve(room, port):
    with ThreadingHTTPServer(('0.0.0.0', port), handler(room)) as server:
        print(canonical({'port': server.server_port}), flush=True)
        server.serve_forever()
