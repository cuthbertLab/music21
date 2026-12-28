# ------------------------------------------------------------------------------
# Name:         noteGrouping.py
# Purpose:      Transcribes note groupings into Braille
# Authors:      Jose Cabal-Ugaz
#               Michael Scott Asato Cuthbert
#
# Copyright:    Copyright © 2012-26 Michael Scott Asato Cuthbert
# License:      BSD, see license.txt
# ------------------------------------------------------------------------------
from __future__ import annotations

from collections import OrderedDict
import unittest

from music21 import clef
from music21 import dynamics
from music21 import environment
from music21 import expressions
from music21.braille import basic
from music21.braille.lookup import symbols

environRules = environment.Environment('braille/noteGrouping.py')


class NoteGroupingTranscriber:
    '''
    Object that can transcribe note groupings.
    '''
    def __init__(self, brailleElementGrouping=None):
        self.showLeadingOctave = True
        self.brailleElementGrouping = brailleElementGrouping
        self._upperFirstInFingering = None
        self._showClefSigns = None

        # duplicate of reset
        self.previousNote = None
        self.previousElement = None
        self.trans = []
        self.transText = None

    def reset(self):
        self.previousNote = None
        self.previousElement = None
        self.trans = []
        self.transText = None

    @property
    def showClefSigns(self):
        '''
        Generally, in Braille, clef signs are not used.  However, they
        can be shown for pedagogical purposes or to make a facsimile
        transcription of the sighted text.

        If not set but self.brailleElementGrouping.showClefSigns
        is set, uses that instead.

        >>> ngt = braille.noteGrouping.NoteGroupingTranscriber()
        >>> ngt.showClefSigns
        False
        >>> beg = braille.segment.BrailleElementGrouping()
        >>> ngt.brailleElementGrouping = beg
        >>> ngt.showClefSigns
        False
        >>> beg.showClefSigns = True
        >>> ngt.showClefSigns
        True
        >>> ngt.showClefSigns = False
        >>> ngt.showClefSigns
        False
        '''
        if self._showClefSigns is not None:
            return self._showClefSigns
        elif self.brailleElementGrouping is not None:
            return self.brailleElementGrouping.showClefSigns
        else:
            return False

    @showClefSigns.setter
    def showClefSigns(self, new):
        self._showClefSigns = new

    @property
    def upperFirstInFingering(self):
        '''
        When there are multiple fingering patterns listed at the same time,
        should the highest be listed first (default True) or last?

        If not set but self.brailleElementGrouping.upperFirstInNoteFingering
        is set, uses that instead. (note the slight difference in names: NoteFingering)

        >>> ngt = braille.noteGrouping.NoteGroupingTranscriber()
        >>> ngt.upperFirstInFingering
        True
        >>> beg = braille.segment.BrailleElementGrouping()
        >>> ngt.brailleElementGrouping = beg
        >>> ngt.upperFirstInFingering
        True
        >>> beg.upperFirstInNoteFingering = False
        >>> ngt.upperFirstInFingering
        False
        >>> ngt.upperFirstInFingering = True
        >>> ngt.upperFirstInFingering
        True
        '''
        if self._upperFirstInFingering is not None:
            return self._upperFirstInFingering
        elif self.brailleElementGrouping is not None:
            return self.brailleElementGrouping.upperFirstInNoteFingering
        else:
            return True

    @upperFirstInFingering.setter
    def upperFirstInFingering(self, new):
        self._upperFirstInFingering = new

    def transcribeGroup(self, brailleElementGrouping=None):
        '''
        transcribe a group of notes, possibly excluding certain attributes.

        Returns a (unicode) string of brailleElementGrouping transcribed.

        >>> grouping = braille.segment.BrailleElementGrouping([
        ...     note.Note('C4'), dynamics.Dynamic('p'), note.Note('C#4')])
        >>> ngt = braille.noteGrouping.NoteGroupingTranscriber()
        >>> ngt.transcribeGroup(grouping)
        '⠐⠹⠜⠏⠄⠩⠐⠹'

        Printing the grouping then gives the Braille-English of each sign:

        >>> print(grouping)
        Octave 4 ⠐
        C quarter ⠹
        Word: ⠜
        Dynamic p ⠏
        Dot 3 ⠄
        Accidental sharp ⠩
        Octave 4 ⠐
        C quarter ⠹
        '''
        self.reset()
        if brailleElementGrouping is not None:
            self.brailleElementGrouping = brailleElementGrouping

        for brailleElement in self.brailleElementGrouping:
            self.transcribeOneElement(brailleElement)

        if brailleElementGrouping.withHyphen:
            self.trans.append(symbols['music_hyphen'])

        return ''.join(self.trans)

    def translateNote(self, currentNote):
        '''
        Transcribes a Note, showing its octave only if the previous note requires it.

        >>> ngt = braille.noteGrouping.NoteGroupingTranscriber()
        >>> ngt.translateNote(note.Note('C4'))
        '⠐⠹'
        >>> d = note.Note('D4')
        >>> ngt.translateNote(d)
        '⠱'
        >>> d.editorial.brailleEnglish
        ['D quarter ⠱']
        '''
        if self.previousNote is None:
            doShowOctave = self.showLeadingOctave
        else:
            doShowOctave = basic.showOctaveWithNote(self.previousNote, currentNote)
        brailleNote = basic.noteToBraille(currentNote,
                                          showOctave=doShowOctave,
                                          upperFirstInFingering=self.upperFirstInFingering)
        self.previousNote = currentNote
        return brailleNote

    def translateRest(self, currentRest):
        return basic.restToBraille(currentRest)

    def translateChord(self, currentChord):
        '''
        Transcribes a Chord: one written note, whose octave follows the same
        rules as :meth:`translateNote`, and then intervals.

        >>> ngt = braille.noteGrouping.NoteGroupingTranscriber()
        >>> ngt.brailleElementGrouping = braille.segment.BrailleElementGrouping()
        >>> ngt.translateNote(note.Note('F4'))
        '⠐⠻'
        >>> cMajor = chord.Chord('C4 E4 G4')
        >>> ngt.translateChord(cMajor)
        '⠳⠬⠔'
        >>> for x in cMajor.editorial.brailleEnglish:
        ...     print(x)
        Descending Chord:
        G quarter ⠳
        Interval 3 ⠬
        Interval 5 ⠔
        '''
        currentNote = self.brailleElementGrouping.writtenNote(currentChord)
        if self.previousNote is None:
            doShowOctave = self.showLeadingOctave
        else:
            doShowOctave = basic.showOctaveWithNote(self.previousNote, currentNote)

        descendingChords = self.brailleElementGrouping.descendingChords
        brailleChord = basic.chordToBraille(currentChord,
                                            descending=descendingChords,
                                            showOctave=doShowOctave)
        self.previousNote = currentNote
        return brailleChord

    def translateDynamic(self, currentDynamic):
        brailleDynamic = basic.dynamicToBraille(currentDynamic)
        self.previousNote = None
        self.showLeadingOctave = True
        return brailleDynamic

    def translateTextExpression(self, currentExpression):
        brailleExpression = basic.textExpressionToBraille(currentExpression)
        self.previousNote = None
        self.showLeadingOctave = True
        return brailleExpression

    def translateBarline(self, currentBarline):
        return basic.barlineToBraille(currentBarline)

    def translateClef(self, currentClef):
        '''
        translate Clefs to braille IF self.showClefSigns is True
        '''
        if self.showClefSigns:
            brailleClef = basic.clefToBraille(currentClef)
            self.previousNote = None
            self.showLeadingOctave = True
            return brailleClef

    translateDict = OrderedDict([
        ('Note', translateNote),
        ('Rest', translateRest),
        ('Chord', translateChord),
        ('Dynamic', translateDynamic),
        ('TextExpression', translateTextExpression),
        ('Barline', translateBarline),
        ('Clef', translateClef),
    ])

    def transcribeOneElement(self, el):
        '''
        Transcribe a single element and add it to self.trans, setting self.previousElement
        along the way.

        >>> ngt = braille.noteGrouping.NoteGroupingTranscriber()
        >>> n = note.Note('C4')
        >>> ngt.transcribeOneElement(n)
        >>> ''.join(ngt.trans)
        '⠐⠹'
        >>> ngt.previousElement
        <music21.note.Note C>
        '''
        elClasses = el.classes
        for className, classMethod in self.translateDict.items():
            if className in elClasses:
                addBraille = classMethod(self, el)
                if addBraille is None:  # a clef that is not shown
                    return
                if addBraille == symbols['music_asterisk']:
                    # Music Braille Code 2015, 21.1: the next note must show its octave.
                    self.previousNote = None
                    self.showLeadingOctave = True
                self.trans.append(addBraille)
                break
        else:
            environRules.warn(f'{el} not transcribed to braille.')
            return

        self.optionallyAddDotToPrevious(el)
        self.previousElement = el

    def optionallyAddDotToPrevious(self, el=None):
        '''
        if el is None or not a Dynamic or TextExpression, add a dot-3 Dot
        before the current transcription
        under certain circumstances:

        1. self.previousElement exists
        2. the last character in the current transcription (self.trans) fits the criteria for
           basic.yieldDots()
        3. one of these four.  PreviousElement was:
            a. a Dynamic.
            b. a Clef and clef signs are being transcribed
            c. a TextExpression not ending in "."
            d. transcribed as a music asterisk, which takes a dot
               even before a Dynamic or TextExpression.

        Returns True if a dot as added, or False otherwise.
        '''
        prev = self.previousElement
        if prev is None:
            return False
        if not self.trans:
            return False  # need to consult previous element in translation

        afterAsterisk = self.trans[-2:-1] == [symbols['music_asterisk']]
        if not afterAsterisk and isinstance(el, (dynamics.Dynamic, expressions.TextExpression)):
            return False

        if (afterAsterisk
            or isinstance(prev, dynamics.Dynamic)
            or (isinstance(prev, clef.Clef)
                and self.showClefSigns)
            or (isinstance(prev, expressions.TextExpression)
                # TE is an abbreviation, no extra dot 3 necessary
                and not prev.content.endswith('.'))):
            for dot in basic.yieldDots(self.trans[-1][0]):
                self.trans.insert(-1, dot)  # insert one before the end, not append
                prev.editorial.brailleEnglish.append(f'Dot 3 {dot}')
                return True  # only append max one dot.

        return False


