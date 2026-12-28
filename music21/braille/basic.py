# ------------------------------------------------------------------------------
# Name:         basic.py
# Purpose:      music21 class which allows transcription of music21Object instances to braille.
# Authors:      Jose Cabal-Ugaz
#               Bo-cheng (Sponge) Jhan (Clef routines)
#               Michael Scott Asato Cuthbert
#
# Copyright:    Copyright © 2011-26 Michael Scott Asato Cuthbert
# License:      BSD, see license.txt
# ------------------------------------------------------------------------------
r'''
Basic tools for working with Braille in `music21`.  Most users will not need to
use these.  Simply call `.show('braille')` or `.show('braille.ascii')`

>>> soprano = corpus.parse('bwv66.6').parts[0]
>>> #_DOCS_SHOW soprano.show('braille.ascii')
>>> print(converter.toData(soprano, 'braille.ascii'))  # _DOCS_HIDE
                     %%%.C
    #J .DJ [W?<L$ ?W[<L? IJ\]<L[ WW]$ [W?<L?
      "[W?[ \]R<L Q]]@C ]G%F]<L<K

Normally this would open up in a new window.  But to store the data, use
`converter.toData(..., 'braille')`.  Here we show this in Unicode braille
(the default for format braille)

>>> data = converter.toData(soprano, 'braille')
>>> print(data)
    ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠩⠩⠩⠨⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
    ⠼⠚⠀⠨⠙⠚⠀⠪⠺⠹⠣⠇⠫⠀⠹⠺⠪⠣⠇⠹⠀⠊⠚⠳⠻⠣⠇⠪⠀⠺⠺⠻⠫⠀⠪⠺⠹⠣⠇⠹
    ⠀⠀⠐⠪⠺⠹⠪⠀⠳⠻⠗⠣⠇⠀⠟⠻⠻⠈⠉⠀⠻⠛⠩⠋⠻⠣⠇⠣⠅

Any :class:`~music21.base.Music21Object` which cannot be transcribed in
:mod:`~music21.braille.basic` returns a music asterisk (⠜⠢⠔), the sign for
a transcriber's note, and outputs a warning to the console, rather than raising an exception.
This is so that a transcription of a :class:`~music21.stream.Stream` in
:class:`~music21.braille.translate` is completed as thoroughly as possible.
If only part of an object cannot be transcribed, such as one character of a tempo marking or
the microtone of a note, the rest is written after the asterisk.
`Music21` does not write the transcriber's note, which should say what is missing.

For those who do not read braille, each object's `.editorial.brailleEnglish`
says in English what each sign means:

>>> dSharp = note.Note('D#4')
>>> braille.basic.noteToBraille(dSharp)
'⠩⠐⠱'
>>> dSharp.editorial.brailleEnglish
['Accidental sharp ⠩', 'Octave 4 ⠐', 'D quarter ⠱']

* Changed in v11: objects that cannot be transcribed return a music asterisk.
'''


from __future__ import annotations

from collections.abc import Iterator
import copy
import re
import typing as t
import unicodedata
import unittest

from music21 import articulations
from music21 import clef
from music21 import duration
from music21 import environment
from music21 import exceptions21
from music21 import expressions
from music21 import interval
from music21 import note

from music21.braille import lookup
from music21.common import stringTools

if t.TYPE_CHECKING:
    from music21 import pitch
    from music21 import tempo

# Add aliases to lookup tables ONLY if it will be used in many contexts
# if it is used in only one function, make the alias there.
alphabet = lookup.alphabet
ascii_chars = lookup.ascii_chars
symbols = lookup.symbols
musicAsterisk = symbols['music_asterisk']
asteriskEnglish = f'asterisk - needs transcriber note {musicAsterisk}'

environRules = environment.Environment('basic.py')

beamStatus: dict[str, bool] = {}

# Attributes that the translator currently sets on Music21Objects
# that should be cleaned up after transcription
# TODO: store these in Editorial or in some sort of a translator object or mapping in the future
TEMPORARY_ATTRIBUTES = ['beginLongBracketSlur',
                        'endLongBracketSlur',
                        'beginLongDoubleSlur',
                        'endLongDoubleSlur',
                        'shortSlur',
                        'beamStart',
                        'beamContinue',
                        'graceSign',
                        'valueSign']

# ------------------------------------------------------------------------------
# music21Object to braille unicode methods

def barlineToBraille(music21Barline):
    r'''
    Takes in a :class:`~music21.bar.Barline` and returns its representation
    as a braille string in UTF-8 unicode.

    .. note:: Only dashed, double barlines, and final barlines can be transcribed.

    >>> from music21.braille.basic import barlineToBraille
    >>> doubleBarline = bar.Barline('double')
    >>> print(barlineToBraille(doubleBarline))
    ⠣⠅⠄
    >>> finalBarline = bar.Barline('final')
    >>> print(barlineToBraille(finalBarline))
    ⠣⠅
    >>> finalBarline.editorial.brailleEnglish
    ['Barline final ⠣⠅']

    Heavy gives an "unusual barline" symbol

    >>> heavyBarline = bar.Barline('heavy')
    >>> print(barlineToBraille(heavyBarline))
    ⠇
    '''
    try:
        brailleBarline = lookup.barlines[music21Barline.type]
        music21Barline.editorial.brailleEnglish = [
            f'Barline {music21Barline.type} {brailleBarline}']
        return brailleBarline
    except KeyError:  # pragma: no cover
        environRules.warn(f'Barline {music21Barline} cannot be transcribed to braille.')
        music21Barline.editorial.brailleEnglish = [
            f'Barline {music21Barline.type}: {asteriskEnglish}']
        return musicAsterisk


def chordToBraille(music21Chord, descending=True, showOctave=True):
    '''
    Takes in a :class:`~music21.chord.Chord` and returns its representation
    as a braille string in UTF-8 unicode.

    In braille, only one pitch of a chord is brailled, with the rest represented
    as numeric intervals from that one pitch. If descending is True, the highest
    (sounding) pitch is brailled, and intervals are labeled in descending order;
    if descending is False, the lowest (sounding) pitch is brailled, and the
    intervals are labeled in ascending order. Convention dictates that chords
    found in the treble clef are brailled descending, and those found in the bass
    clef are brailled ascending.

    If showOctave is True, the octave of the brailled pitch is shown. Other
    octave marks are shown in context relative to the brailled pitch.

    >>> from music21.braille.basic import chordToBraille
    >>> gMajorTriadA = chord.Chord(['G4', 'B4', 'D5', 'G5'], quarterLength=4.0)
    >>> print(chordToBraille(gMajorTriadA, descending=True))
    ⠨⠷⠼⠴⠤
    >>> gMajorTriadB = chord.Chord(['G2', 'B2', 'D3', 'G3'], quarterLength=4.0)
    >>> print(chordToBraille(gMajorTriadB, descending=False))
    ⠘⠷⠬⠔⠤
    >>> gMajorTriadRightHand = chord.Chord(['D4', 'B4', 'G5'], quarterLength=4.0)
    >>> print(chordToBraille(gMajorTriadRightHand, descending=True))
    ⠨⠷⠴⠼
    >>> gMajorTriadLeftHand = chord.Chord(['G2', 'D3', 'B3'], quarterLength=4.0)
    >>> print(chordToBraille(gMajorTriadLeftHand, descending=False))
    ⠘⠷⠔⠬
    >>> cMajorTriadRightHand = chord.Chord(['C4', 'E5'], quarterLength=4.0)
    >>> print(chordToBraille(cMajorTriadRightHand, descending=True))
    ⠨⠯⠐⠬
    >>> cMajorTriadLeftHand = chord.Chord(['C2', 'E3'], quarterLength=4.0)
    >>> print(chordToBraille(cMajorTriadLeftHand, descending=False))
    ⠘⠽⠸⠬
    >>> cMajorSeventhRightHand = chord.Chord(['C6', 'E5', 'B4'], quarterLength=4.0)
    >>> print(chordToBraille(cMajorSeventhRightHand, descending=True))
    ⠰⠽⠴⠌
    >>> cMajorSeventhLeftHand = chord.Chord(['G2', 'E3', 'E4'], quarterLength=4.0)
    >>> print(chordToBraille(cMajorSeventhLeftHand, descending=False))
    ⠘⠷⠴⠐⠴

    >>> chordWithoutAccidentals = chord.Chord(['C4', 'E4', 'F4'], quarterLength=4.0)
    >>> print(chordToBraille(chordWithoutAccidentals, descending=True))
    ⠐⠿⠌⠼

    >>> chordWithAccidentals = chord.Chord(['C4', 'E-4', 'F#4'], quarterLength=4.0)
    >>> chordWithAccidentals.pitches[0].accidental = 'natural'
    >>> print(chordToBraille(chordWithAccidentals, descending=True))
    ⠩⠐⠿⠣⠌⠡⠼
    >>> for x in chordWithAccidentals.editorial.brailleEnglish:
    ...     print(x)
    Descending Chord:
    Accidental sharp ⠩
    Octave 4 ⠐
    F whole ⠿
    Accidental flat ⠣
    Interval 2 ⠌
    Accidental natural ⠡
    Interval 4 ⠼
    '''
    music21Chord.editorial.brailleEnglish = []
    allPitches = sorted(music21Chord.pitches)
    direction = 'Descending'
    if descending:
        allPitches.reverse()
    else:
        direction = 'Ascending'

    chordTrans = []
    # "base" not "bass" is right. It's the pitch the intervals are counted from, and that's
    # only the bass when the chord is read upward, as in bass clef. In treble clef chords are
    # read downward, so basePitch is the top note.
    basePitch = allPitches[0]
    initNote = note.Note(basePitch)
    initNote.duration = copy.deepcopy(music21Chord.duration)
    for attribute in ('graceSign', 'valueSign'):
        if hasattr(music21Chord, attribute):
            setattr(initNote, attribute, getattr(music21Chord, attribute))
    initNote.expressions = [
        expr for expr in music21Chord.expressions if isinstance(expr, expressions.Ornament)]
    brailleNote = noteToBraille(
        music21Note=initNote,
        showOctave=showOctave
    )
    if brailleNote == musicAsterisk:  # pragma: no cover
        environRules.warn(f'Chord {music21Chord} cannot be transcribed to braille.')
        music21Chord.editorial.brailleEnglish.append(f'{music21Chord}: {asteriskEnglish}')
        return musicAsterisk
    chordTrans.append(brailleNote)
    englishJoined = '\n'.join(initNote.editorial.get('brailleEnglish', []))
    music21Chord.editorial.brailleEnglish.append(
        f'{direction} Chord:\n{englishJoined}'
    )

    for currentPitchIndex in range(1, len(allPitches)):
        currentPitch = allPitches[currentPitchIndex]
        intervalTrans = []
        intervalEnglish = []
        handlePitchWithAccidental(currentPitch, intervalTrans, intervalEnglish)
        intervalDistance = interval.notesToGeneric(basePitch, currentPitch).undirected
        if intervalDistance > 8:
            intervalDistance = (intervalDistance - 1) % 7 + 1
            if currentPitchIndex == 1:
                brailleOctave = pitchToOctave(currentPitch)
                intervalTrans.append(brailleOctave)
                intervalEnglish.append(
                    f'Octave {currentPitch.octave} {brailleOctave}')
            else:
                previousPitch = allPitches[currentPitchIndex - 1]
                relativeIntervalDist = interval.notesToGeneric(previousPitch,
                                                               currentPitch).undirected
                if relativeIntervalDist >= 8:
                    brailleOctave = pitchToOctave(currentPitch)
                    intervalTrans.append(brailleOctave)
                    intervalEnglish.append(
                        f'Octave {currentPitch.octave} {brailleOctave}'
                    )
        elif intervalDistance == 1:
            brailleOctave = pitchToOctave(currentPitch)
            intervalTrans.append(brailleOctave)
            intervalEnglish.append(
                f'Octave {currentPitch.octave} {brailleOctave}')
        if intervalDistance == 1:
            intervalDistance = 8
        intervalTrans.append(lookup.intervals[intervalDistance])
        intervalEnglish.append(
            f'Interval {intervalDistance} {lookup.intervals[intervalDistance]}'
        )
        brailleInterval = ''.join(intervalTrans)
        missing = pitchPartsWithoutSigns(currentPitch)
        if missing:
            brailleInterval = addAsterisk(brailleInterval, warnOfMissing(missing, music21Chord),
                                          intervalEnglish)
        chordTrans.append(brailleInterval)
        music21Chord.editorial.brailleEnglish.extend(intervalEnglish)
    return ''.join(chordTrans)


def pitchToOctave(music21PitchOrInt):
    # noinspection PyShadowingNames
    '''
    takes a pitch object and returns the brailling for the octave.

    Can also be given an int specifying the octave.

    Expands the definition given in Degarmo Ch 7 to allow even less commonly used octaves such
    as -1, and > 8 by tripling, etc. the number of octave marks.

    >>> pitchToOctave = braille.basic.pitchToOctave
    >>> print(pitchToOctave(pitch.Pitch('C4')))
    ⠐
    >>> print(pitchToOctave(pitch.Pitch('B-4')))
    ⠐
    >>> print(pitchToOctave(4))
    ⠐
    >>> print(pitchToOctave(3))
    ⠸
    >>> print(pitchToOctave(2))
    ⠘
    >>> print(pitchToOctave(1))
    ⠈
    >>> print(pitchToOctave(0))
    ⠈⠈
    >>> print(pitchToOctave(-1))
    ⠈⠈⠈
    >>> print(pitchToOctave(5))
    ⠨
    >>> print(pitchToOctave(6))
    ⠰
    >>> print(pitchToOctave(7))
    ⠠
    >>> print(pitchToOctave(8))
    ⠠⠠
    >>> print(pitchToOctave(9))
    ⠠⠠⠠
    '''
    if hasattr(music21PitchOrInt, 'octave'):
        octave = music21PitchOrInt.octave
    else:
        octave = music21PitchOrInt

    if octave in lookup.octaves:
        return lookup.octaves[octave]
    elif octave < 1:
        return lookup.octaves[1] * (2 - octave)
    elif octave > 7:
        return lookup.octaves[7] * (octave - 6)


