"""Independent file-backed fixtures for each workroom test."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sweepslate.workshop import Workshop
from sweepslate.workshop.samples import CORNER, STRAIGHT, definition, page, request, reverse


class Room(TestCase):
    def setUp(self):
        ram = Path('/dev/shm')
        self.temp = TemporaryDirectory(dir=ram if os.access(ram, os.W_OK) else None)
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.shop = Workshop(self.home)

    def sample(self, name='trial', data=STRAIGHT):
        self.shop.measure(name, data, [1, 3])
        return self.shop.inspection.report(name)

    def paired(self):
        self.sample()
        return self.shop.handoff('trial', 'rack', 'pair')

    def mark(self, key, moves, name='left', finish=True):
        return self.shop.station.cut(request('rack', key, name, moves, finish))

    def flip(self, key='wire', polarity=-1):
        return self.shop.station.reverse(reverse('rack', key, polarity))
