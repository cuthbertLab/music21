'''
Tests for music21.  Come v12, they leave the nest: `test` moves out of the inner
`music21` directory to a sunny spot of its own!
'''
from __future__ import annotations

__all__ = [
    'base',
    'beam',
    'chord',
    'clef',
    'expressions',
    'interval',
    'metadata',
    'note',
    'pitch',
    'repeat',
    'serialization',
]

# multiprocessTest skips any module here that is not imported
from music21.test import base
from music21.test import beam
from music21.test import chord
from music21.test import clef
from music21.test import expressions
from music21.test import interval
from music21.test import metadata
from music21.test import note
from music21.test import pitch
from music21.test import repeat
from music21.test import serialization

_DOC_IGNORE_MODULE_OR_PACKAGE = True
