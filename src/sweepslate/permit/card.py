"""Sealed gauge values for one physical production scope."""
from dataclasses import dataclass
import re

from sweepslate.storage import Hold, fingerprint
from sweepslate.survey import Plan
from sweepslate.vectors import Motion, Span

OPTIONS = {'master': ('main',), 'pair': ('left', 'right')}
DIGEST = re.compile('[0-9a-f]{64}')


@dataclass(frozen=True)
class Target:
    span: Span
    motion: Motion

    def entry(self):
        return {'span': self.span.pack(), 'motion': self.motion.pack()}


@dataclass(frozen=True)
class Capsule:
    shape: Plan
    mode: str
    evidence: str
    targets: dict

    def content(self):
        return {'plan': self.shape.record(), 'mode': self.mode, 'evidence': self.evidence,
                'targets': {label: target.entry() for label, target in self.targets.items()}}

    def seal(self):
        body = self.content()
        return {'version': 1, 'body': body, 'identity': fingerprint(body)}

    def material(self):
        return self.shape.name

    def lengths(self):
        return {key: target.span.width() for key, target in self.targets.items()}


def choice(mode):
    if not isinstance(mode, str) or mode not in OPTIONS:
        raise Hold('scope must be master or pair')
    return OPTIONS[mode]


def validated(raw):
    if not isinstance(raw, dict) or raw.keys() != {'version', 'body', 'identity'}:
        raise Hold('invalid permit envelope')
    if type(raw['version']) is not int or raw['version'] != 1:
        raise Hold('unsupported permit version')
    data = raw['body']
    if not isinstance(data, dict) or data.keys() != {'plan', 'mode', 'targets', 'evidence'}:
        raise Hold('invalid permit body')
    if fingerprint(data) != raw['identity']:
        raise Hold('permit identity does not match contents')
    shape, mode, evidence = Plan.load(data['plan']), data['mode'], data['evidence']
    if not isinstance(evidence, str) or DIGEST.fullmatch(evidence) is None:
        raise Hold('invalid evidence fingerprint')
    names, windows = choice(mode), shape.windows()
    targets = data['targets']
    if not isinstance(targets, dict) or targets.keys() != set(names):
        raise Hold('permit piece set differs from its mode')
    accepted = {}
    for label in names:
        record = targets[label]
        if not isinstance(record, dict) or record.keys() != {'span', 'motion'}:
            raise Hold('invalid target')
        span = Span.read(record['span'], shape.extent)
        if span != windows[label]:
            raise Hold('piece interval differs from surveyed shape')
        accepted[label] = Target(span, Motion.from_record(record['motion']))
    return Capsule(shape, mode, evidence, accepted)