def clefToBraille(music21Clef, keyboardHandSwitched=False):
    '''
    Takes in a :class:`~music21.clef.Clef` and returns its representation
    as a braille string in UTF-8 unicode.

    Only :class:`~music21.clef.GClef`, :class:`~music21.clef.CClef`,
    :class:`~music21.clef.FClef`, :class:`~music21.clef.NoClef` and
    their subclasses (such as :class:`~music21.clef.TrebleClef`,
    :class:`~music21.clef.BassClef`) can be transcribed.

    If keyboardHandSwitched is True, the suffix of the brailled clef changes from dots
    1-2-3 to dots 1-3. In scores of keyboard instruments, this change indicates
    that the playing hand differs from which implied by the clef. (E.g. A G clef
    in the left-hand part of a piano score needs the change of suffix.) Note
    that changeSuffix works only for G and F clefs.

    >>> from music21.braille.basic import clefToBraille
    >>> trebleClef = clef.TrebleClef()
    >>> print(clefToBraille(trebleClef))
    ⠜⠌⠇
    >>> trebleClef.editorial.brailleEnglish
    ['Treble Clef ⠜⠌⠇']
    >>> print(clefToBraille(trebleClef, keyboardHandSwitched=True))
    ⠜⠌⠅
    >>> bassClef = clef.BassClef()
    >>> print(clefToBraille(bassClef))
    ⠜⠼⠇
    >>> print(clefToBraille(bassClef, keyboardHandSwitched=True))
    ⠜⠼⠅

    >>> altoClef = clef.AltoClef()
    >>> print(clefToBraille(altoClef))
    ⠜⠬⠇
    >>> tenorClef = clef.TenorClef()
    >>> print(clefToBraille(tenorClef))
    ⠜⠬⠐⠇
    >>> noClef = clef.NoClef()
    >>> clefToBraille(noClef) == ''
    True
    >>> sopranoClef = clef.SopranoClef()
    >>> print(f'{sopranoClef.sign}, {sopranoClef.line}, {clefToBraille(sopranoClef)}')
    C, 1, ⠜⠬⠈⠇
    '''
    clefNames = {
        'FrenchViolinClef': 'French Violin',
        'TrebleClef': 'Treble',
        'GSopranoClef': 'G-soprano',
        'SopranoClef': 'Soprano',
        'MezzoSopranoClef': 'Mezzo-soprano',
        'AltoClef': 'Alto',
        'TenorClef': 'Tenor',
        'CBaritoneClef': 'C-baritone',
        'FBaritoneClef': 'F-baritone',
        'BassClef': 'Bass',
        'SubBassClef': 'Sub-bass'
    }
    if isinstance(music21Clef, clef.NoClef):
        music21Clef.editorial.brailleEnglish = [f'No Clef {music21Clef}']
        return ''
    clefs = lookup.clefs
    brailleClef = clefs['prefix']
    try:
        brailleClef += clefs[music21Clef.sign][music21Clef.line]
        showSwitched = keyboardHandSwitched and isinstance(
            music21Clef,
            (clef.TrebleClef, clef.Treble8vbClef, clef.Treble8vaClef,
             clef.BassClef, clef.Bass8vbClef, clef.Bass8vaClef))
        brailleClef += clefs['suffix'][showSwitched]
        try:
            music21Clef.editorial.brailleEnglish = (
                [clefNames[music21Clef.__class__.__name__] + f' Clef {brailleClef}']
            )
        except KeyError:  # pragma: no cover
            music21Clef.editorial.brailleEnglish = [f'Unnamed Clef {music21Clef}']
        if showSwitched:
            music21Clef.editorial.brailleEnglish.append(' Keyboard hand switched')
        return brailleClef
    except KeyError:  # pragma: no cover
        environRules.warn(f'Clef {music21Clef} cannot be transcribed to braille.')
        music21Clef.editorial.brailleEnglish = [f'{music21Clef}: {asteriskEnglish}']
        return musicAsterisk


def dynamicToBraille(music21Dynamic, precedeByWordSign=True):
    '''
    Takes in a :class:`~music21.dynamics.Dynamic` and returns its
    :attr:`~music21.dynamics.Dynamic.value` as a braille string in
    UTF-8 unicode.

    If precedeByWordSign is True, the value is preceded by a word
    sign (⠜).

    >>> from music21.braille.basic import dynamicToBraille
    >>> print(dynamicToBraille(dynamics.Dynamic('f')))
    ⠜⠋
    >>> pianissimo = dynamics.Dynamic('pp')
    >>> print(dynamicToBraille(pianissimo))
    ⠜⠏⠏
    >>> pianissimo.editorial.brailleEnglish
    ['Word: ⠜', 'Dynamic pp ⠏⠏']
    '''
    dynamicTrans = []
    music21Dynamic.editorial.brailleEnglish = []
    text, unknown = splitUnknownCharacters(music21Dynamic.value, isTextExpression=True)
    if text:
        if precedeByWordSign:
            dynamicTrans.append(symbols['word'])
            music21Dynamic.editorial.brailleEnglish.append(f'Word: {symbols["word"]}')
        brailleDynamic = wordToBraille(text, isTextExpression=True)
        music21Dynamic.editorial.brailleEnglish.append(f'Dynamic {text} {brailleDynamic}')
        dynamicTrans.append(brailleDynamic)

    brailleText = ''.join(dynamicTrans)
    if unknown:
        environRules.warn(
            f"Dynamic {music21Dynamic}: '{unknown}' cannot be transcribed to braille.")
        return addAsterisk(brailleText, unknown, music21Dynamic.editorial.brailleEnglish)
    return brailleText


def instrumentToBraille(music21Instrument):
    '''
    Takes in a :class:`~music21.instrument.Instrument` and returns its "best name"
    as a braille string in UTF-8 unicode.

    >>> from music21.braille.basic import instrumentToBraille
    >>> bassoon = instrument.Bassoon()
    >>> print(instrumentToBraille(bassoon))
    ⠠⠃⠁⠎⠎⠕⠕⠝
    >>> bassoon.editorial.brailleEnglish
    ['Instrument Bassoon ⠠⠃⠁⠎⠎⠕⠕⠝']
    >>> print(instrumentToBraille(instrument.BassClarinet()))
    ⠠⠃⠁⠎⠎⠀⠉⠇⠁⠗⠊⠝⠑⠞
    '''
    music21Instrument.editorial.brailleEnglish = []
    text, unknown = splitUnknownCharacters(music21Instrument.bestName())
    if unknown:
        environRules.warn(
            f"Instrument {music21Instrument}: '{unknown}' cannot be transcribed to braille.")
        if not text:
            return addAsterisk('', unknown, music21Instrument.editorial.brailleEnglish)

    brailleInst = symbols['space'].join([wordToBraille(word) for word in text.split()])
    music21Instrument.editorial.brailleEnglish.append(f'Instrument {text} {brailleInst}')
    if unknown:
        return addAsterisk(brailleInst, unknown, music21Instrument.editorial.brailleEnglish)
    return brailleInst


def keySigToBraille(music21KeySignature, outgoingKeySig=None):
    '''
    Takes in a :class:`~music21.key.KeySignature` and returns its representation
    in braille as a string in UTF-8 unicode.

    >>> from music21.braille.basic import keySigToBraille
    >>> print(keySigToBraille(key.KeySignature(4)))
    ⠼⠙⠩

    If given an old key signature, then its cancellation will be applied before
    and in relation to the new key signature.

    >>> print(keySigToBraille(key.KeySignature(0), outgoingKeySig = key.KeySignature(-3)))
    ⠡⠡⠡
    >>> twoSharps = key.KeySignature(2)
    >>> print(keySigToBraille(twoSharps, outgoingKeySig=key.KeySignature(3)))
    ⠡⠩⠩
    >>> twoSharps.editorial.brailleEnglish
    ['Key Signature 1 natural(s) ⠡', 'Key Signature 2 sharp(s) ⠩⠩']
    '''
    naturals = lookup.naturals
    music21KeySignature.editorial.brailleEnglish = []
    incomingSharps = music21KeySignature.sharps
    try:
        ks_braille = lookup.keySignatures[incomingSharps]
    except KeyError:
        environRules.warn(
            f'Incoming Key Signature {music21KeySignature} cannot be transcribed to braille.'
        )
        music21KeySignature.editorial.brailleEnglish.append(
            f'Key Signature {music21KeySignature}: {asteriskEnglish}'
        )
        return musicAsterisk

    if incomingSharps > 0:
        music21KeySignature.editorial.brailleEnglish.append(
            f'Key Signature {incomingSharps} sharp(s) {ks_braille}'
        )
    else:
        music21KeySignature.editorial.brailleEnglish.append(
            f'Key Signature {abs(incomingSharps)} flat(s) {ks_braille}'
        )
    if outgoingKeySig is None:
        return ks_braille

    outgoingSharps = outgoingKeySig.sharps
    absOutgoing = abs(outgoingSharps)
    absIncoming = abs(incomingSharps)

    trans = []

    try:
        if (incomingSharps == 0
                or outgoingSharps == 0
                or (outgoingSharps / absOutgoing) != (incomingSharps / absIncoming)):
            trans.append(naturals[absOutgoing])
            music21KeySignature.editorial.brailleEnglish.insert(
                0,
                f'Key Signature {absOutgoing} natural(s) {naturals[absOutgoing]}')
        elif absOutgoing >= absIncoming:
            numNaturals = absOutgoing - absIncoming
            naturalsPrint = naturals[numNaturals]
            trans.append(naturalsPrint)
            music21KeySignature.editorial.brailleEnglish.insert(
                0,
                f'Key Signature {numNaturals} natural(s) {naturalsPrint}'
            )
        trans.append(ks_braille)
        return ''.join(trans)

    except KeyError:  # pragma: no cover
        environRules.warn(
            f'Outgoing Key Signature {outgoingKeySig} cannot be transcribed to braille.')
        music21KeySignature.editorial.brailleEnglish.append(f'{outgoingKeySig} naturals=None')
        return ks_braille


def metronomeMarkToBraille(music21MetronomeMark):
    '''
    Takes in a :class:`~music21.tempo.MetronomeMark` and returns it as a
    braille string in UTF-8 unicode.
    The format is (note C with duration of metronome's referent)(metronome symbol)(number/bpm).

    >>> from music21.braille.basic import metronomeMarkToBraille
    >>> mm1 = tempo.MetronomeMark(number=80, referent=note.Note(type='half'))
    >>> print(metronomeMarkToBraille(mm1))
    ⠝⠶⠼⠓⠚
    >>> mm1.editorial.brailleEnglish
    ['Metronome Note C half ⠝', 'Metronome symbol ⠶', 'Metronome number 80 ⠼⠓⠚']
    >>> mm2 = tempo.MetronomeMark(number=135, referent=note.Note(quarterLength=0.5))
    >>> print(metronomeMarkToBraille(mm2))
    ⠙⠶⠼⠁⠉⠑

    >>> mm3 = tempo.MetronomeMark(numberSounding=80)
    >>> metronomeMarkToBraille(mm3)
    ''
    '''
    if music21MetronomeMark.number is None:
        return ''

    music21MetronomeMark.editorial.brailleEnglish = []
    try:
        metroTrans = []
        metroNote = note.Note('C4', quarterLength=music21MetronomeMark.referent.quarterLength)
        brailleNote = noteToBraille(metroNote, showOctave=False)
        metroTrans.append(brailleNote)
        englishJoined = ' '.join(metroNote.editorial.get('brailleEnglish', []))
        music21MetronomeMark.editorial.brailleEnglish.append(
            f'Metronome Note {englishJoined}'
        )
        metroTrans.append(symbols['metronome'])
        music21MetronomeMark.editorial.brailleEnglish.append(
            f'Metronome symbol {symbols["metronome"]}'
        )
        brailleNumber = numberToBraille(music21MetronomeMark.number)
        metroTrans.append(brailleNumber)
        music21MetronomeMark.editorial.brailleEnglish.append(
            f'Metronome number {music21MetronomeMark.number} {brailleNumber}'
        )
        return ''.join(metroTrans)
    except BrailleBasicException as numberException:  # pragma: no cover
        environRules.warn(f'Metronome Mark {music21MetronomeMark}: {numberException}')
        # drop the signs logged above: only the asterisk is brailled
        music21MetronomeMark.editorial.brailleEnglish = [
            f'{music21MetronomeMark}: {asteriskEnglish}']
        return musicAsterisk


