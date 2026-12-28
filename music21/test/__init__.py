'''
Tests for music21.  In v12 these will be moved up a directory (next to docs, making the
inner music21 directory just for code and corpus).
'''
from __future__ import annotations

# List and import every test module here or multiprocessTest will not run it.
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

# List and import every test module here or multiprocessTest will not run it.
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