def transcribeNoteGrouping(brailleElementGrouping, showLeadingOctave=True):
    '''
    transcribe a group of notes, possibly excluding certain attributes.

    To be DEPRECATED -- called only by BrailleGrandSegment now.
    '''
    ngt = NoteGroupingTranscriber()
    ngt.showLeadingOctave = showLeadingOctave
    return ngt.transcribeGroup(brailleElementGrouping)


# ------------------------------------------------------------------------------
class Test(unittest.TestCase):

    def testTranscribeGroupWithTextExpression(self):
        '''
        A note after a TextExpression, including an empty one, is transcribed
        after the word sign and the expression's text.
        '''
        from music21 import note
        from music21.braille.segment import BrailleElementGrouping

        for content, expected in (('', '⠐⠹⠜⠐⠱'),
                                  ('dolce', '⠐⠹⠜⠙⠕⠇⠉⠑⠐⠱'),
                                  ('dim.', '⠐⠹⠜⠙⠊⠍⠄⠐⠱')):
            grouping = BrailleElementGrouping([note.Note('C4'),
                                               expressions.TextExpression(content),
                                               note.Note('D4')])
            ngt = NoteGroupingTranscriber()
            self.assertEqual(ngt.transcribeGroup(grouping), expected)

    def testAfterMusicAsterisk(self):
        '''
        After a music asterisk, a note shows its octave, and dot 3 precedes a sign
        with dots 1, 2, or 3, even a word sign.  (Music Braille Code 2015, 21.1)

        AI-assisted (Claude).
        '''
        import contextlib
        import io

        from music21 import chord
        from music21 import note
        from music21.braille.segment import BrailleElementGrouping

        C4 = note.Note('C4')
        complexNote = note.Note('E4', quarterLength=1.25)
        for elements, expected in (
            ([C4, complexNote, C4], '⠐⠹⠜⠢⠔⠐⠹'),
            ([C4, chord.Chord(['E4', 'G4'], quarterLength=1.25), C4], '⠐⠹⠜⠢⠔⠐⠹'),
            ([C4, note.Rest(quarterLength=1.25), C4], '⠐⠹⠜⠢⠔⠐⠹'),
            ([complexNote, note.Note('C#4')], '⠜⠢⠔⠄⠩⠐⠹'),
            ([complexNote, dynamics.Dynamic('p'), C4], '⠜⠢⠔⠄⠜⠏⠐⠹'),
        ):
            ngt = NoteGroupingTranscriber()
            stderr = io.StringIO()
            with self.subTest(elements=elements), contextlib.redirect_stderr(stderr):
                self.assertEqual(ngt.transcribeGroup(BrailleElementGrouping(elements)), expected)
            self.assertIn('cannot be transcribed to braille', stderr.getvalue())

    def testDotAfterDynamicBeforeHiddenClef(self):
        '''
        A clef that is not shown does not come between a dynamic and its dot 3.
        '''
        from music21 import note
        from music21.braille.segment import BrailleElementGrouping

        grouping = BrailleElementGrouping([dynamics.Dynamic('p'),
                                           clef.BassClef(),
                                           note.Note('C#4')])
        self.assertEqual(NoteGroupingTranscriber().transcribeGroup(grouping), '⠜⠏⠄⠩⠐⠹')

    def testNoteAfterPartlyTranscribedNote(self):
        '''
        Tests that the first note after a music asterisk has an octave mark even if it would
        not normally need one.  The next note follows the normal rules.
        '''
        import contextlib
        import io

        from music21 import note
        from music21.braille.segment import BrailleElementGrouping

        microtonal = note.Note('D4')
        microtonal.pitch.microtone = 20
        grouping = BrailleElementGrouping([note.Note('C4'), microtonal, note.Note('E4')])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(NoteGroupingTranscriber().transcribeGroup(grouping), '⠐⠹⠜⠢⠔⠐⠱⠫')


if __name__ == '__main__':
    import music21
    music21.mainTest(Test)  # , runTest='testGetRawSegments')