def yieldBrailleArticulations(noteEl):
    # noinspection PyShadowingNames
    '''
    Generator that yields braille before note articulations from a given note.
    Might yield nothing.

    "When a staccato or staccatissimo is shown with any of the other
    [before note expressions], it is brailled first."

    "The up-bow and down-bow marks for bowed string instruments are brailled before any other
    signs from Column A and before an ornament." (BMTM, 114)

    Beyond that, we yield in alphabetical order, which happens to satisfy this:
    "When an accent is shown with a tenuto, the accent is brailled first." (BMTM, 113)

    For reference:

    >>> brailleArt = braille.lookup.beforeNoteExpr
    >>> print(brailleArt['tenuto'])
    ⠸⠦
    >>> print(brailleArt['staccato'])
    ⠦
    >>> print(brailleArt['accent'])
    ⠨⠦

    >>> brailleBowings = braille.lookup.bowingSymbols
    >>> print(brailleBowings['down bow'])
    ⠣⠃
    >>> print(brailleBowings['up bow'])
    ⠣⠄

    >>> n = note.Note()
    >>> n.articulations.append(articulations.DownBow())
    >>> n.articulations.append(articulations.Tenuto())
    >>> n.articulations.append(articulations.Staccato())
    >>> n.articulations.append(articulations.Accent())
    >>> n.articulations.append(articulations.Scoop())
    >>> n.articulations.append(articulations.Doit())  # example unsupported articulation

    This will yield in order: DownBow, Staccato, Accent, Tenuto, Scoop.

    >>> for brailleArt in braille.basic.yieldBrailleArticulations(n):
    ...     print(brailleArt)
    ⠣⠃
    ⠦
    ⠨⠦
    ⠸⠦
    ⠣⠄⠉
    '''
    def _brailleArticulationsSortKey(inner_articulation):
        isBowing = isinstance(inner_articulation, articulations.Bowing)
        isStaccato = isinstance(inner_articulation, articulations.Staccato)
        isSlide = isinstance(inner_articulation, articulations.IndeterminateSlide)
        # need True to sort before False (reverse alphabetical), except for slides
        return (not isBowing, not isStaccato, isSlide, inner_articulation.name)

    if hasattr(noteEl, 'articulations'):  # should be True, but safe side.
        for art in sorted(noteEl.articulations, key=_brailleArticulationsSortKey):
            if art.name in lookup.bowingSymbols:
                brailleArt = lookup.bowingSymbols[art.name]
            elif art.name in lookup.beforeNoteExpr:
                brailleArt = lookup.beforeNoteExpr[art.name]
            elif art.name in lookup.slidesBeforeNote:
                brailleArt = lookup.slidesBeforeNote[art.name]
            else:
                continue
            if 'brailleEnglish' in noteEl.editorial:
                noteEl.editorial.brailleEnglish.append(f'Articulation {art.name} {brailleArt}')
            yield brailleArt


def noteToBraille(
    music21Note: note.Note,
    *,
    showOctave=True,
    upperFirstInFingering=True
):
    '''
    Given a :class:`~music21.note.Note`, returns the appropriate braille
    characters as a string in UTF-8 unicode.

    The format for note display in braille is the accidental (if necessary)
    + octave (if necessary) + pitch name with length.

    If the note has an :class:`~music21.pitch.Accidental`, the accidental is always
    displayed unless its :attr:`~music21.pitch.Accidental.displayStatus` is set to
    False. The octave of the note is only displayed if showOctave is set to True.

    >>> from music21.braille.basic import noteToBraille
    >>> C4 = note.Note('C4')
    >>> print(noteToBraille(C4))
    ⠐⠹
    >>> C4.quarterLength = 2.0
    >>> print(noteToBraille(C4))
    ⠐⠝
    >>> Ds4 = note.Note('D#4')
    >>> print(noteToBraille(Ds4))
    ⠩⠐⠱
    >>> print(noteToBraille(Ds4, showOctave=False))
    ⠩⠱
    >>> Ds4.pitch.accidental.displayStatus=False
    >>> print(noteToBraille(Ds4))
    ⠐⠱
    >>> A2 = note.Note('A2')
    >>> A2.quarterLength = 3.0
    >>> print(noteToBraille(A2))
    ⠘⠎⠄

    >>> B = note.Note('B4')
    >>> f = expressions.Fermata()
    >>> B.expressions.append(f)
    >>> print(noteToBraille(B))
    ⠐⠺⠣⠇
    >>> for x in B.editorial.brailleEnglish:
    ...     print(x)
    Octave 4 ⠐
    B quarter ⠺
    Note-fermata: Shape normal: ⠣⠇

    >>> f.shape = 'square'
    >>> print(noteToBraille(B))
    ⠐⠺⠰⠣⠇
    >>> for x in B.editorial.brailleEnglish:
    ...     print(x)
    Octave 4 ⠐
    B quarter ⠺
    Note-fermata: Shape square: ⠰⠣⠇

    Trills, turns, and mordents come before the note, even a turn that is printed after it:

    >>> trilledNote = note.Note('E5')
    >>> trilledNote.expressions.append(expressions.Trill())
    >>> print(noteToBraille(trilledNote))
    ⠖⠨⠫
    >>> trilledNote.editorial.brailleEnglish
    ['Trill ⠖', 'Octave 5 ⠨', 'E quarter ⠫']

    >>> turnAfterNote = note.Note('E5')
    >>> turnAfterNote.expressions.append(expressions.Turn(delay=0.5))
    >>> print(noteToBraille(turnAfterNote))
    ⠲⠨⠫
    >>> turnAfterNote.editorial.brailleEnglish
    ['Delayed turn ⠲', 'Octave 5 ⠨', 'E quarter ⠫']

    A standard mordent--which has a line through it and has the lower pitch as its
    ornament--is called a lower mordent:

    >>> mordentNote = note.Note('E5')
    >>> mordentNote.expressions.append(expressions.Mordent())
    >>> print(noteToBraille(mordentNote))
    ⠐⠖⠇⠨⠫
    >>> mordentNote.editorial.brailleEnglish
    ['Lower mordent ⠐⠖⠇', 'Octave 5 ⠨', 'E quarter ⠫']

    A grace note also has a sign before it: ⠢ if it is a standard, short grace note
    (with a slash), and ⠐⠢ if it is an appoggiatura or other grace without a slash.

    >>> graceNote = note.Note('D5', type='16th').getGrace()
    >>> print(noteToBraille(graceNote))
    ⠢⠨⠵
    >>> graceNote.editorial.brailleEnglish
    ['Short grace note ⠢', 'Octave 5 ⠨', 'D 16th ⠵']
    >>> graceNote.duration.slash = False
    >>> print(noteToBraille(graceNote))
    ⠐⠢⠨⠵
    >>> graceNote.editorial.brailleEnglish
    ['Unslashed grace note ⠐⠢', 'Octave 5 ⠨', 'D 16th ⠵']

    A 256th note looks like a 16th or a whole note, so it is preceded by ⠰⠣⠂, the
    extra-small note sign:

    >>> veryFast = note.Note('E5', type='256th')
    >>> print(noteToBraille(veryFast))
    ⠰⠣⠂⠨⠯
    >>> veryFast.editorial.brailleEnglish
    ['Value sign: 256th ⠰⠣⠂', 'Octave 5 ⠨', 'E 256th ⠯']

    If something printed with the note cannot be transcribed, the note is written after
    a music asterisk (⠜⠢⠔), and a warning goes to the console:

    >>> twentyCentsSharp = note.Note('F4')
    >>> twentyCentsSharp.pitch.microtone = 20
    >>> import contextlib  #_DOCS_HIDE
    >>> import io  #_DOCS_HIDE
    >>> with contextlib.redirect_stderr(io.StringIO()):  #_DOCS_HIDE
    ...     brailleNote = noteToBraille(twentyCentsSharp)  #_DOCS_HIDE
    >>> #_DOCS_SHOW brailleNote = noteToBraille(twentyCentsSharp)
    >>> print(brailleNote)
    ⠜⠢⠔⠐⠻
    >>> for x in twentyCentsSharp.editorial.brailleEnglish:
    ...     print(x)
    microtone (+20c): asterisk - needs transcriber note ⠜⠢⠔
    Octave 4 ⠐
    F quarter ⠻

    >>> C4 = note.Note('C4')
    >>> print(noteToBraille(C4))
    ⠐⠹
    >>> C4.duration.appendTuplet(duration.Tuplet(3, 2))  # triplet
    >>> print(noteToBraille(C4))
    ⠐⠹
    >>> C4.beamStart = True
    >>> print(noteToBraille(C4))
    ⠆⠐⠹
    >>> for x in C4.editorial.brailleEnglish:
    ...     print(x)
    Triplet ⠆
    Octave 4 ⠐
    C quarter ⠹

    >>> C4 = note.Note('C4')
    >>> C4.duration.appendTuplet(duration.Tuplet(7, 4))  # septuplet
    >>> C4.beamStart = True
    >>> print(noteToBraille(C4))
    ⠸⠶⠄⠐⠹
    >>> for x in C4.editorial.brailleEnglish:
    ...     print(x)
    Septuplet ⠸⠶⠄
    Octave 4 ⠐
    C quarter ⠹

    * Changed in v11: writes the signs for trills, turns, mordents, grace notes, 256ths,
      scoops, and falloffs.
    '''
    # Note: beamStatus is a helper that we hope to remove
    # when moving all the translation features to an object class.
    #
    # Currently, does not allow parallelization of parsing.
    music21Note.editorial.brailleEnglish = []
    missing = partsWithoutSigns(music21Note)
    if missing:
        showOctave = True  # required after an asterisk

    for keyword in TEMPORARY_ATTRIBUTES:
        try:
            beamStatus[keyword] = getattr(music21Note, keyword)
        except AttributeError:
            beamStatus[keyword] = False

    noteTrans: list[str] = []
    # opening double slur (before second note, after first note)
    # opening bracket slur
    # closing bracket slur (if also beginning of next long slur)
    # --------------------
    if beamStatus['beginLongBracketSlur']:
        noteTrans.append(symbols['opening_bracket_slur'])
        music21Note.editorial.brailleEnglish.append(
            f'Opening bracket slur {symbols["opening_bracket_slur"]}')
    elif beamStatus['beginLongDoubleSlur']:
        noteTrans.append(symbols['opening_double_slur'])
        music21Note.editorial.brailleEnglish.append(
            f'Opening double slur {symbols["opening_double_slur"]}')
    if beamStatus['endLongBracketSlur'] and beamStatus['beginLongBracketSlur']:
        noteTrans.append(symbols['closing_bracket_slur'])
        music21Note.editorial.brailleEnglish.append(
            f'Closing bracket slur {symbols["closing_bracket_slur"]}')

    # Tuplets
    # -------
    allTuplets = music21Note.duration.tuplets
    if allTuplets:
        if beamStatus['beamStart']:
            if allTuplets[0].fullName == 'Triplet' and allTuplets[0].tupletActualShow is not None:
                noteTrans.append(symbols['triplet'])  # dot 2-3
            else:
                if allTuplets[0].tupletActualShow is None:
                    noteTrans.append(symbols['transcriber-added_sign'])
                    music21Note.editorial.brailleEnglish.append(
                        f'transcriber-added {symbols["transcriber-added_sign"]}')
                tupletTrans = symbols['tuplet_prefix']  # dots 4,5,6
                tupletTrans += numberToBraille(allTuplets[0].numberNotesActual,
                                               withNumberSign=False,
                                               lower=True)
                tupletTrans += symbols['dot']
                noteTrans.append(tupletTrans)
            music21Note.editorial.brailleEnglish.append(
                f'{allTuplets[0].fullName} {noteTrans[-1]}'
            )
        elif beamStatus['beamContinue']:
            beamStatus['beamContinue'] = False

    # grace note
    # ----------
    isGrace = False
    if isinstance(music21Note.duration, duration.GraceDuration):
        isGrace = True
        graceSign = getattr(music21Note, 'graceSign',
                            'short' if music21Note.duration.slash else 'unslashed')
        if graceSign:
            brailleGrace = lookup.graceNotes[graceSign]
            noteTrans.append(brailleGrace)
            music21Note.editorial.brailleEnglish.append(
                f'{graceSign.replace("_", " ").capitalize()} grace note {brailleGrace}')

    handleValueSign(music21Note, noteTrans)

    # signs of expression or execution that precede a note
    # articulations and bowings
    # -------------
    for brailleArticulation in yieldBrailleArticulations(music21Note):
        noteTrans.append(brailleArticulation)

    for englishName, brailleSign in yieldOrnamentSigns(music21Note):
        noteTrans.append(brailleSign)
        music21Note.editorial.brailleEnglish.append(f'{englishName} {brailleSign}')

    # accidental
    # ----------
    handlePitchWithAccidental(
        music21Note.pitch,
        noteTrans,
        music21Note.editorial.brailleEnglish
    )

    # octave mark
    # -----------
    if showOctave:
        brailleOctave = pitchToOctave(music21Note.pitch)
        noteTrans.append(brailleOctave)
        music21Note.editorial.brailleEnglish.append(f'Octave {music21Note.octave} {brailleOctave}')

    # note name
    # ---------
    try:
        notesInStep = lookup.pitchNameToNotes[music21Note.pitch.step]
    except KeyError:  # pragma: no cover
        environRules.warn(
            f'Name {music21Note.pitch.step!r} of note {music21Note} '
            + 'cannot be transcribed to braille.')
        # drop the signs logged above: only the asterisk is brailled
        music21Note.editorial.brailleEnglish = [f'Name {music21Note.pitch.step}: {asteriskEnglish}']
        return musicAsterisk

    # note duration
    # -------------
    durationType = music21Note.duration.type
    if isGrace and durationType not in notesInStep:
        durationType = 'eighth'
    try:
        if beamStatus['beamContinue'] and not isGrace:
            nameWithDuration = notesInStep['eighth']
            music21Note.editorial.brailleEnglish.append(
                f'{music21Note.step} beam {nameWithDuration}')
        else:
            nameWithDuration = notesInStep[durationType]
            music21Note.editorial.brailleEnglish.append(
                f'{music21Note.step} {durationType} {nameWithDuration}'
            )
        noteTrans.append(nameWithDuration)
        for unused_counter_dot in range(music21Note.duration.dots):
            noteTrans.append(symbols['dot'])
            music21Note.editorial.brailleEnglish.append(f'Dot {symbols["dot"]}')
    except KeyError:  # pragma: no cover
        environRules.warn(
            f'Duration {music21Note.duration} of note {music21Note} '
            + 'cannot be transcribed to braille.')
        # drop the signs logged above: only the asterisk is brailled
        music21Note.editorial.brailleEnglish = [
            f'Duration {music21Note.duration}: {asteriskEnglish}']
        return musicAsterisk

    handleArticulations(music21Note, noteTrans, upperFirstInFingering)
    handleExpressions(music21Note, noteTrans)

    # single slur
    # closing double slur (after second to last note, before last note)
    # opening double slur
    # closing bracket slur (unless note also has beginning long slur)
    # ----------------------------------
    if beamStatus['shortSlur']:
        noteTrans.append(symbols['opening_single_slur'])
        music21Note.editorial.brailleEnglish.append(
            f'Opening single slur {symbols["opening_single_slur"]}')
    if not (beamStatus['endLongBracketSlur'] and beamStatus['beginLongBracketSlur']):
        if beamStatus['endLongDoubleSlur']:
            noteTrans.append(symbols['closing_double_slur'])
            music21Note.editorial.brailleEnglish.append(
                f'Closing bracket slur {symbols["closing_double_slur"]}')
        elif beamStatus['endLongBracketSlur']:
            noteTrans.append(symbols['closing_bracket_slur'])
            music21Note.editorial.brailleEnglish.append(
                f'Closing bracket slur {symbols["closing_bracket_slur"]}')

    # tie
    # ---
    if music21Note.tie is not None and music21Note.tie.type != 'stop':
        noteTrans.append(symbols['tie'])
        music21Note.editorial.brailleEnglish.append(f'Tie {symbols["tie"]}')

    brailleNote = ''.join(noteTrans)
    if missing:
        return addAsterisk(brailleNote, warnOfMissing(missing, music21Note),
                           music21Note.editorial.brailleEnglish)
    return brailleNote


