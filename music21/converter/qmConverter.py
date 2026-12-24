# ------------------------------------------------------------------------------
# Name:         converter/qmConverter.py
# Purpose:      Example of subclassing SubConverter to parse a new format
#
# Authors:      Michael Scott Asato Cuthbert
#
# Copyright:    Copyright © 2015-2026 Michael Scott Asato Cuthbert
# License:      BSD, see license.txt
# ------------------------------------------------------------------------------
'''
This is an example of how converter.subConverters.SubConverter
can be subclassed in order to parse and write an unsupported format
in this case, the format, .qm, consists of a line of letters separated
by spaces:

    C E G D F

and turns each of them into a quarter note in octave 4 in 4/4.

Consult the code to see how it works.  To use, call
`converter.registerSubConverter(converter.qmConverter.QMConverter)`
then `myStream = converter.parse('quarterMusic: C E G D F')`
'''
from __future__ import annotations

from io import IOBase
import pathlib
import typing as t

from music21 import converter
from music21 import meter
from music21 import note
from music21 import stream

if t.TYPE_CHECKING:
    from collections.abc import Iterable

    from music21 import base


class QMConverter(converter.subConverters.SubConverter):
    registerFormats = ('qm', 'quarterMusic')
    registerInputExtensions = ('qm',)
    registerOutputExtensions = ('qm',)

    def parseData(  # type: ignore[override]
        self,
        dataString: str,
        number: int|None = None,
    ) -> None:
        '''
        Parse the data.  The number attribute is not used.

        >>> from music21.converter.qmConverter import QMConverter
        >>> qmc = QMConverter()
        >>> qmc.parseData('C D E G C')
        >>> q_stream = qmc.stream
        >>> q_stream.show('text')
        {0.0} <music21.stream.Measure 1 offset=0.0>
            {0.0} <music21.clef.TrebleClef>
            {0.0} <music21.meter.TimeSignature 4/4>
            {0.0} <music21.note.Note C>
            {1.0} <music21.note.Note D>
            {2.0} <music21.note.Note E>
            {3.0} <music21.note.Note G>
        {4.0} <music21.stream.Measure 2 offset=4.0>
            {0.0} <music21.note.Note C>
            {1.0} <music21.bar.Barline type=final>
        '''
        strDataList = dataString.split()
        s: stream.Part = stream.Part()
        m = meter.TimeSignature('4/4')
        s.insert(0, m)

        for beat in strDataList:
            nObj = note.Note(beat)
            nObj.duration.quarterLength = 1
            s.append(nObj)

        self.stream = s.makeMeasures()

    def parseFile(
        self,
        filePath: str|pathlib.Path,
        number: int|None = None,
        **keywords
    ) -> None:
        '''
        parse a file from disk.  If QMConverter is registered, then any
        file ending in .qm will automatically be parsed.

        >>> import os
        >>> parserPath = common.getSourceFilePath() / 'converter'
        >>> testPath = parserPath / 'quarterMusicTestIn.qm'

        >>> from music21.converter.qmConverter import QMConverter
        >>> qmc = QMConverter()
        >>> qmc.parseFile(testPath)
        >>> s = qmc.stream
        >>> s.show('text')
        {0.0} <music21.stream.Measure 1 offset=0.0>
            {0.0} <music21.clef.TrebleClef>
            {0.0} <music21.meter.TimeSignature 4/4>
            {0.0} <music21.note.Note C>
            {1.0} <music21.note.Note E>
            {2.0} <music21.note.Note G>
            {3.0} <music21.note.Note F>
        {4.0} <music21.stream.Measure 2 offset=4.0>
            {0.0} <music21.note.Note E>
            {1.0} <music21.note.Note D>
            {2.0} <music21.note.Note C>
            {3.0} <music21.bar.Barline type=final>
        '''
        with open(filePath, 'r', encoding='utf-8') as f:
            self.parseData(f.read())

    def write(
        self,
        obj: base.Music21Object,
        fmt: str|None,
        fp: str|pathlib.Path|IOBase|None = None,
        subformats: Iterable[str] = (),
        **keywords
    ) -> pathlib.Path:  # pragma: no cover
        if not isinstance(obj, stream.Stream):
            obj = stream.Stream(obj)

        music = ''
        for n in obj[note.Note]:
            music = music + n.name + ' '
        music += '\n'

        return self.writeDataStream(fp, music)


if __name__ == '__main__':
    import music21
    music21.mainTest()
#     from music21 import common
#
#     converter.registerSubConverter(QMConverter)
#
#     print('\nFILE')
#     print('+++++++++++++++++++++++++')
#
#     parserPath = common.getSourceFilePath() / 'converter'
#     testPath = parserPath / 'quarterMusicTestIn.qm'
#
#     a = converter.parse(testPath)
#
#     a.show('text')
#
#
#     print('\nIn-Line')
#     print('+++++++++++++++++++++++++')
#
#     b = converter.parse('quarterMusic: G C G')
#     b.show('text')
#     print( b.write('qm') )