def pitchPartsWithoutSigns(p: pitch.Pitch) -> list[str]:
    '''
    Returns a list of the parts of a pitch that music21 cannot write in braille.
    For most pitches the list is empty.

    An F-sharp can be written in braille, but not one that is 20 cents higher:

    >>> p = pitch.Pitch('F#4')
    >>> p.microtone = 20
    >>> braille.basic.pitchPartsWithoutSigns(p)
    ['microtone (+20c)']

    Quarter tones are fine, since braille has accidentals for them:

    >>> braille.basic.pitchPartsWithoutSigns(pitch.Pitch('F~4'))
    []
    '''
    parts = []
    if p.microtone.cents != 0:
        parts.append(f'microtone {p.microtone}')
    accidental = p.accidental
    if (accidental is not None
            and accidental.displayStatus is not False
            and accidental.name not in lookup.accidentals):
        parts.append(f'accidental {accidental.name}')
    return parts


def partsWithoutSigns(noteOrRest: note.Note|note.Rest) -> list[str]:
    '''
    Returns a list of everything about a note or rest that music21 cannot write in braille,
    such as microtones, tremolos, and unusual fermatas.  A transcriber will need to explain
    these to the reader.

    >>> n = note.Note('F4')
    >>> n.articulations.append(articulations.Doit())
    >>> n.expressions.append(expressions.Tremolo())
    >>> braille.basic.partsWithoutSigns(n)
    ['doit', 'tremolo']

    String numbers, harmonics, and other technical indications do not currently appear in the
    list, even though most of them are not written in braille either.

    AI-assisted (Claude).
    '''
    parts = []
    if isinstance(noteOrRest, note.Note):
        parts.extend(pitchPartsWithoutSigns(noteOrRest.pitch))
    for articulation in noteOrRest.articulations:
        if isinstance(articulation, articulations.TechnicalIndication):
            continue
        if (articulation.name not in lookup.beforeNoteExpr
                and articulation.name not in lookup.slidesBeforeNote
                and articulation.name not in lookup.slidesAfterNote):
            parts.append(articulation.name)
    for expr in noteOrRest.expressions:
        if ornamentName(expr) is not None:
            for accidentalOf, accidental in shownOrnamentAccidentals(expr).items():
                if accidental.name not in lookup.accidentals:
                    parts.append(
                        f'{accidentalOf.replace("_", " ")} accidental {accidental.name}')
        elif isinstance(expr, expressions.Ornament):
            parts.append(expr.name)
        elif (isinstance(expr, expressions.Fermata)
                and expr.shape not in lookup.fermatas['shape']):
            parts.append(f'fermata shape {expr.shape}')
    return parts


def warnOfMissing(missing: list[str], el: note.GeneralNote) -> str:
    '''
    Warns the user about the parts of a note, chord, or rest that are missing from its braille.
    Returns the same parts as a single string, separated by commas.
    '''
    names = ', '.join(missing)
    environRules.warn(f'{names} of {el} cannot be transcribed to braille.')
    return names


def handlePitchWithAccidental(music21Pitch, pitchTrans, brailleEnglish):
    acc = music21Pitch.accidental
    if (acc is not None
            and acc.displayStatus is not False
            and acc.name in lookup.accidentals):
        if acc.displayStyle == 'parentheses':
            ps = symbols['braille-music-parenthesis']
            pitchTrans.append(ps)
            brailleEnglish.append(f'Parenthesis {ps}')

        pitchTrans.append(lookup.accidentals[acc.name])
        brailleEnglish.append(f'Accidental {acc.name} {lookup.accidentals[acc.name]}')
        if acc.displayStyle == 'parentheses':
            ps = symbols['braille-music-parenthesis']
            pitchTrans.append(ps)
            brailleEnglish.append(f'Parenthesis {ps}')


def handleValueSign(noteOrRest: note.GeneralNote, noteTrans: list[str]):
    '''
    Adds a value sign for a note or rest, if it needs one.

    `noteTrans` is the list of braille signs written so far for this note or rest.  The value
    sign is added to the end of that list, and its meaning in English is added to the end of
    `.editorial.brailleEnglish`.  Both lists are changed in place, and nothing is returned.

    In braille, a whole note, a 16th, and a 256th all look the same.  Readers can usually tell
    which one is meant by counting beats.  Where they cannot, a value sign tells them
    whether larger or smaller notes come next.

    Set `.valueSign` on the note to 'larger' (eighth notes or longer), 'smaller' (16ths to
    128ths), or 'xsmall' (256ths).  Set it to an empty string for no sign.  If it is not set,
    only 256ths get a sign.

    >>> quarter = note.Note(type='quarter')
    >>> quarter.valueSign = 'larger'
    >>> quarter.editorial.brailleEnglish = []
    >>> noteTrans = []
    >>> braille.basic.handleValueSign(quarter, noteTrans)
    >>> noteTrans
    ['⠘⠣⠂']
    >>> quarter.editorial.brailleEnglish
    ['Value sign: eighth or longer ⠘⠣⠂']
    '''
    englishNames = {
        'larger': 'eighth or longer',
        'smaller': '16th to 128th',
        'xsmall': '256th',
    }
    is256th = noteOrRest.duration.type == '256th'
    valueSign = getattr(noteOrRest, 'valueSign', 'xsmall' if is256th else '')
    if valueSign:
        brailleSign = lookup.lengthPrefixes[valueSign]
        noteTrans.append(brailleSign)
        noteOrRest.editorial.brailleEnglish.append(
            f'Value sign: {englishNames[valueSign]} {brailleSign}')


def ornamentName(expr: expressions.Expression) -> str|None:
    '''
    Returns the braille name for a trill, turn, or mordent. Returns None for any other expression.
    The names are the keys of `braille.lookup.ornaments`.

    A standard mordent, with a line through it, is called a lower mordent in braille, and an
    inverted mordent is called an upper mordent:

    >>> braille.basic.ornamentName(expressions.Mordent())
    'lower_mordent'
    >>> braille.basic.ornamentName(expressions.InvertedMordent())
    'upper_mordent'

    A turn that is printed after its note (a "delayed turn") gets a different ornamentName
    than a normal turn (printed above or below a tone):

    >>> braille.basic.ornamentName(expressions.Turn())
    'turn'
    >>> braille.basic.ornamentName(expressions.Turn(delay=1.0))
    'delayed_turn'

    Whole-step and half-step trills are both simply called "trill":

    >>> braille.basic.ornamentName(expressions.WholeStepTrill())
    'trill'
    >>> braille.basic.ornamentName(expressions.HalfStepTrill())
    'trill'
    '''
    if isinstance(expr, expressions.Trill) and not isinstance(expr, expressions.Shake):
        return 'trill'
    if isinstance(expr, expressions.Turn):
        name = 'inverted_turn' if isinstance(expr, expressions.InvertedTurn) else 'turn'
        return f'delayed_{name}' if expr.isDelayed else name
    if isinstance(expr, expressions.InvertedMordent):
        return 'upper_mordent'
    if isinstance(expr, expressions.Mordent):
        return 'lower_mordent'
    return None


def shownOrnamentAccidentals(ornament: expressions.Expression) -> dict[str, pitch.Accidental]:
    '''
    Returns a dictionary of the accidentals printed with a trill, turn, or mordent.
    A turn can have two of them: one for its upper note and one for its lower note.

    >>> turn = expressions.Turn(upperAccidental=pitch.Accidental('flat'),
    ...                         lowerAccidental=pitch.Accidental('sharp'))
    >>> braille.basic.shownOrnamentAccidentals(turn)
    {'upper_turn': <music21.pitch.Accidental flat>,
     'lower_turn': <music21.pitch.Accidental sharp>}

    Hidden accidentals are left out:

    >>> turn.upperAccidental.displayStatus = False
    >>> braille.basic.shownOrnamentAccidentals(turn)
    {'lower_turn': <music21.pitch.Accidental sharp>}
    '''
    shown: dict[str, pitch.Accidental] = {}

    def addIfShown(name: str,
                   accidental: pitch.Accidental|None,
                   ornamentalPitch: pitch.Pitch|None):
        # without an accidental of its own, the ornament follows the key signature
        isImplied = accidental is None
        if ornamentalPitch is not None:
            accidental = ornamentalPitch.accidental
        if accidental is None or accidental.displayStatus is False:
            return
        if accidental.displayStatus is None and isImplied:
            return
        shown[name] = accidental

    if isinstance(ornament, expressions.Trill):
        addIfShown('trill', ornament.accidental, ornament.ornamentalPitch)
    elif isinstance(ornament, expressions.GeneralMordent):
        addIfShown('mordent', ornament.accidental, ornament.ornamentalPitch)
    elif isinstance(ornament, expressions.Turn):
        addIfShown('upper_turn', ornament.upperAccidental, ornament.upperOrnamentalPitch)
        addIfShown('lower_turn', ornament.lowerAccidental, ornament.lowerOrnamentalPitch)
    return shown


def yieldOrnamentSigns(music21Note: note.GeneralNote) -> Iterator[tuple[str, str]]:
    '''
    Yields the braille signs for the trills, turns, and mordents on a note.  Each sign comes
    as a pair: its meaning in English and then the braille.

    Accidentals come before their ornament.  If an accidental is for the lower note of
    a turn, it starts with dot 6 (⠠):

    >>> n = note.Note('A5')
    >>> n.expressions.append(expressions.Turn(lowerAccidental=pitch.Accidental('sharp')))
    >>> for englishName, brailleSign in braille.basic.yieldOrnamentSigns(n):
    ...     print(englishName, brailleSign)
    Lower turn accidental sharp ⠠⠩
    Turn ⠠⠲

    AI-assisted (Claude).
    '''
    for expr in music21Note.expressions:
        name = ornamentName(expr)
        if name is None:
            continue
        for accidentalOf, accidental in shownOrnamentAccidentals(expr).items():
            if accidental.name not in lookup.accidentals:
                continue
            brailleAccidental = lookup.accidentals[accidental.name]
            if accidentalOf == 'lower_turn':
                brailleAccidental = lookup.lowerTurnAccidentalPrefix + brailleAccidental
            accidentalOf = accidentalOf.replace('_', ' ').capitalize()
            yield f'{accidentalOf} accidental {accidental.name}', brailleAccidental
        yield name.replace('_', ' ').capitalize(), lookup.ornaments[name]


def handleArticulations(music21Note, noteTrans: list[str], upperFirstInFingering=True):
    # finger mark
    # -----------
    try:
        for art in music21Note.articulations:
            if 'Fingering' in art.classes:
                transcribedFingering = transcribeNoteFingering(
                    art.fingerNumber,
                    upperFirstInFingering=upperFirstInFingering)
                noteTrans.append(transcribedFingering)
    except BrailleBasicException:  # pragma: no cover
        environRules.warn(
            f'Fingering {music21Note.editorial.fingering} of note {music21Note} '
            + 'cannot be transcribed to braille.')

    for art in music21Note.articulations:
        if art.name in lookup.slidesAfterNote:
            brailleSlide = lookup.slidesAfterNote[art.name]
            noteTrans.append(brailleSlide)
            music21Note.editorial.brailleEnglish.append(f'Articulation {art.name} {brailleSlide}')


def handleExpressions(music21Note: note.GeneralNote, noteTrans: list[str]):
    '''
    Transcribe the expressions for a note.GeneralNote.
    '''
    # expressions (so far, just fermata)
    # ----------------------------------
    for expr in music21Note.expressions:
        if (isinstance(expr, expressions.Fermata)
                and expr.shape in lookup.fermatas['shape']):
            fermataBraille = lookup.fermatas['shape'][expr.shape]
            noteTrans.append(fermataBraille)
            music21Note.editorial.brailleEnglish.append(
                f'Note-fermata: Shape {expr.shape}: {fermataBraille}')


def restToBraille(music21Rest):
    '''
    Given a :class:`~music21.note.Rest`, returns the appropriate braille
    characters as a string in UTF-8 unicode.

    Currently, only supports single rests with or without dots.
    Complex rests are not supported.

    >>> from music21.braille.basic import restToBraille
    >>> dottedQuarter = note.Rest(quarterLength=1.5)
    >>> print(restToBraille(dottedQuarter))
    ⠧⠄
    >>> dottedQuarter.editorial.brailleEnglish
    ['Rest quarter ⠧', 'Dot ⠄']
    >>> whole = note.Rest(quarterLength=4.0)
    >>> print(restToBraille(whole))
    ⠍

    A rest that needs more than one sign gives a warning and a music asterisk:

    >>> quarterPlusSixteenth = note.Rest(quarterLength=1.25)
    >>> import contextlib  #_DOCS_HIDE
    >>> import io  #_DOCS_HIDE
    >>> with contextlib.redirect_stderr(io.StringIO()):  #_DOCS_HIDE
    ...     brailleRest = restToBraille(quarterPlusSixteenth)  #_DOCS_HIDE
    >>> #_DOCS_SHOW brailleRest = restToBraille(quarterPlusSixteenth)
    >>> print(brailleRest)
    ⠜⠢⠔
    >>> quarterPlusSixteenth.editorial.brailleEnglish
    ['Rest complex: asterisk - needs transcriber note ⠜⠢⠔']
    '''
    music21Rest.editorial.brailleEnglish = []
    restTrans = []
    restType = music21Rest.duration.type
    restDots = music21Rest.duration.dots
    if music21Rest.fullMeasure is True:
        restType = 'whole'
        restDots = 0
    try:
        simpleRest = lookup.rests[restType]
    except KeyError:  # pragma: no cover
        environRules.warn(
            f'Rest of duration {music21Rest.duration} cannot be transcribed to braille.')
        music21Rest.editorial.brailleEnglish.append(
            f'Rest {music21Rest.duration.type}: {asteriskEnglish}')
        return musicAsterisk

    handleValueSign(music21Rest, restTrans)
    restTrans.append(simpleRest)
    music21Rest.editorial.brailleEnglish.append(f'Rest {restType} {simpleRest}')
    for unused_counter_dot in range(restDots):
        restTrans.append(symbols['dot'])
        music21Rest.editorial.brailleEnglish.append(f'Dot {symbols["dot"]}')

    handleExpressions(music21Rest, restTrans)

    brailleRest = ''.join(restTrans)
    missing = partsWithoutSigns(music21Rest)
    if missing:
        return addAsterisk(brailleRest, warnOfMissing(missing, music21Rest),
                           music21Rest.editorial.brailleEnglish)
    return brailleRest


def tempoTextToBraille(
    music21TempoText: tempo.TempoText,
    *,
    maxLineLength=40
) -> str:
    # noinspection SpellCheckingInspection
    '''
    Takes in a :class:`~music21.tempo.TempoText` and returns its representation in braille
    as a string in UTF-8 unicode. The tempo text is returned uncentered, and is split around
    the comma, each split returned on a separate line. If the text does not end in punctuation,
    a literary period is added at the end of the tempo text expression (required by
    Braille Music).

    >>> from music21.braille.basic import tempoTextToBraille
    >>> print(tempoTextToBraille(tempo.TempoText('Lento assai, cantante e tranquillo')))
    ⠠⠇⠑⠝⠞⠕⠀⠁⠎⠎⠁⠊⠂
    ⠉⠁⠝⠞⠁⠝⠞⠑⠀⠑⠀⠞⠗⠁⠝⠟⠥⠊⠇⠇⠕⠲
    >>> andante = tempo.TempoText('Andante molto grazioso')
    >>> print(tempoTextToBraille(andante))
    ⠠⠁⠝⠙⠁⠝⠞⠑⠀⠍⠕⠇⠞⠕⠀⠛⠗⠁⠵⠊⠕⠎⠕⠲
    >>> andante.editorial.brailleEnglish
    ['Tempo Text Andante molto grazioso ⠠⠁⠝⠙⠁⠝⠞⠑⠀⠍⠕⠇⠞⠕⠀⠛⠗⠁⠵⠊⠕⠎⠕⠲']

    >>> print(tempoTextToBraille(tempo.TempoText('Andante molto grazioso ma cantabile')))
    ⠠⠁⠝⠙⠁⠝⠞⠑⠀⠍⠕⠇⠞⠕⠀⠛⠗⠁⠵⠊⠕⠎⠕⠀⠍⠁⠀
    ⠉⠁⠝⠞⠁⠃⠊⠇⠑⠲

    >>> print(tempoTextToBraille(tempo.TempoText('Andante molto grazioso ma cantabile'),
    ...                          maxLineLength=20))
    ⠠⠁⠝⠙⠁⠝⠞⠑⠀
    ⠍⠕⠇⠞⠕⠀
    ⠛⠗⠁⠵⠊⠕⠎⠕⠀⠍⠁⠀
    ⠉⠁⠝⠞⠁⠃⠊⠇⠑⠲
    '''
    newBrailleEnglish: list[str] = []
    music21TempoText.editorial.brailleEnglish = newBrailleEnglish
    text, unknown = splitUnknownCharacters(music21TempoText.text)
    if unknown:
        environRules.warn(
            f"Tempo Text {music21TempoText}: '{unknown}' cannot be transcribed to braille.")
        if not text:
            return addAsterisk('', unknown, newBrailleEnglish)

    allPhrases = text.split(',')
    braillePhrases = []
    for samplePhrase in allPhrases:
        allWords = samplePhrase.split()
        phraseTrans: list[str] = []
        for sampleWord in allWords:
            brailleWord = wordToBraille(sampleWord)

            total_width = 0
            for phrase in phraseTrans:
                if phrase == '\n':
                    total_width = 0
                else:
                    total_width += len(phrase)

            if total_width + len(brailleWord) + 1 > (maxLineLength - 6):
                phraseTrans.append('\n')

            phraseTrans.append(brailleWord)
            phraseTrans.append(symbols['space'])
        braillePhrases.append(''.join(phraseTrans[0:-1]))

    joiner = alphabet[','] + '\n'
    brailleUnicodeText = joiner.join(braillePhrases)
    if not text.rstrip('"”\'’').endswith(('.', '!', '?')):
        brailleUnicodeText += alphabet['.']

    newBrailleEnglish.append(f'Tempo Text {text} {brailleUnicodeText}')
    if unknown:
        return addAsterisk(brailleUnicodeText, unknown, newBrailleEnglish)
    return brailleUnicodeText


def textExpressionToBraille(music21TextExpression, precedeByWordSign=True):
    '''
    Takes in a :class:`~music21.expressions.TextExpression` and returns its
    representation in UTF-8 unicode.

    From the lookup table:

    >>> from music21.braille.basic import textExpressionToBraille
    >>> print(textExpressionToBraille(expressions.TextExpression('cresc.')))
    ⠜⠉⠗⠄

    Single word expression has word symbol (⠜) only at beginning:

    >>> print(textExpressionToBraille(expressions.TextExpression('dolce')))
    ⠜⠙⠕⠇⠉⠑

    Multiple word expression has word symbol at beginning and end.

    >>> dimERall = expressions.TextExpression('dim. e rall.')
    >>> print(textExpressionToBraille(dimERall))
    ⠜⠙⠊⠍⠄⠀⠑⠀⠗⠁⠇⠇⠄⠜
    >>> dimERall.editorial.brailleEnglish
    ['Word ⠜', 'Text Expression dim. e rall. ⠙⠊⠍⠄⠀⠑⠀⠗⠁⠇⠇⠄', 'Word ⠜']
    '''
    music21TextExpression.editorial.brailleEnglish = []
    teWords = music21TextExpression.content
    if teWords in lookup.textExpressions:
        simpleReturn = lookup.textExpressions[teWords]
        music21TextExpression.editorial.brailleEnglish.append(
            f'Text Expression {teWords} {simpleReturn}')
        return simpleReturn

    # not in this basic list

    text, unknown = splitUnknownCharacters(teWords, isTextExpression=True)
    if unknown:
        environRules.warn(f"Text Expression {music21TextExpression}: "
                          f"'{unknown}' cannot be transcribed to braille.")
        if not text:
            return addAsterisk('', unknown, music21TextExpression.editorial.brailleEnglish)

    allExpr = text.split()
    textExpressionTrans = [wordToBraille(expr, isTextExpression=True) for expr in allExpr]

    brailleTextExpr = symbols['space'].join(textExpressionTrans)
    music21TextExpression.editorial.brailleEnglish.append(
        f'Text Expression {text} {brailleTextExpr}')

    if precedeByWordSign:
        brailleTextExpr = symbols['word'] + brailleTextExpr
        music21TextExpression.editorial.brailleEnglish.insert(0, f'Word {symbols["word"]}')

    if len(allExpr) > 1:  # put a word symbol at the end if there is more than one word:
        brailleTextExpr = brailleTextExpr + symbols['word']
        music21TextExpression.editorial.brailleEnglish.append(f'Word {symbols["word"]}')

    if unknown:
        return addAsterisk(brailleTextExpr, unknown,
                           music21TextExpression.editorial.brailleEnglish)
    return brailleTextExpr


def timeSigToBraille(m21TimeSignature):
    '''
    Takes in a :class:`~music21.meter.TimeSignature` and returns its
    representation in braille as a string in UTF-8 unicode.

    >>> from music21.braille.basic import timeSigToBraille
    >>> print(timeSigToBraille(meter.TimeSignature('4/4')))
    ⠼⠙⠲
    >>> print(timeSigToBraille(meter.TimeSignature('3/4')))
    ⠼⠉⠲
    >>> twelveEight = meter.TimeSignature('12/8')
    >>> print(timeSigToBraille(twelveEight))
    ⠼⠁⠃⠦
    >>> twelveEight.editorial.brailleEnglish
    ['Time Signature 12/8 ⠼⠁⠃⠦']
    >>> print(timeSigToBraille(meter.TimeSignature('c')))
    ⠨⠉
    '''
    m21TimeSignature.editorial.brailleEnglish = []

    if m21TimeSignature.symbol in ('common', 'cut'):
        brailleSig = symbols[m21TimeSignature.symbol]
        m21TimeSignature.editorial.brailleEnglish.append(
            f'Time Signature {m21TimeSignature.symbol} {brailleSig}')
        return brailleSig

    try:
        timeSigTrans = [numberToBraille(m21TimeSignature.numerator),
                        numberToBraille(m21TimeSignature.denominator,
                                        withNumberSign=False,
                                        lower=True)]
        brailleSig = ''.join(timeSigTrans)
        m21TimeSignature.editorial.brailleEnglish.append(
            f'Time Signature {m21TimeSignature.numerator}/{m21TimeSignature.denominator} '
            f'{brailleSig}'
        )
        return brailleSig
    except (BrailleBasicException, KeyError) as unused_error:  # pragma: no cover
        environRules.warn(
            f'Time Signature {m21TimeSignature} cannot be transcribed to braille.')
        m21TimeSignature.editorial.brailleEnglish.append(f'{m21TimeSignature}: {asteriskEnglish}')
        return musicAsterisk

# ------------------------------------------------------------------------------
# Helper methods


def showOctaveWithNote(previousNote, currentNote):
    '''
    Determines whether a currentNote carries an octave designation
    in relation to a previous Note.

    Rules:

    * If currentNote is found within a second or third
      of previousNote, currentNote does not
      carry an octave designation.

    * If currentNote is found a sixth or
      more away from previousNote, currentNote does carry
      an octave designation.

    * If currentNote is found within a fourth or fifth
      of previousNote, currentNote carries
      an octave designation if and only if currentNote and
      previousNote are not found in the
      same octave.

    Of course, these rules cease to apply in quite a few cases,
    which are not directly reflected
    in the results of this function:

    1) If a braille measure goes to a new line, the first note in the measure carries an
       octave designation regardless of what the previous note was.

    2) If a braille measure contains a new key or time signature, the first note carries
       an octave designation regardless of what the previous note was.

    3) If a new key or time signature occurs in the middle of a measure, or if a double bar
       line is encountered, both of which would necessitate a music hyphen, the next note after
       those cases needs an octave marking.

    If any special case happens, previousNote can be set to None and the function will return
    True.

    >>> from music21.braille.basic import showOctaveWithNote
    >>> showOctaveWithNote(note.Note('C4'), note.Note('E4'))
    False
    >>> showOctaveWithNote(note.Note('C4'), note.Note('F4'))
    False
    >>> showOctaveWithNote(note.Note('C4'), note.Note('F3'))
    True
    >>> showOctaveWithNote(note.Note('C4'), note.Note('A4'))
    True

    If previousNote is None, it is always True

    >>> showOctaveWithNote(None, note.Note('A4'))
    True
    '''
    if previousNote is None:
        return True
    i = interval.Interval(previousNote, currentNote)
    isSixthOrGreater = i.generic.undirected >= 6
    isFourthOrFifth = i.generic.undirected in (4, 5)
    sameOctaveAsPrevious = previousNote.octave == currentNote.octave
    doShowOctave = False
    if isSixthOrGreater or (isFourthOrFifth and not sameOctaveAsPrevious):
        doShowOctave = True

    return doShowOctave


def transcribeHeading(
    music21KeySignature=None,
    music21TimeSignature=None,
    music21TempoText=None,
    music21MetronomeMark=None,
    maxLineLength=40
):
    # noinspection SpellCheckingInspection
    '''
    Takes in a :class:`~music21.key.KeySignature`, :class:`~music21.meter.TimeSignature`,
    :class:`~music21.tempo.TempoText`, and
    :class:`~music21.tempo.MetronomeMark` and returns its representation in braille as a
    string in UTF-8 unicode. The contents
    are always centered on a line, whose width is 40 by default.

    In most cases, the format is (tempo text)(space)(metronome mark)(space)(key/time signature),
    centered, although all of
    these need not be included. If all the contents do not fit on one line with at
    least 3 blank characters on each side, then
    the tempo text goes on the first line (and additional lines if necessary),
    and the metronome mark + key and time signature
    goes on the last line.

    If the resulting heading is of length zero, a BrailleBasicException is raised.

    >>> from music21.braille.basic import transcribeHeading
    >>> print(transcribeHeading(
    ...         key.KeySignature(5),
    ...         meter.TimeSignature('3/8'),
    ...         tempo.TempoText('Allegretto'),
    ...         tempo.MetronomeMark(number=135, referent=note.Note(type='eighth'))))
    ⠀⠀⠀⠀⠀⠀⠀⠠⠁⠇⠇⠑⠛⠗⠑⠞⠞⠕⠲⠀⠙⠶⠼⠁⠉⠑⠀⠼⠑⠩⠼⠉⠦⠀⠀⠀⠀⠀⠀⠀
    >>> print(transcribeHeading(
    ...          key.KeySignature(-2),
    ...          meter.TimeSignature('common'),
    ...          tempo.TempoText('Lento assai, cantante e tranquillo'),
    ...          None))
    ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠠⠇⠑⠝⠞⠕⠀⠁⠎⠎⠁⠊⠂⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
    ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⠁⠝⠞⠁⠝⠞⠑⠀⠑⠀⠞⠗⠁⠝⠟⠥⠊⠇⠇⠕⠲⠀⠀⠀⠀⠀⠀⠀⠀⠀
    ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠣⠣⠨⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
    >>> print(transcribeHeading(
    ...          key.KeySignature(-2),
    ...          meter.TimeSignature('common'),
    ...          tempo.TempoText('Lento assai, cantante e tranquillo'),
    ...          None,
    ...          maxLineLength=10))
    ⠀⠠⠇⠑⠝⠞⠕⠀⠀⠀
    ⠀⠀⠁⠎⠎⠁⠊⠂⠀⠀
    ⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
    ⠉⠁⠝⠞⠁⠝⠞⠑⠀⠀
    ⠀⠀⠀⠀⠑⠀⠀⠀⠀⠀
    ⠞⠗⠁⠝⠟⠥⠊⠇⠇⠕⠲
    ⠀⠀⠀⠣⠣⠨⠉⠀⠀⠀
    '''
    if (music21KeySignature is None
            and music21TimeSignature is None
            and music21TempoText is None
            and music21MetronomeMark is None):
        raise BrailleBasicException('No heading can be made.')
    # Tempo Text
    tempoTextTrans = None
    if music21TempoText is not None:
        tempoTextTrans = tempoTextToBraille(music21TempoText, maxLineLength=maxLineLength)

    if (music21KeySignature is None
            and music21TimeSignature is None
            and music21MetronomeMark is None):
        tempoTextLines = tempoTextTrans.splitlines()
        headingTrans = []
        for tempoText_line in tempoTextLines:
            headingTrans.append(tempoText_line)
        if len(tempoTextTrans) <= (maxLineLength - 6):
            headingTrans = ''.join(headingTrans)
            return headingTrans.center(maxLineLength, symbols['space'])
        else:
            for heading_line_index in range(len(headingTrans)):
                headingTrans[heading_line_index] = headingTrans[heading_line_index].center(
                    maxLineLength,
                    symbols['space']
                )
            return '\n'.join(headingTrans)

    otherTrans = []
    # Metronome Mark
    if music21MetronomeMark is not None:
        metronomeMarkTrans = metronomeMarkToBraille(music21MetronomeMark)
        otherTrans.append(metronomeMarkTrans)
    # Key Signature and Time Signature
    try:
        keyAndTimeSig = transcribeSignatures(music21KeySignature, music21TimeSignature)
        if music21MetronomeMark is not None:
            otherTrans.append(symbols['space'])
        otherTrans.append(keyAndTimeSig)
    except BrailleBasicException:
        if music21MetronomeMark is None and music21TempoText is None:
            raise BrailleBasicException('No heading can be made.')

    otherTransStr = ''.join(otherTrans)

    if tempoTextTrans is None:
        return otherTransStr.center(maxLineLength, symbols['space'])
    else:
        tempoTextLines = tempoTextTrans.splitlines()
        headingTrans = []
        for tempo_text_line in tempoTextLines:
            headingTrans.append(tempo_text_line)
        headingTrans.append(otherTransStr)
        while len(headingTrans) > 1 and not headingTrans[0]:
            # remove leading blank lines
            headingTrans = headingTrans[1:]
        while len(headingTrans) > 1 and not headingTrans[-1]:
            # remove trailing blank lines
            headingTrans = headingTrans[:-1]

        if len(tempoTextTrans) + len(otherTransStr) + 1 <= (maxLineLength - 6):
            headingTrans_str = symbols['space'].join(headingTrans)
            return headingTrans_str.center(maxLineLength, symbols['space'])
        else:
            for heading_line_index in range(len(headingTrans)):
                headingTrans[heading_line_index] = headingTrans[heading_line_index].center(
                    maxLineLength,
                    symbols['space']
                )
            return '\n'.join(headingTrans)


def transcribeNoteFingering(sampleNoteFingering='1', upperFirstInFingering=True):
    '''
    Takes in a note fingering and returns its correct transcription to braille.

    >>> from music21.braille.basic import transcribeNoteFingering
    >>> print(transcribeNoteFingering('4'))
    ⠂

    A change of fingering:

    >>> print(transcribeNoteFingering('2-1'))
    ⠃⠉⠁

    A choice of fingering, both on either the top or bottom of the staff:

    >>> print(transcribeNoteFingering('5|4', upperFirstInFingering=True))
    ⠅⠂
    >>> print(transcribeNoteFingering('5|4', upperFirstInFingering=False))
    ⠂⠅

    A choice of fingering, one on top and one below the staff:

    >>> print(transcribeNoteFingering('2,1', upperFirstInFingering=True))
    ⠃⠁
    >>> print(transcribeNoteFingering('2,1', upperFirstInFingering=False))
    ⠁⠃

    A choice of fingering, first set missing fingermark:

    >>> print(transcribeNoteFingering('2,x'))
    ⠃⠄

    A choice of fingering, second set missing fingermark:

    >>> print(transcribeNoteFingering('x,2'))
    ⠠⠃

    Missing fingermarks change with upperFirstInFingering

    >>> print(transcribeNoteFingering('x,4', upperFirstInFingering=True))
    ⠠⠂
    >>> print(transcribeNoteFingering('x,4', upperFirstInFingering=False))
    ⠂⠄
    >>> print(transcribeNoteFingering('4,x', upperFirstInFingering=True))
    ⠂⠄
    >>> print(transcribeNoteFingering('4,x', upperFirstInFingering=False))
    ⠠⠂

    A change of fingering and a choice of fingering combined (thanks to Bo-cheng Jhan
    for the patch):

    >>> print(transcribeNoteFingering('1-2|3-4'))
    ⠁⠉⠃⠇⠉⠂

    Incorrect fingerings raise a BrailleBasicException:

    >>> transcribeNoteFingering('6')
    Traceback (most recent call last):
    music21.braille.basic.BrailleBasicException: Cannot translate note fingering: 6
    '''
    fingerMarks = lookup.fingerMarks
    if isinstance(sampleNoteFingering, int):
        sampleNoteFingering = str(sampleNoteFingering)

    if len(sampleNoteFingering) == 1:
        try:
            return fingerMarks[sampleNoteFingering]
        except KeyError:  # pragma: no cover
            raise BrailleBasicException(f'Cannot translate note fingering: {sampleNoteFingering}')

    trans = []
    choice = sampleNoteFingering.split(',')
    if len(choice) == 2:
        allowAbsence = True
    elif len(choice) == 1:
        choice = sampleNoteFingering.split('|')
        allowAbsence = False
    else:
        raise KeyError
    if not upperFirstInFingering:
        choice.reverse()

    for i in range(len(choice)):
        change = choice[i].split('-')
        try:
            if len(change) == 2:
                trans.append(fingerMarks[change[0]])
                trans.append(symbols['finger_change'])
                trans.append(fingerMarks[change[1]])
            elif len(change) == 1:
                changeMark = change[0]
                fingerMarkToAppend = ''
                try:
                    fingerMarkToAppend = fingerMarks[changeMark]
                except KeyError as e:
                    if not allowAbsence:
                        raise e
                    # a missing symbol, such as "x" was used.  Get the appropriate
                    # missing fingermark symbol.
                    if i == 0:
                        fingerMarkToAppend = symbols['first_set_missing_fingermark']
                    else:
                        fingerMarkToAppend = symbols['second_set_missing_fingermark']
                trans.append(fingerMarkToAppend)
        except KeyError:  # pragma: no cover
            raise BrailleBasicException(f'Cannot translate note fingering: {sampleNoteFingering}')

    return ''.join(trans)


def transcribeSignatures(music21KeySignature, music21TimeSignature, outgoingKeySig=None):
    '''
    Takes in a :class:`~music21.key.KeySignature` and
    :class:`~music21.meter.TimeSignature` and returns its representation
    in braille as a string in UTF-8 unicode. If given an old key signature,
    then its cancellation will be applied before
    and in relation to the new key signature.

    Raises a BrailleBasicException if the resulting key and time signature is
    empty, which happens if the time signature
    is None and (a) the key signature is None or (b) the key signature has
    zero sharps and there is no previous key signature.

    >>> from music21.braille.basic import transcribeSignatures
    >>> print(transcribeSignatures(key.KeySignature(5), meter.TimeSignature('3/8'), None))
    ⠼⠑⠩⠼⠉⠦
    >>> print(transcribeSignatures(key.KeySignature(0), None, key.KeySignature(-3)))
    ⠡⠡⠡
    '''
    if (music21TimeSignature is None
            and (music21KeySignature is None
                 or (music21KeySignature.sharps == 0 and outgoingKeySig is None))):
        return ''

    trans = []
    if music21KeySignature is not None:
        trans.append(keySigToBraille(music21KeySignature, outgoingKeySig=outgoingKeySig))
    if music21TimeSignature is not None:
        trans.append(timeSigToBraille(music21TimeSignature))

    return ''.join(trans)

# ------------------------------------------------------------------------------
# Translation between braille unicode and ASCII/other symbols.


def brailleUnicodeToBrailleAscii(brailleUnicode):
    r'''
    translates a braille UTF-8 unicode string into braille ASCII,
    which is the format compatible with most braille embossers.

    .. note:: The function works by corresponding braille symbols to ASCII symbols.
        The table which corresponds to said values can be found
        `here <https://en.wikipedia.org/wiki/Braille_ASCII#Braille_ASCII_values>`_.
        Because of the way in which the braille symbols translate, the resulting
        ASCII string will look to a non-reader as gibberish. Also, the eighth-note notes
        in braille music are one-off their corresponding letters
        in both ASCII and written braille.
        The written D is really a C eighth-note, the written E is really a
        D eighth note, etc.

    >>> from music21.braille.basic import brailleUnicodeToBrailleAscii, noteToBraille
    >>> brailleUnicodeToBrailleAscii('\u2800')
    ' '
    >>> Cs8 = note.Note('C#4', quarterLength=0.5)
    >>> Cs8_braille = noteToBraille(Cs8)
    >>> brailleUnicodeToBrailleAscii(Cs8_braille)
    '%"D'
    >>> Eb8 = note.Note('E-4', quarterLength=0.5)
    >>> Eb8_braille = noteToBraille(Eb8)
    >>> brailleUnicodeToBrailleAscii(Eb8_braille)
    '<"F'
    '''
    brailleLines = brailleUnicode.splitlines()
    asciiLines = []

    for sampleLine in brailleLines:
        allChars = []
        for char in sampleLine:
            allChars.append(ascii_chars[char])
        asciiLines.append(''.join(allChars))

    return '\n'.join(asciiLines)


def brailleAsciiToBrailleUnicode(brailleAscii: str) -> str:
    '''
    translates a braille ASCII string to braille UTF-8 unicode, which
    can then be displayed on-screen in braille on compatible systems.

    .. note:: The function works by corresponding ASCII symbols to braille
        symbols in a very direct fashion. It is not a translator from plain
        text to braille, because ASCII symbols may not correspond to their
        equivalents in braille. For example, a literal period is a 4 in
        braille ASCII. Also, all letters are translated into their lowercase
        equivalents, and any capital letters are indicated by preceding them
        with a comma.

    >>> t1 = braille.basic.brailleAsciiToBrailleUnicode(',ANDANTE ,MAESTOSO4')
    >>> t1
    '⠠⠁⠝⠙⠁⠝⠞⠑⠀⠠⠍⠁⠑⠎⠞⠕⠎⠕⠲'
    >>> t2 = braille.basic.tempoTextToBraille(tempo.TempoText('Andante Maestoso'))
    >>> t1 == t2
    True
    '''
    braille_chars = {}
    for key in ascii_chars:
        braille_chars[ascii_chars[key]] = key

    asciiLines = brailleAscii.splitlines()
    brailleLines = []

    for sampleLine in asciiLines:
        allChars = []
        for char in sampleLine:
            allChars.append(braille_chars[char.upper()])
        brailleLines.append(''.join(allChars))

    return '\n'.join(brailleLines)


def brailleUnicodeToSymbols(brailleUnicode, filledSymbol='o', emptySymbol='\u00B7'):
    '''
    translates a braille unicode string into symbols (unicode) -- for debugging.

    >>> print(braille.basic.brailleUnicodeToSymbols('⠜'))
    ·o
    ·o
    o·
    '''
    symbolTrans = {'00': f'{emptySymbol}{emptySymbol}',
                   '01': f'{emptySymbol}{filledSymbol}',
                   '10': f'{filledSymbol}{emptySymbol}',
                   '11': f'{filledSymbol}{filledSymbol}'}

    brailleLines = brailleUnicode.splitlines()
    binaryLines = []

    for sampleLine in brailleLines:
        binaryLine1 = []
        binaryLine2 = []
        binaryLine3 = []
        for char in sampleLine:
            (dots14, dots25, dots36) = lookup.binary_dots[char]
            binaryLine1.append(symbolTrans[dots14])
            binaryLine2.append(symbolTrans[dots25])
            binaryLine3.append(symbolTrans[dots36])
        binaryLines.append('  '.join(binaryLine1))
        binaryLines.append('  '.join(binaryLine2))
        binaryLines.append('  '.join(binaryLine3))
        binaryLines.append('')

    return '\n'.join(binaryLines[0:-1])


def yieldDots(brailleCharacter):
    '''
    Generator that yields symbol['dot'] characters for each row of a
    braille character that where the left dot is filled.  These
    are used in many places in Braille Music Code.

    >>> B = braille.lookup.brailleDotDict
    >>> gen = braille.basic.yieldDots(B[1])
    >>> gen
    <generator object yieldDots at 0x10aee5f68>
    >>> for dot in gen:
    ...     print(dot)
    ⠄
    >>> gen = braille.basic.yieldDots(B[1235])
    >>> for dot in gen:
    ...     print(dot)
    ⠄
    ⠄
    ⠄
    '''
    for dots in lookup.binary_dots[brailleCharacter]:
        if dots in ('10', '11'):
            yield symbols['dot']

# ------------------------------------------------------------------------------
# Transcription of words and numbers.


def wordToBraille(sampleWord: str, isTextExpression=False) -> str:
    # noinspection SpellCheckingInspection
    '''
    Transcribes a word to UTF-8 braille.

    >>> from music21.braille.basic import wordToBraille
    >>> print(wordToBraille('Andante'))
    ⠠⠁⠝⠙⠁⠝⠞⠑

    Try the German for violin.

    >>> print(wordToBraille('Geige'))
    ⠠⠛⠑⠊⠛⠑

    Tests number symbol at beginning, punctuation in number
    and switch back to letters.

    >>> print(wordToBraille('25.4cm'))
    ⠼⠃⠑⠲⠙⠰⠉⠍

    Accents come before their letters.  A grave accent is ⠘⠡:

    >>> print(wordToBraille('piu'))
    ⠏⠊⠥
    >>> print(wordToBraille('più'))
    ⠏⠊⠘⠡⠥

    * Changed in v11: accented letters follow Unified English Braille.
    '''
    sampleWord = unicodedata.normalize('NFC', sampleWord)
    # " is an opening quotation mark at the start of a word, and a closing one
    # anywhere else.  [UEB 7.6]
    sampleWord = re.sub(r'(^|[-–—(\[])"(?=.)', r'\1“', sampleWord)
    wordTrans = []

    def add_letter(inner_letter: str):
        if inner_letter in alphabet:
            wordTrans.append(alphabet[inner_letter])
        else:
            letterThenAccents = unicodedata.normalize('NFD', inner_letter)
            for accent in letterThenAccents[1:]:
                wordTrans.append(lookup.accents[accent])
            wordTrans.append(alphabet[letterThenAccents[0]])

    if isTextExpression:
        for letter in sampleWord:
            try:
                if letter.isupper():
                    add_letter(letter.lower())
                elif letter == '.':
                    wordTrans.append(symbols['dot'])
                elif letter == 'ß':
                    add_letter('s')
                    add_letter('s')
                else:
                    add_letter(letter)
            except KeyError:
                raise BrailleBasicException(
                    f"Character '{letter}' in Text Expression '{sampleWord}' "
                    + 'cannot be transcribed to braille.')
        return ''.join(wordTrans)

    lastCharWasNumber = False

    for letter in sampleWord:
        try:
            if letter.isdigit() and not lastCharWasNumber:
                wordTrans.append(symbols['number'])
                lastCharWasNumber = True
            elif letter.isalpha() and lastCharWasNumber:
                wordTrans.append(symbols['letter_sign'])
                lastCharWasNumber = False
            elif not letter.isdigit() and letter not in '.,':
                # any later digits need another number sign.  [UEB 6.3]
                lastCharWasNumber = False

            if letter.isupper():
                wordTrans.append(symbols['uppercase'])
                add_letter(letter.lower())
            elif letter.isdigit():
                wordTrans.append(lookup.numbersUpper[int(letter)])
            elif letter == 'ß':
                add_letter('s')
                add_letter('s')
            else:
                add_letter(letter)

        except (KeyError, ValueError):  # int('²') is a ValueError
            raise BrailleBasicException(
                f"Character '{letter}' in word '{sampleWord}' cannot be transcribed to braille."
            )

    return ''.join(wordTrans)


def splitUnknownCharacters(text: str, isTextExpression=False) -> tuple[str, str]:
    '''
    Splits text into the part that can be written in braille and the characters that cannot.
    Set `isTextExpression` to True for words within the music, such as "dolce", which are
    written without capital signs.

    >>> braille.basic.splitUnknownCharacters('Swing (♫ = ♩♪)')
    ('Swing ( = )', '♫♩♪')

    If only the accent of a letter is a problem, the plain letter stays in the text.  Here the
    Hungarian ö can be written, but not the ű:

    >>> braille.basic.splitUnknownCharacters('Könnyű')
    ('Könnyu', 'ű')
    '''
    known = []
    unknown = []
    for character in unicodedata.normalize('NFC', text):
        try:
            if not character.isspace():
                wordToBraille(character, isTextExpression=isTextExpression)
            known.append(character)
        except BrailleBasicException:
            unknown.append(character)
            plainLetter = stringTools.stripAccents(character)
            if character.isalpha() and plainLetter != character:
                known.append(splitUnknownCharacters(plainLetter, isTextExpression)[0])
    return ' '.join(''.join(known).split()), ''.join(unknown)


def addAsterisk(
    brailleText: str,
    missing: str,
    brailleEnglish: list[str]|None = None
) -> str:
    '''
    Returns `brailleText` with a music asterisk (⠜⠢⠔) before it, which sends the reader to a
    transcriber's note.  `missing` says in English what the braille leaves out.

    >>> brailleEnglish = ['Word ⠜', 'Text Expression dolce ⠙⠕⠇⠉⠑']
    >>> braille.basic.addAsterisk('⠜⠙⠕⠇⠉⠑', '♥', brailleEnglish)
    '⠜⠢⠔⠄⠜⠙⠕⠇⠉⠑'

    The ⠄ (dot 3) after the asterisk is required before any sign that has dot 1, 2, or 3.
    (Music Braille Code 2015, 21.1)

    `brailleEnglish` is optional.  It is the list that explains each sign in `brailleText`, and
    it is changed in place: the asterisk and what is missing go at the start.

    >>> for sign in brailleEnglish:
    ...     print(sign)
    ♥: asterisk - needs transcriber note ⠜⠢⠔
    Dot 3 ⠄
    Word ⠜
    Text Expression dolce ⠙⠕⠇⠉⠑
    '''
    english = [f'{missing}: {asteriskEnglish}']
    dot = ''
    if brailleText:
        dot = next(yieldDots(brailleText[0]), '')
    if dot:
        english.append(f'Dot 3 {dot}')
    if brailleEnglish is not None:
        brailleEnglish[:0] = english
    return musicAsterisk + dot + brailleText


def numberToBraille(sampleNumber: int, withNumberSign=True, lower=False) -> str:
    '''
    Transcribes a number to UTF-8 braille. By default, the result number
    occupies the upper two thirds of braille cells with a leading number sign.
    If withNumberSign is set to False, the leading number sign will be removed.
    If lower is set to True, the position will be changed from the upper (1245
    dots) to the lower (2356 dots).

    >>> from music21.braille.basic import numberToBraille
    >>> print(numberToBraille(12))
    ⠼⠁⠃
    >>> print(numberToBraille(7))
    ⠼⠛
    >>> print(numberToBraille(37))
    ⠼⠉⠛
    '''
    numberTrans = []
    if withNumberSign:
        numberTrans.append(symbols['number'])
    if lower:
        numbers = lookup.numbersLower
    else:
        numbers = lookup.numbersUpper
    for digit in str(sampleNumber):
        try:
            numberTrans.append(numbers[int(digit)])
        except ValueError:  # pragma: no cover
            raise BrailleBasicException(
                f"Digit '{digit}' in number '{sampleNumber}' cannot be transcribed to braille."
            )
    return ''.join(numberTrans)

# ------------------------------------------------------------------------------


class BrailleBasicException(exceptions21.Music21Exception):
    pass

# ------------------------------------------------------------------------------


class Test(unittest.TestCase):
    def testTupletWithHiddenNumber(self):
        def tupletStart(quarterLength, tupletActualShow):
            n = note.Note('C4', quarterLength=quarterLength)
            n.duration.tuplets[0].tupletActualShow = tupletActualShow
            n.beamStart = True
            return n

        self.assertEqual(noteToBraille(tupletStart(1/3, 'number')), '⠆⠐⠙')
        self.assertEqual(noteToBraille(tupletStart(1/3, None)), '⠐⠸⠒⠄⠐⠙')
        self.assertEqual(noteToBraille(tupletStart(0.2, 'number')), '⠸⠢⠄⠐⠽')
        self.assertEqual(noteToBraille(tupletStart(0.2, None)), '⠐⠸⠢⠄⠐⠽')

    def testOctaveClefsShowHandSwitched(self):
        for clefClass, brailleClef in (
            (clef.Treble8vbClef, '⠜⠌⠅'),
            (clef.Treble8vaClef, '⠜⠌⠅'),
            (clef.Bass8vbClef, '⠜⠼⠅'),
            (clef.Bass8vaClef, '⠜⠼⠅'),
        ):
            self.assertEqual(clefToBraille(clefClass(), keyboardHandSwitched=True), brailleClef)

    def testHyphen(self):
        self.assertEqual(wordToBraille('B-flat'), '⠠⠃⠤⠋⠇⠁⠞')

    def testCurlyQuotesAndApostrophes(self):
        for word, expected in (
            ('L’istesso', '⠠⠇⠄⠊⠎⠞⠑⠎⠎⠕'),
            ('‘cello', '⠄⠉⠑⠇⠇⠕'),
            ('“dolce”', '⠦⠙⠕⠇⠉⠑⠴'),
        ):
            with self.subTest(word=word):
                self.assertEqual(wordToBraille(word), expected)

    def testPunctuationAndSigns(self):
        for word, expected in (
            ('&', '⠈⠯'),
            ('lento;', '⠇⠑⠝⠞⠕⠆'),
            ('–', '⠠⠤'),
            ('—', '⠠⠤'),
            ('=', '⠐⠶'),
            ('1+2', '⠼⠁⠐⠖⠼⠃'),
            ('1–4', '⠼⠁⠠⠤⠼⠙'),
            ('1,250', '⠼⠁⠂⠃⠑⠚'),
            ('50%', '⠼⠑⠚⠨⠴'),
            ('"dolce"', '⠦⠙⠕⠇⠉⠑⠴'),
            ('("dolce")', '⠶⠦⠙⠕⠇⠉⠑⠴⠶'),
            ('mezzo-"dolce"', '⠍⠑⠵⠵⠕⠤⠦⠙⠕⠇⠉⠑⠴'),
        ):
            with self.subTest(word=word):
                self.assertEqual(wordToBraille(word), expected)

    def testUnknownCharactersInText(self):
        '''
        Tests that text is still written in braille if some of its characters cannot be, with
        a music asterisk before it.  If none of them can be, there is only the asterisk.

        AI-assisted (Claude).
        '''
        import contextlib
        import io

        from music21 import dynamics
        from music21 import instrument
        from music21 import tempo

        for transcribe, el, expected in (
            (tempoTextToBraille, tempo.TempoText('Lento ♥ assai'), '⠜⠢⠔⠠⠇⠑⠝⠞⠕⠀⠁⠎⠎⠁⠊⠲'),
            (tempoTextToBraille, tempo.TempoText('lento ♥'), '⠜⠢⠔⠄⠇⠑⠝⠞⠕⠲'),
            (tempoTextToBraille, tempo.TempoText('♥'), '⠜⠢⠔'),
            (textExpressionToBraille, expressions.TextExpression('dolce ♥'), '⠜⠢⠔⠄⠜⠙⠕⠇⠉⠑'),
            (textExpressionToBraille, expressions.TextExpression('Ж'), '⠜⠢⠔'),
            (dynamicToBraille, dynamics.Dynamic('p♥'), '⠜⠢⠔⠄⠜⠏'),
            (instrumentToBraille, instrument.Instrument('Koto 箏'), '⠜⠢⠔⠠⠅⠕⠞⠕'),
        ):
            stderr = io.StringIO()
            with self.subTest(el=el), contextlib.redirect_stderr(stderr):
                self.assertEqual(transcribe(el), expected)
                self.assertIn(asteriskEnglish, el.editorial.brailleEnglish[0])
            self.assertIn('cannot be transcribed to braille', stderr.getvalue())

    def testAccentedLetters(self):
        for word, expected in (
            ('Très', '⠠⠞⠗⠘⠡⠑⠎'),
            ('Étude', '⠠⠘⠌⠑⠞⠥⠙⠑'),
            ('bien-aimé', '⠃⠊⠑⠝⠤⠁⠊⠍⠘⠌⠑'),
            ('fraîche', '⠋⠗⠁⠘⠩⠊⠉⠓⠑'),
            ('façon', '⠋⠁⠘⠯⠉⠕⠝'),
            ('Flöte', '⠠⠋⠇⠘⠒⠕⠞⠑'),
            ('Fl\u006f\u0308te', '⠠⠋⠇⠘⠒⠕⠞⠑'),  # umlaut as a separate character
            ('señor', '⠎⠑⠘⠻⠝⠕⠗'),
            ('Dvořák', '⠠⠙⠧⠕⠘⠬⠗⠘⠌⠁⠅'),
            ('Å', '⠠⠘⠫⠁'),
            ('Sundfør', '⠠⠎⠥⠝⠙⠋⠈⠡⠕⠗'),
            ('Lutosławski', '⠠⠇⠥⠞⠕⠎⠈⠡⠇⠁⠺⠎⠅⠊'),
        ):
            with self.subTest(word=word):
                self.assertEqual(wordToBraille(word), expected)

    def testUnknownAccentKeepsLetter(self):
        for text, expected in (
            ('erdő', ('erdo', 'ő')),
            ('1º', ('1o', 'º')),
            ('x²', ('x', '²')),
            ('йога', ('', 'йога')),
        ):
            for isTextExpression in (True, False):
                with self.subTest(text=text, isTextExpression=isTextExpression):
                    self.assertEqual(splitUnknownCharacters(text, isTextExpression), expected)

    def testTempoTextEndPunctuation(self):
        from music21 import tempo

        for text, expected in (
            ('Allegro', '⠠⠁⠇⠇⠑⠛⠗⠕⠲'),
            ('Allegro.', '⠠⠁⠇⠇⠑⠛⠗⠕⠲'),
            ('Presto!', '⠠⠏⠗⠑⠎⠞⠕⠖'),
            ('“Presto!”', '⠦⠠⠏⠗⠑⠎⠞⠕⠖⠴'),
            ('Presto (vivo!)', '⠠⠏⠗⠑⠎⠞⠕⠀⠶⠧⠊⠧⠕⠖⠶⠲'),
        ):
            with self.subTest(text=text):
                self.assertEqual(tempoTextToBraille(tempo.TempoText(text)), expected)

    def testTrills(self):
        '''
        Tests that trills are written as in Music Braille Code 2015, Examples 16.3-1
        and 16.3.1-1.
        '''
        from music21 import chord
        from music21 import pitch

        def trilled(n, **keywords):
            n.expressions.append(expressions.Trill(**keywords))
            return n

        flat = pitch.Accidental('flat')
        self.assertEqual(noteToBraille(trilled(note.Note('A5', type='half'))), '⠖⠨⠎')
        self.assertEqual(noteToBraille(trilled(note.Note('A#5', type='half'))), '⠖⠩⠨⠎')
        self.assertEqual(noteToBraille(trilled(note.Note('A5', type='half'), accidental=flat)),
                         '⠣⠖⠨⠎')
        self.assertEqual(chordToBraille(trilled(chord.Chord('A4 F5', type='half'))), '⠖⠨⠟⠴')

        staccato = trilled(note.Note('A5', type='half'))
        staccato.articulations.append(articulations.Staccato())
        self.assertEqual(noteToBraille(staccato), '⠦⠖⠨⠎')

    def testTrillAccidentalOnlyIfShown(self):
        from music21 import converter
        from music21 import pitch

        s = converter.parse('tinyNotation: 4/4 A2 A2')
        first, second = s.recurse().notes
        for n in (first, second):
            n.expressions.append(expressions.Trill(accidental=pitch.Accidental('sharp')))
        s.makeNotation(inPlace=True, cautionaryNotImmediateRepeat=False)
        self.assertEqual(noteToBraille(first), '⠩⠖⠸⠎')
        self.assertEqual(noteToBraille(second), '⠖⠸⠎')

    def testGraceNotes(self):
        from music21 import chord

        for graceType, slash, expected in (
            ('eighth', True, '⠢⠐⠙'),
            ('eighth', False, '⠐⠢⠐⠙'),
            ('16th', True, '⠢⠐⠽'),
            ('complex', True, '⠢⠐⠙'),
        ):
            quarterLength = {'eighth': 0.5, '16th': 0.25, 'complex': 1.25}[graceType]
            graceNote = note.Note('C4', quarterLength=quarterLength).getGrace()
            graceChord = chord.Chord('C4 A3', quarterLength=quarterLength).getGrace()
            graceNote.duration.slash = graceChord.duration.slash = slash
            with self.subTest(graceType=graceType, slash=slash):
                self.assertEqual(graceNote.duration.type, graceType)
                self.assertEqual(noteToBraille(graceNote), expected)
                self.assertEqual(chordToBraille(graceChord), expected + '⠬')

    def test256ths(self):
        from music21 import chord

        self.assertEqual(noteToBraille(note.Note('C4', type='256th')), '⠰⠣⠂⠐⠽')
        self.assertEqual(noteToBraille(note.Note('C#4', type='256th', dots=1)), '⠰⠣⠂⠩⠐⠽⠄')
        self.assertEqual(chordToBraille(chord.Chord('C4 A3', type='256th')), '⠰⠣⠂⠐⠽⠬')
        self.assertEqual(restToBraille(note.Rest(type='256th')), '⠰⠣⠂⠍')

    def testNoteWithPartsWithoutSigns(self):
        '''
        Tests that a note is still written in braille if something about it cannot be.  It
        needs a music asterisk and an octave mark before it.  (Music Braille Code 2015, 21.1)

        AI-assisted (Claude).
        '''
        import contextlib
        import io

        from music21 import chord
        from music21 import pitch

        def microtonal(name):
            p = pitch.Pitch(name)
            p.microtone = 20
            return p

        def altered(noteOrRest, *, articulation=None, expression=None):
            if articulation:
                noteOrRest.articulations.append(articulation)
            if expression:
                noteOrRest.expressions.append(expression)
            return noteOrRest

        koron = pitch.Accidental('natural')
        koron.setAttributeIndependently('name', 'koron')
        koronNote = note.Note('F4')
        koronNote.pitch.accidental = koron
        koronNote.pitch.accidental.displayStyle = 'parentheses'
        roundFermata = expressions.Fermata()
        roundFermata.shape = 'half-curve'

        for el, expected in (
            (note.Note(microtonal('F4')), '⠜⠢⠔⠐⠻'),
            (note.Note(microtonal('F#4')), '⠜⠢⠔⠄⠩⠐⠻'),
            (koronNote, '⠜⠢⠔⠐⠻'),
            (altered(note.Note('F4'), expression=roundFermata), '⠜⠢⠔⠐⠻'),
            (altered(note.Rest(), expression=roundFermata), '⠜⠢⠔⠄⠧'),
            (altered(note.Note('F4'), expression=expressions.Tremolo()), '⠜⠢⠔⠐⠻'),
            (altered(note.Note('F4'), expression=expressions.Trill(accidental=koron)),
             '⠜⠢⠔⠄⠖⠐⠻'),
            (altered(note.Note('F4'), articulation=articulations.Doit()), '⠜⠢⠔⠐⠻'),
            (chord.Chord([microtonal('F4'), 'D4']), '⠜⠢⠔⠐⠻⠬'),
            (chord.Chord(['F4', microtonal('D4')]), '⠐⠻⠜⠢⠔⠄⠬'),
            (altered(chord.Chord(['F4', 'D4']), expression=expressions.Tremolo()), '⠜⠢⠔⠐⠻⠬'),
        ):
            stderr = io.StringIO()
            with self.subTest(el=el, expected=expected), contextlib.redirect_stderr(stderr):
                if isinstance(el, note.Rest):
                    brailleText = restToBraille(el)
                elif isinstance(el, note.Note):
                    brailleText = noteToBraille(el, showOctave=False)
                else:
                    brailleText = chordToBraille(el)
                self.assertEqual(brailleText, expected)
                self.assertIn(asteriskEnglish, '\n'.join(el.editorial.brailleEnglish))
            self.assertIn('cannot be transcribed to braille', stderr.getvalue())

    def testNothingMissing(self):
        quarterTone = note.Note('F~4')
        self.assertEqual(noteToBraille(quarterTone), '⠈⠩⠐⠻')
        self.assertEqual(partsWithoutSigns(quarterTone), [])
        stringNumber = note.Note('F4')
        stringNumber.articulations.append(articulations.StringIndication(2))
        self.assertEqual(noteToBraille(stringNumber), '⠐⠻')

    def testScoopAndFalloff(self):
        n = note.Note('F4', type='quarter', dots=1)
        n.articulations = [articulations.Falloff(), articulations.Scoop(), articulations.Tenuto()]
        self.assertEqual(noteToBraille(n), '⠸⠦⠣⠄⠉⠐⠻⠄⠉⠣⠃')

    def testTurnsAndMordents(self):
        '''
        Tests that turns and mordents are written as in Music Braille Code 2015, Examples
        16.4-1, 16.4.1-1, and 16.5-1.  See also its Table 16(B) and (C).

        AI-assisted (Claude).
        '''
        from music21 import chord
        from music21 import pitch

        def ornamented(n, ornament):
            n.expressions.append(ornament)
            return n

        flat = pitch.Accidental('flat')
        sharp = pitch.Accidental('sharp')
        natural = pitch.Accidental('natural')
        for n, ornament, expected in (
            (note.Note('G3'), expressions.Turn(), '⠠⠲⠸⠳'),
            (note.Note('C4'), expressions.InvertedTurn(), '⠠⠲⠇⠐⠹'),
            (note.Note('B-2', type='half'), expressions.Turn(delay=1.0), '⠲⠣⠘⠞'),
            (note.Note('G3', type='half'), expressions.InvertedTurn(delay=1.0), '⠲⠇⠸⠗'),
            (note.Note('A4'), expressions.Turn(delay=1.0, upperAccidental=flat), '⠣⠲⠐⠪'),
            (note.Note('B4'), expressions.Turn(delay=1.0, lowerAccidental=sharp), '⠠⠩⠲⠐⠺'),
            (note.Note('D5', type='half'),
             expressions.Turn(delay=1.0, upperAccidental=flat, lowerAccidental=sharp),
             '⠣⠠⠩⠲⠨⠕'),
            (note.Note('D5'), expressions.Turn(lowerAccidental=sharp), '⠠⠩⠠⠲⠨⠱'),
            (note.Note('F3'), expressions.Mordent(), '⠐⠖⠇⠸⠻'),
            (note.Note('F3'), expressions.InvertedMordent(), '⠐⠖⠸⠻'),
            (note.Note('F2'), expressions.InvertedMordent(accidental=natural), '⠡⠐⠖⠘⠻'),
            (note.Note('F3'), expressions.Mordent(accidental=sharp), '⠩⠐⠖⠇⠸⠻'),
            (note.Note('F3'), expressions.HalfStepMordent(), '⠐⠖⠇⠸⠻'),
        ):
            with self.subTest(ornament=ornament.name):
                self.assertEqual(noteToBraille(ornamented(n, ornament)), expected)
                self.assertEqual(partsWithoutSigns(n), [])

        triad = ornamented(chord.Chord('A4 F5', type='half'), expressions.Turn())
        self.assertEqual(chordToBraille(triad), '⠠⠲⠨⠟⠴')

    def testTurnAccidentalsOnlyIfShown(self):
        from music21 import converter
        from music21 import pitch

        s = converter.parse('tinyNotation: 4/4 A2 A2')
        first, second = s.recurse().notes
        for n in (first, second):
            n.expressions.append(expressions.Turn(
                upperAccidental=pitch.Accidental('flat'),
                lowerAccidental=pitch.Accidental('sharp')))
        s.makeNotation(inPlace=True, cautionaryNotImmediateRepeat=False)
        self.assertEqual(noteToBraille(first), '⠣⠠⠩⠠⠲⠸⠎')
        self.assertEqual(noteToBraille(second), '⠠⠲⠸⠎')


if __name__ == '__main__':
    import music21
    music21.mainTest(Test)  # , verbose=True)

