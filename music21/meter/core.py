# -----------------------------------------------------------------------------
# Name:         meter.core.py
# Purpose:      Component objects for meters
#
# Authors:      Christopher Ariza
#               Michael Scott Asato Cuthbert
#
# Copyright:    Copyright © 2009-2026 Michael Scott Asato Cuthbert
# License:      BSD, see license.txt
# -----------------------------------------------------------------------------
'''
This module defines two component objects for defining nested metrical structures:
:class:`~music21.meter.core.MeterTerminal` and :class:`~music21.meter.core.MeterSequence`.
'''
from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import typing as t

from music21 import common
from music21.common.numberTools import opFrac
from music21.common.objects import FrozenObject
from music21.common.types import OffsetQL, OffsetQLIn
from music21.duration import FrozenDuration
from music21 import environment
from music21.exceptions21 import MeterException
from music21.meter import tools
from music21 import prebase

environLocal = environment.Environment('meter.core')


# -----------------------------------------------------------------------------
class MeterNode:
    '''
    Contains the attributes and methods that
    :class:`~music21.meter.core.MeterTerminal` and
    :class:`~music21.meter.core.MeterSequence` have in common: `duration`,
    `ratioEqual`, and the `subdivide` methods.

    MeterNode is not to be used on its own.
    '''
    __slots__ = ()

    # each subclass defines these; theyre declared here just for the type checker
    @property
    def numerator(self) -> int:
        raise NotImplementedError  # pragma: no cover

    @property
    def denominator(self) -> int:
        raise NotImplementedError  # pragma: no cover

    @property
    def weight(self) -> float:
        raise NotImplementedError  # pragma: no cover

    @staticmethod
    @lru_cache(1024)
    def _durationFromNumeratorDenominator(
        numerator: int,
        denominator: int,
    ) -> FrozenDuration:
        '''
        Return the FrozenDuration for a numerator and denominator: 3/8 is a dotted
        quarter.

        Cached, since the same few (1/4, 1/8, 3/8, ...) come up constantly.

        >>> meter.core.MeterTerminal._durationFromNumeratorDenominator(3, 8)
        <music21.duration.FrozenDuration 1.5>
        '''
        # NOTE: this is a performance critical method.
        return FrozenDuration(quarterLength=(4.0 * numerator) / denominator)

    @property
    def duration(self) -> FrozenDuration:
        '''
        Returns a :class:`~music21.duration.FrozenDuration` that represents
        the same length of musical time as this meter terminal
        (or meter sequence):

        >>> a = meter.MeterTerminal('3/8')
        >>> a.duration
        <music21.duration.FrozenDuration 1.5>
        >>> a.duration.type
        'quarter'
        >>> a.duration.dots
        1

        Every 3/8 terminal shares the same FrozenDuration object,
        so changing it would be a disaster. Thus, any change raises an exception:

        >>> a.duration.quarterLength = 5.0
        Traceback (most recent call last):
        TypeError: This FrozenDuration instance is immutable.

        If you need a changeable duration, unfreeze it first, and then assign
        that duration wherever it's needed.

        >>> changeable = a.duration.unfreeze()
        >>> changeable.quarterLength = 5.0
        >>> changeable
        <music21.duration.Duration 5.0>

        * Changed in v11: returns a :class:`~music21.duration.FrozenDuration`.
        '''
        return self._durationFromNumeratorDenominator(self.numerator, self.denominator)

    def ratioEqual(self, other) -> bool:
        '''
        Compare the numerator and denominator of another object.
        Note that these have to be exact matches; 3/4 is not the same as 6/8

        >>> a = meter.MeterTerminal('3/4')
        >>> b = meter.MeterTerminal('6/4')
        >>> c = meter.MeterTerminal('2/4')
        >>> d = meter.MeterTerminal('3/4')
        >>> a.ratioEqual(b)
        False
        >>> a.ratioEqual(c)
        False
        >>> a.ratioEqual(d)
        True
        '''
        if other is None:
            return False
        if (other.numerator == self.numerator
                and other.denominator == self.denominator):
            return True
        else:
            return False

    # -------------------------------------------------------------------------

    def subdivideByCount(self, countRequest=None) -> MeterSequence:
        '''
        returns a MeterSequence made up of taking this MeterTerminal and
        subdividing it into the given number of parts.  Each of those parts
        is a MeterTerminal

        >>> a = meter.MeterTerminal('3/4')
        >>> b = a.subdivideByCount(3)
        >>> b
        <music21.meter.core.MeterSequence {1/4+1/4+1/4}>
        >>> len(b)
        3
        >>> b[0]
        <music21.meter.core.MeterTerminal 1/4>

        What happens if we do this?

        >>> a = meter.MeterTerminal('5/8')
        >>> b = a.subdivideByCount(2)
        >>> b
        <music21.meter.core.MeterSequence {2/8+3/8}>
        >>> len(b)
        2
        >>> b[0]
        <music21.meter.core.MeterTerminal 2/8>
        >>> b[1]
        <music21.meter.core.MeterTerminal 3/8>

        But what if you want to divide into 3/8+2/8 or something else?
        for that, see the :meth:`~music21.meter.MeterSequence.partitioned` method
        of :class:`~music21.meter.MeterSequence`.
        '''
        # cannot set the weight of this MeterSequence w/o having offsets
        # pass this object as an argument; when subdividing, use autoWeight
        return _buildSequence(self, countRequest, autoWeight=True, targetWeight=self.weight)

    def subdivideByList(self, numeratorList) -> MeterSequence:
        '''
        Return a MeterSequence dividing this
        MeterTerminal according to the numeratorList

        >>> a = meter.MeterTerminal('3/4')
        >>> b = a.subdivideByList([1, 1, 1])
        >>> b
        <music21.meter.core.MeterSequence {1/4+1/4+1/4}>
        >>> len(b)
        3
        >>> b[0]
        <music21.meter.core.MeterTerminal 1/4>

        Unequal subdivisions work:

        >>> c = a.subdivideByList([1, 2])
        >>> c
        <music21.meter.core.MeterSequence {1/4+2/4}>
        >>> len(c)
        2
        >>> (c[0], c[1])
        (<music21.meter.core.MeterTerminal 1/4>, <music21.meter.core.MeterTerminal 2/4>)

        So does subdividing by strings

        >>> c = a.subdivideByList(['2/4', '1/4'])
        >>> len(c)
        2
        >>> (c[0], c[1])
        (<music21.meter.core.MeterTerminal 2/4>, <music21.meter.core.MeterTerminal 1/4>)

        See :meth:`~music21.meter.MeterSequence.partitionedByList` method
        of :class:`~music21.meter.MeterSequence` for more details.
        '''
        # elevate to meter sequence, then partition
        ms = _buildSequence(self)  # do not need to autoWeight here
        return ms.partitionedByList(numeratorList)  # this will split weight

    def subdivide(
        self,
        value: Sequence[int | str] | int
    ) -> MeterSequence:
        '''
        Subdivision takes a MeterTerminal and, making it into a collection of MeterTerminals,
        Returns a MeterSequence.

        This is different from partitioning a MeterSequence. `subdivide` does not happen
        in place and instead returns a new object.

        If an integer is provided, assume it is a partition count.
        '''
        if common.isListLike(value):
            return self.subdivideByList(value)
        elif common.isNum(value):
            return self.subdivideByCount(value)
        else:
            raise MeterException(f'cannot process partition argument {value}')


# -----------------------------------------------------------------------------

class MeterTerminal(prebase.ProtoM21Object, MeterNode, FrozenObject):
    '''
    A MeterTerminal is a nestable primitive of rhythmic division.

    >>> a = meter.MeterTerminal('2/4')
    >>> a.duration.quarterLength
    2.0
    >>> a = meter.MeterTerminal('3/8')
    >>> a.duration.quarterLength
    1.5
    >>> a = meter.MeterTerminal('5/2')
    >>> a.duration.quarterLength
    10.0

    A MeterTerminal cannot be changed once it is made.  To get one with a
    different numerator, denominator, or weight, use :meth:`modify`:

    >>> a.numerator = 6
    Traceback (most recent call last):
    TypeError: This MeterTerminal instance is immutable.
    >>> a.modify(numerator=6)
    <music21.meter.core.MeterTerminal 6/2>

    So a deepcopy of a MeterTerminal is just the same object, and two
    MeterTerminals with the same values are equal:

    >>> import copy
    >>> copy.deepcopy(a) is a
    True
    >>> meter.MeterTerminal('2/4') == meter.MeterTerminal('2/4')
    True

    * Changed in v11: cannot be changed after creation, so `mt.numerator = 2`
      becomes `mt = mt.modify(numerator=2)`, likewise for `denominator` and
      `weight`.  `duration` cannot be set.  A deepcopy is the same object, and
      `==` compares values.  Numerator and denominator must be positive.
    '''
    # CLASS VARIABLES #

    __slots__ = (
        '_denominator',
        '_numerator',
        '_weight',
    )

    # slot type declarations (for the type checker); set via object.__setattr__
    _numerator: int
    _denominator: int
    _weight: float

    # INITIALIZER #
    def __init__(self, slashNotation: str|None = None, weight: float = 1.0, *,
                 numerator: int = 1, denominator: int = 1):
        if slashNotation is not None:
            # raise MeterException early if there is a problem.
            values = tools.slashToTuple(slashNotation)
            numerator = values.numerator
            denominator = values.denominator
        if numerator <= 0 or denominator <= 0:
            raise MeterException(
                f'numerator and denominator must be positive, not {numerator}/{denominator}')
        # we use object.__setattr__ instead of just self._numerator = numerator
        # because FrozenObject's own __setattr__ searches the
        # call stack on every set to see if it is inside __init__, which is slow.
        object.__setattr__(self, '_numerator', numerator)
        object.__setattr__(self, '_denominator', denominator)
        object.__setattr__(self, '_weight', weight)

    # SPECIAL METHODS #

    def __deepcopy__(self, memo=None):
        '''
        Helper method for the deepcopy function in copy.py.

        Do not call this directly.

        A MeterTerminal cannot change, so its deepcopy returns the same object.  This
        saves a lot of time, since copying a Stream copies its TimeSignatures.
        '''
        return self

    def __copy__(self):
        '''
        A MeterTerminal is immutable, so a shallow copy is also just itself.
        '''
        return self

    def _reprInternal(self):
        return str(self)

    def __str__(self):
        return str(int(self.numerator)) + '/' + str(int(self.denominator))

    def modify(self, **keywords) -> MeterTerminal:
        '''
        Return a new MeterTerminal like this one
        but with a different ``numerator``,
        ``denominator``, and/or ``weight``.  Anything not mentioned carries over:

        >>> twoFour = meter.MeterTerminal('2/4', weight=0.5)
        >>> threeFour = twoFour.modify(numerator=3)
        >>> threeFour
        <music21.meter.core.MeterTerminal 3/4>
        >>> threeFour.weight
        0.5

        The original is unchanged:

        >>> twoFour
        <music21.meter.core.MeterTerminal 2/4>

        Asking for the same values again gives the same object:

        >>> twoFour.modify(numerator=3) is threeFour
        True

        Any other keyword raises a ValueError:

        >>> twoFour.modify(parenthesis=True)
        Traceback (most recent call last):
        ValueError: MeterTerminal.modify() does not accept ['parenthesis']...

        On Python 3.13 and later, ``copy.replace(twoFour, numerator=3)`` does the
        same thing. (Import the `copy` module first.)
        '''
        extra = set(keywords) - {'numerator', 'denominator', 'weight'}
        if extra:
            raise ValueError(
                f'MeterTerminal.modify() does not accept {sorted(extra)}; allowed '
                'keywords are numerator, denominator, weight.')
        denominator = keywords.get('denominator', self._denominator)
        if denominator <= 0 or denominator & (denominator - 1):
            raise MeterException(f'bad denominator value: {denominator}')
        return getMeterTerminal(
            numerator=keywords.get('numerator', self._numerator),
            denominator=denominator,
            weight=keywords.get('weight', self._weight),
        )

    # copy.replace() support (Python 3.13+)
    __replace__ = modify

    # -------------------------------------------------------------------------
    # properties

    @property
    def weight(self) -> float:
        '''
        Return the weight of a MeterTerminal.

        >>> a = meter.MeterTerminal('2/4', 0.5)
        >>> a.weight
        0.5

        To get a MeterTerminal with a different weight, use :meth:`modify`:

        >>> a.modify(weight=0.25)
        <music21.meter.core.MeterTerminal 2/4>

        * Changed in v11: weight is immutable and must be a float (not int).
        '''
        return self._weight

    @property
    def numerator(self) -> int:
        '''
        Return the numerator of the MeterTerminal.

        >>> a = meter.MeterTerminal('2/4')
        >>> a.numerator
        2

        To get a MeterTerminal with a different numerator, use :meth:`modify`:

        >>> a.modify(numerator=3)
        <music21.meter.core.MeterTerminal 3/4>

        * Changed in v11: numerator is immutable.
        '''
        return self._numerator

    @property
    def denominator(self) -> int:
        '''
        Return the denominator of the MeterTerminal.

        >>> a = meter.MeterTerminal('2/4')
        >>> a.denominator
        4

        To get a MeterTerminal with a different denominator, use :meth:`modify`:

        >>> a.modify(denominator=8)
        <music21.meter.core.MeterTerminal 2/8>

        * Changed in v11: denominator is immutable.
        '''
        return self._denominator

    @property
    def depth(self):
        '''
        Return how many levels deep this part is -- the depth of a terminal is always 1
        '''
        return 1


# -----------------------------------------------------------------------------

@lru_cache(1024)
def getMeterTerminal(numerator: int, denominator: int,
                     weight: float = 1.0) -> MeterTerminal:
    '''
    Return a :class:`MeterTerminal` with these values, reusing the one from an
    earlier call if there is one.  MeterTerminals cannot change, so every plain
    1/4 can safely be the same object.  The 1024 most recently used are kept.

    >>> quarter = meter.core.getMeterTerminal(1, 4)
    >>> quarter
    <music21.meter.core.MeterTerminal 1/4>
    >>> meter.core.getMeterTerminal(1, 4) is quarter
    True

    A different weight means a different MeterTerminal:

    >>> meter.core.getMeterTerminal(1, 4, weight=0.5) is quarter
    False
    '''
    return MeterTerminal(numerator=numerator, denominator=denominator, weight=weight)


# -----------------------------------------------------------------------------


def _removedInPlaceMethod(oldName: str, newName: str):
    '''
    Return a method named `oldName` that raises a MeterException pointing to
    `newName`, the method that returns a new MeterSequence instead.
    '''
    def removed(self, *arguments, **keywords):
        raise MeterException(
            f'MeterSequence is immutable, so {oldName}() cannot change it in place. '
            f'Use the new sequence that {newName}() returns: '
            f'ms = ms.{newName}(...), or for a TimeSignature, '
            f'ts.beatSequence = ts.beatSequence.{newName}(...)')

    removed.__name__ = oldName
    removed.__qualname__ = f'MeterSequence.{oldName}'
    removed.__doc__ = (f'Raises a MeterException.  Use :meth:`{newName}`, which '
                       'returns a new MeterSequence.\n\n'
                       '* Changed in v11: no longer changes the sequence in place.')
    return removed


class MeterSequence(prebase.ProtoM21Object, MeterNode, FrozenObject):
    '''
    A MeterSequence is a sequence of MeterTerminals or other MeterSequences.

    >>> ms = meter.MeterSequence('4/4', 4)
    >>> ms
    <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>

    Like a :class:`~music21.meter.core.MeterTerminal`, it cannot be changed once
    it is made.  Methods such as :meth:`partitioned` and :meth:`setIndex` leave it
    alone and return a new MeterSequence, so be sure to keep the result:

    >>> halves = ms.partitioned(2)
    >>> halves
    <music21.meter.core.MeterSequence {1/2+1/2}>
    >>> ms
    <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>

    The methods that changed a sequence in place raise an exception and name
    the method to use instead:

    >>> ms.partition(2)
    Traceback (most recent call last):
    music21.exceptions21.MeterException: MeterSequence is immutable, so partition()
        cannot change it in place. Use the new sequence that partitioned() returns:
        ms = ms.partitioned(...), or for a TimeSignature,
        ts.beatSequence = ts.beatSequence.partitioned(...)

    Since it cannot change, a deepcopy is just the same object, two MeterSequences
    with the same contents are equal, and a MeterSequence can be a dictionary key:

    >>> import copy
    >>> copy.deepcopy(ms) is ms
    True
    >>> meter.MeterSequence('4/4', 4) == meter.MeterSequence('4/4', 4)
    True

    * Changed in v11: cannot be changed after creation.  `ms.partition(2)` becomes
      `ms = ms.partitioned(2)`, and likewise for `partitionedByCount()`,
      `partitionedByList()`, `partitionedByOtherMeterSequence()`,
      `subdividedPartitionsEqual()`, and `subdividedNestedHierarchy()`.
      `ms.setLevelWeight(x)` becomes `ms = ms.withLevelWeight(x)`,
      `ms[0] = x` becomes `ms = ms.setIndex(0, x)`, `ms.weight = 1.0` becomes
      `ms = ms.withWeight(1.0)`, and `ms.load('4/4')` becomes
      `ms = meter.MeterSequence('4/4')`.  The old forms raise an exception.
      Removed `subdivideByOther()`: use `meter.MeterSequence(other)`.
      `meter.MeterSequence()` is 1/1, not empty.
    '''

    # CLASS VARIABLES #

    __slots__ = (
        '_denominator',
        '_numerator',
        '_partition',
        'parenthesis',
        'summedNumerator',
    )

    # slot type declarations (for the type checker); set via object.__setattr__
    _numerator: int
    _denominator: int
    _partition: tuple[MeterNode, ...]
    parenthesis: bool
    summedNumerator: bool

    # INITIALIZER #

    def __init__(
        self,
        value: str | MeterTerminal | Sequence[MeterTerminal] | Sequence[str] | None = None,
        partitionRequest: t.Any|None = None,
    ):
        # object.__setattr__ below for speed: see MeterTerminal.__init__
        numerator, denominator, partitionList, summedNumerator = _loadData(value)
        parenthesis = False
        if partitionRequest is not None:
            built = makeSequence(
                numerator, denominator, tuple(partitionList),
                summedNumerator=summedNumerator
            ).partitioned(partitionRequest)
            numerator = built._numerator
            denominator = built._denominator
            partitionList = list(built._partition)
            summedNumerator = built.summedNumerator
            parenthesis = built.parenthesis

        object.__setattr__(self, '_numerator', numerator)
        object.__setattr__(self, '_denominator', denominator)
        object.__setattr__(self, '_partition', tuple(partitionList))
        object.__setattr__(self, 'summedNumerator', summedNumerator)
        object.__setattr__(self, 'parenthesis', parenthesis)

    # SPECIAL METHODS #

    def __deepcopy__(self, memo=None):
        '''
        A MeterSequence cannot change, so its deepcopy is the same object.

        >>> from copy import deepcopy
        >>> ms1 = meter.MeterSequence('4/4+3/8')
        >>> deepcopy(ms1) is ms1
        True
        '''
        return self

    def __copy__(self):
        '''
        A MeterSequence is immutable, so a shallow copy is also just itself.
        '''
        return self

    def modify(self, **keywords) -> MeterSequence:
        '''
        Return a MeterSequence like this one but with a different ``partition``,
        ``parenthesis``, and/or ``summedNumerator``.

        >>> ms = meter.MeterSequence('4/4', 4)
        >>> ms
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>

        Modify so that there's a parenthesis around the whole sequence. The original
        is unchanged.

        >>> ms.parenthesis
        False
        >>> ms2 = ms.modify(parenthesis=True)
        >>> ms2.parenthesis
        True
        >>> ms.parenthesis
        False

        The numerator, denominator, and weight come from the partition, so they
        cannot be changed here: use :meth:`partitioned`, :meth:`setIndex`, or
        :meth:`withWeight`.  These, like any other keyword, raise a ValueError:

        >>> ms.modify(numerator=3)
        Traceback (most recent call last):
        ValueError: MeterSequence.modify() does not accept ['numerator']...
        >>> ms.modify(weight=1.5)
        Traceback (most recent call last):
        ValueError: MeterSequence.modify() does not accept ['weight']...

        On Python 3.13 and later, ``copy.replace(ms, parenthesis=True)`` does the
        same thing.
        '''
        extra = set(keywords) - {'partition', 'parenthesis', 'summedNumerator'}
        if extra:
            raise ValueError(
                f'MeterSequence.modify() does not accept {sorted(extra)}; allowed '
                'keywords are partition, parenthesis, summedNumerator.')
        partition = tuple(keywords.get('partition', self._partition))
        numerator, denominator = _ratioFromPartition(partition)
        return makeSequence(
            numerator, denominator, partition,
            parenthesis=keywords.get('parenthesis', self.parenthesis),
            summedNumerator=keywords.get('summedNumerator', self.summedNumerator),
        )

    # copy.replace() support (Python 3.13+)
    __replace__ = modify

    def __getitem__(self, key: int) -> MeterNode:
        '''
        Get an MeterTerminal (or MeterSequence) from _partition

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a[3].numerator
        1
        '''
        try:
            return self._partition[key]
        except IndexError as ie:
            raise IndexError(f'MeterSequence does not have entry {key}.') from ie

    def __iter__(self):
        '''
        Support iteration of top level partitions

        >>> a = meter.MeterSequence('4/4', 2)
        >>> for x in a:
        ...     print(repr(x))
        <music21.meter.core.MeterTerminal 1/2>
        <music21.meter.core.MeterTerminal 1/2>
        '''
        return iter(self._partition)

    def __len__(self):
        '''
        Return the length of the partition list

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
        >>> len(a)
        4
        '''
        return len(self._partition)

    def __setitem__(self, key: int, value: MeterNode) -> t.NoReturn:
        '''
        Raises a TypeError: a MeterSequence is immutable.  Use :meth:`setIndex`.

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a[0] = a[0].subdivide(2)
        Traceback (most recent call last):
        TypeError: MeterSequence is immutable: use ms = ms.setIndex(0, value)

        * Changed in v11: raises a TypeError.
        '''
        raise TypeError(f'MeterSequence is immutable: use ms = ms.setIndex({key}, value)')

    def load(self, *arguments, **keywords) -> t.NoReturn:
        '''
        Raises a MeterException: a MeterSequence is immutable.  Pass the value
        to the constructor or to :func:`getMeterSequence` instead.

        >>> ms = meter.MeterSequence()
        >>> ms.load('4/4')
        Traceback (most recent call last):
        music21.exceptions21.MeterException: MeterSequence is immutable, so load()
            cannot change it: use ms = meter.MeterSequence('4/4')

        * Changed in v11: no longer changes the sequence in place.
        '''
        value = repr(arguments[0]) if arguments else '...'
        raise MeterException('MeterSequence is immutable, so load() cannot change it: '
                             f'use ms = meter.MeterSequence({value})')

    def setIndex(self, index: int, value: MeterNode) -> MeterSequence:
        '''
        Return a new MeterSequence with the element at `index` replaced by
        `value`, which must fill the same space.

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
        >>> a[0]
        <music21.meter.core.MeterTerminal 1/4>
        >>> a = a.setIndex(0, a[0].subdivide(2))
        >>> a
        <music21.meter.core.MeterSequence {{1/8+1/8}+1/4+1/4+1/4}>

        To change something nested, call setIndex at each level. For instance,
        this is how a[0][0] (which is 1/8) would become 1/16:

        >>> eighthToReplace = a[0][0]
        >>> eighthToReplace
        <music21.meter.core.MeterTerminal 1/8>
        >>> a = a.setIndex(0, a[0].setIndex(0, eighthToReplace.subdivide(2)))
        >>> a
        <music21.meter.core.MeterSequence {{{1/16+1/16}+1/8}+1/4+1/4+1/4}>

        Two sixteenths cannot fill the space of a quarter, so trying to replace
        a 1/4 terminal with {1/16+1/16} will raise an error:

        >>> a[3]
        <music21.meter.core.MeterTerminal 1/4>
        >>> twoSixteenths = a[0][0]
        >>> twoSixteenths
        <music21.meter.core.MeterSequence {1/16+1/16}>
        >>> a.setIndex(3, twoSixteenths)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: cannot insert {1/16+1/16} into space of 1/4

        * New in v11: use instead of ``ms[index] = value``.
        '''
        # comparison of numerator and denominator
        if not isinstance(value, MeterNode):
            raise MeterException('values in MeterSequences must be MeterTerminals or '
                                 f'MeterSequences, not {value}')
        if not value.ratioEqual(self[index]):
            raise MeterException(f'cannot insert {value} into space of {self[index]}')
        newPartition = list(self._partition)
        newPartition[index] = value
        return self._rebuild(newPartition)

    def __str__(self):
        return '{' + self.partitionDisplay + '}'

    def _reprInternal(self):
        return str(self)

    @property
    def partitionDisplay(self):
        '''
        Property -- Display the partition as a str without the surrounding curly brackets.

        >>> a = meter.MeterSequence('4/4')
        >>> a.partitionDisplay
        '4/4'
        >>> a = meter.MeterSequence('2/4+6/8')
        >>> a.partitionDisplay
        '2/4+6/8'

        partitionDisplay is most useful for non-divided meter sequences. This is less helpful:

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a.partitionDisplay
        '1/4+1/4+1/4+1/4'
        '''
        msg = []
        for mt in self._partition:
            msg.append(str(mt))
        return '+'.join(msg)

    # -------------------------------------------------------------------------

    def _rebuild(self, partition: list) -> MeterSequence:
        '''
        Return a MeterSequence like this one but with a different partition.  The
        numerator and denominator stay the same, so the partition must add up to them.
        '''
        return makeSequence(
            self._numerator, self._denominator, tuple(partition),
            parenthesis=self.parenthesis, summedNumerator=self.summedNumerator)

    def getPartitionOptions(self) -> tools.MeterOptions:
        '''
        Return either a cached or a new set of division/partition options.

        Calls `tools.divisionOptionsAlgo` and `tools.divisionOptionsPreset`
        (which will be empty except if the numerator is 5).

        Works on anything that has a .numerator and .denominator.

        >>> meter.MeterSequence('3/4').getPartitionOptions()
        (('1/4', '1/4', '1/4'),
         ('1/8', '1/8', '1/8', '1/8', '1/8', '1/8'),
         ('1/16', '1/16', '1/16', '1/16', '1/16', '1/16', '1/16',
          '1/16', '1/16', '1/16', '1/16', '1/16'),
         ('3/4',), ('6/8',), ('12/16',), ('24/32',), ('48/64',), ('96/128',))

        The additional 2 + 2 + 1 and 2 + 1 + 2 options for numerator 5 are at the end.

        >>> meter.MeterSequence('5/32').getPartitionOptions()
        (('2/32', '3/32'),
         ('3/32', '2/32'),
         ('1/32', '1/32', '1/32', '1/32', '1/32'),
         ('1/64', '1/64', '1/64', '1/64', '1/64',
          '1/64', '1/64', '1/64', '1/64', '1/64'),
         ('5/32',), ('10/64',), ('20/128',),
         ('2/32', '2/32', '1/32'), ('2/32', '1/32', '2/32'))
        '''
        # all-string python dictionaries are optimized; use string key
        n = int(self.numerator)
        d = int(self.denominator)
        opts = []
        opts.extend(list(tools.divisionOptionsAlgo(n, d)))
        opts.extend(list(tools.divisionOptionsPreset(n, d)))
        # store for access later
        return tuple(opts)

    # -------------------------------------------------------------------------

    def partitionedByCount(self, countRequest: int, loadDefault: bool = True) -> MeterSequence:
        '''
        Return a new MeterSequence dividing this one into the requested number
        of parts.

        If it is not possible to divide it into the requested number, and
        loadDefault is `True`, then give the default partition.

        >>> a = meter.MeterSequence('4/4')
        >>> a
        <music21.meter.core.MeterSequence {4/4}>
        >>> a = a.partitionedByCount(2)
        >>> a
        <music21.meter.core.MeterSequence {1/2+1/2}>
        >>> str(a)
        '{1/2+1/2}'
        >>> a = a.partitionedByCount(4)
        >>> a
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
        >>> str(a)
        '{1/4+1/4+1/4+1/4}'

        The partitions are not guaranteed to be the same length if the
        meter is irregular:

        >>> b = meter.MeterSequence('5/8')
        >>> b = b.partitionedByCount(2)
        >>> b
         <music21.meter.core.MeterSequence {2/8+3/8}>

        This relies on a pre-defined exemption for partitioning 5 by 3:

        >>> b = b.partitionedByCount(3)
        >>> str(b)
        '{2/8+2/8+1/8}'

        Here we use loadDefault=True to get the default partition in case
        there is no known way to do this:

        >>> a = meter.MeterSequence('5/8')
        >>> a = a.partitionedByCount(11)
        >>> str(a)
        '{2/8+3/8}'

        If loadDefault is False then an error is raised:

        >>> a.partitionedByCount(11, loadDefault=False)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: Cannot set partition by 11 (5/8)

        * New in v11: replaces `partitionByCount()`, which changed the sequence in place.
        '''
        opts = self.getPartitionOptions()
        optMatch = None
        # get the first encountered load string with the desired
        # number of beats
        for opt in opts:
            if len(opt) == countRequest:
                optMatch = opt
                break

        # if no matches this method provides a default
        if optMatch is None:
            if loadDefault and opts:
                optMatch = opts[0]
            else:
                raise MeterException(
                    f'Cannot set partition by {countRequest} ({self.numerator}/{self.denominator})'
                )

        targetWeight = self.weight
        partition = [_coerceTerminal(mStr) for mStr in optMatch]
        partition = _applyWeight(partition, self.numerator, self.denominator, targetWeight)
        return self._rebuild(partition)

    def partitionedByList(
        self,
        numeratorList: Sequence[int] | Sequence[str]
    ) -> MeterSequence:
        '''
        Given a numerator list, return a new MeterSequence partitioned into a
        list of MeterTerminals.

        >>> a = meter.MeterSequence('4/4')
        >>> a = a.partitionedByList([1, 1, 1, 1])
        >>> str(a)
        '{1/4+1/4+1/4+1/4}'

        This divides it into two equal parts:

        >>> a = a.partitionedByList([1, 1])
        >>> str(a)
        '{1/2+1/2}'

        And now into one big part:

        >>> a = a.partitionedByList([1])
        >>> str(a)
        '{1/1}'

        Here we divide 4/4 very unconventionally:

        >>> a = a.partitionedByList(['3/4', '1/8', '1/8'])
        >>> a
        <music21.meter.core.MeterSequence {3/4+1/8+1/8}>

        But the basics of the MeterSequence must be observed:

        >>> a.partitionedByList(['3/4', '1/8', '5/8'])
        Traceback (most recent call last):
        music21.exceptions21.MeterException: Cannot set partition by ['3/4', '1/8', '5/8']

        * New in v11: replaces `partitionByList()`, which changed the sequence in place.
        '''
        optMatch: Sequence[MeterNode] | tuple[str, ...] | None = None

        # assume a list of terminal definitions
        if isinstance(numeratorList[0], str):
            testPartition = [_coerceTerminal(t.cast(str, mtStr)) for mtStr in numeratorList]
            testNum, testDen = _ratioFromPartition(testPartition)
            testDur = MeterNode._durationFromNumeratorDenominator(
                testNum, testDen).quarterLength
            # if durations are equal, this can be used as a partition
            if self.duration.quarterLength == testDur:
                optMatch = testPartition
            else:
                raise MeterException(f'Cannot set partition by {numeratorList}')

        elif sum(t.cast('list[int]', numeratorList)) in [self.numerator * x for x in range(1, 9)]:
            for i in range(1, 9):
                if sum(t.cast('list[int]', numeratorList)) == self.numerator * i:
                    optMatchInner: list[str] = []
                    for n in numeratorList:
                        optMatchInner.append(f'{n}/{self.denominator * i}')
                    optMatch = tuple(optMatchInner)
                    break

        # last resort: search options
        else:
            opts = self.getPartitionOptions()
            for opt in opts:
                # get numerators as numbers
                nFound = [int(x.split('/')[0]) for x in opt]
                if nFound == numeratorList:
                    optMatch = opt
                    break

        if optMatch is None:
            raise MeterException(
                f'Cannot set partition by {numeratorList} ({self.numerator}/{self.denominator})'
            )

        # Since we have a numerator/denominator match, build the new sequence
        targetWeight = self.weight
        partition = [_coerceTerminal(mStr) for mStr in optMatch]
        partition = _applyWeight(partition, self.numerator, self.denominator, targetWeight)
        return self._rebuild(partition)

    def partitionedByOtherMeterSequence(self, other: MeterSequence) -> MeterSequence:
        '''
        Return a new MeterSequence with the partition found in another
        MeterSequence.

        >>> a = meter.MeterSequence('4/4', 4)
        >>> str(a)
        '{1/4+1/4+1/4+1/4}'

        >>> b = meter.MeterSequence('4/4', 2)
        >>> a = a.partitionedByOtherMeterSequence(b)
        >>> len(a)
        2
        >>> str(a)
        '{1/2+1/2}'

        * New in v11: replaces `partitionByOtherMeterSequence()`, which changed the
          sequence in place.
        '''
        if (self.numerator == other.numerator
                and self.denominator == other.denominator):
            targetWeight = self.weight
            # other's members are immutable, so they can be shared directly
            partition = list(other._partition)
            partition = _applyWeight(partition, self.numerator, self.denominator, targetWeight)
            return self._rebuild(partition)
        else:
            raise MeterException('Cannot set partition for unequal MeterSequences')

    def partitioned(
        self,
        value: int | Sequence[str] | Sequence[MeterTerminal] | Sequence[int] | MeterSequence,
        loadDefault=False
    ) -> MeterSequence:
        '''
        Return a new MeterSequence partitioned according to `value`.

        A simple way to partition based on argument time. Single integers
        are treated as beat counts; lists are treated as numerator lists;
        MeterSequence objects are partitioned by calling partitionedByOtherMeterSequence().

        >>> a = meter.MeterSequence('5/4+3/8')
        >>> len(a)
        2
        >>> str(a)
        '{5/4+3/8}'

        >>> b = meter.MeterSequence('13/8')
        >>> len(b)
        1
        >>> str(b)
        '{13/8}'
        >>> b = b.partitioned(13)
        >>> len(b)
        13
        >>> str(b)
        '{1/8+1/8+1/8+...+1/8}'

        >>> a = a.partitioned(b)
        >>> len(a)
        13
        >>> str(a)
        '{1/8+1/8+1/8+...+1/8}'

        Demo of loadDefault: if impossible, then do it another way:

        >>> c = meter.MeterSequence('3/128')
        >>> c.partitioned(2)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: Cannot set partition by 2 (3/128)

        >>> c = meter.MeterSequence('3/128')
        >>> c = c.partitioned(2, loadDefault=True)
        >>> len(c)
        3
        >>> str(c)
        '{1/128+1/128+1/128}'

        * Changed in v9.3: if given a list it must either be all numbers, all strings,
          or all MeterTerminals, not a mix (which was undocumented and buggy)
        * New in v11: replaces `partition()`, which changed the sequence in place.
        '''
        if common.isListLike(value):
            return self.partitionedByList(value)
        elif isinstance(value, MeterSequence):
            return self.partitionedByOtherMeterSequence(value)
        elif isinstance(value, int):
            return self.partitionedByCount(value, loadDefault=loadDefault)
        else:
            raise MeterException(f'cannot process partition argument {value}')

    def subdividedPartitionsEqual(self, divisions: int|None = None) -> MeterSequence:
        '''
        Return a new MeterSequence with all partitions subdivided by
        equally-spaced divisions, given a divisions value.

        Divisions value may optionally be a MeterSequence,
        from which a top-level partitioning structure is derived.

        Example:  First we will do a normal partition (not subdivided partition)

        >>> ms = meter.MeterSequence('2/4')
        >>> ms
        <music21.meter.core.MeterSequence {2/4}>
        >>> len(ms)
        1
        >>> ms[0]
        <music21.meter.core.MeterTerminal 2/4>
        >>> len(ms[0])
        Traceback (most recent call last):
        TypeError: object of type 'MeterTerminal' has no len()

        Divide the Sequence into two parts, so now there are two
        MeterTerminals of 1/4 each:

        >>> ms = ms.partitioned(2)
        >>> ms
        <music21.meter.core.MeterSequence {1/4+1/4}>
        >>> len(ms)
        2
        >>> ms[0]
        <music21.meter.core.MeterTerminal 1/4>
        >>> ms[1]
        <music21.meter.core.MeterTerminal 1/4>

        But what happens if we want to divide each of those into 1/8+1/8 are replace
        them by MeterSequences?  subdividedPartitionsEqual is what is needed.

        >>> ms = ms.subdividedPartitionsEqual(2)
        >>> ms
        <music21.meter.core.MeterSequence {{1/8+1/8}+{1/8+1/8}}>

        Length is still 2, but each of the components are now MeterSequences of their
        own:

        >>> len(ms)
        2
        >>> ms[0]
        <music21.meter.core.MeterSequence {1/8+1/8}>
        >>> ms[1]
        <music21.meter.core.MeterSequence {1/8+1/8}>

        To subdivide something nested, put the result back with :meth:`setIndex`:

        >>> ms = ms.setIndex(0, ms[0].subdividedPartitionsEqual(2))
        >>> ms
        <music21.meter.core.MeterSequence {{{1/16+1/16}+{1/16+1/16}}+{1/8+1/8}}>
        >>> ms = ms.setIndex(1, ms[1].subdividedPartitionsEqual(2))
        >>> ms
        <music21.meter.core.MeterSequence {{{1/16+1/16}+{1/16+1/16}}+{{1/16+1/16}+{1/16+1/16}}}>

        If None is given as a parameter, then it will try to find something logical.

        >>> ms = meter.MeterSequence('2/4+3/4')
        >>> ms = ms.subdividedPartitionsEqual(None)
        >>> ms
        <music21.meter.core.MeterSequence {{1/4+1/4}+{1/4+1/4+1/4}}>

        If any partition cannot be divided by the given count, a MeterException is raised:

        >>> ms = meter.MeterSequence('5/8+3/8')
        >>> len(ms)
        2
        >>> ms.subdividedPartitionsEqual(5)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: Cannot set partition by 5 (3/8)

        * New in v11: replaces `subdividePartitionsEqual()`, which changed the sequence in place.
        '''
        newPartition: list[MeterNode] = []
        for i in range(len(self)):
            el = self[i]
            if divisions is None:  # get dynamically
                partitionNumerator: int = el.numerator
                if partitionNumerator in (1, 2, 4, 8, 16, 32, 64):
                    divisionsLocal = 2
                elif partitionNumerator == 3:
                    divisionsLocal = 3
                elif partitionNumerator in (6, 9, 12, 15, 18, 21, 24, 27):
                    divisionsLocal = partitionNumerator // 3
                else:
                    # TODO: get from the smallest prime number
                    divisionsLocal = partitionNumerator
            else:
                divisionsLocal = divisions
            newPartition.append(el.subdivide(divisionsLocal))

        return self._rebuild(newPartition)

    def subdividedNestedHierarchy(self, depth, firstPartitionForm=None,
                                 normalizeDenominators=True) -> MeterSequence:
        '''
        Return a new MeterSequence with a nested structure down to a specified
        depth; the first division is set to one; the second division may be by
        2 or 3; remaining divisions are always by 2.

        `normalizeDenominators`, if True, will reduce all denominators to the same minimum level.

        >>> ms = meter.MeterSequence('4/4')
        >>> ms.subdividedNestedHierarchy(1)
        <music21.meter.core.MeterSequence {{1/2+1/2}}>
        >>> ms.subdividedNestedHierarchy(2)
        <music21.meter.core.MeterSequence {{{1/4+1/4}+{1/4+1/4}}}>
        >>> ms.subdividedNestedHierarchy(3)
        <music21.meter.core.MeterSequence {{{{1/8+1/8}+{1/8+1/8}}+{{1/8+1/8}+{1/8+1/8}}}}>

        I think you get the picture!

        The effects above are not cumulative -- each call starts from ``ms`` --
        so users can skip directly to whatever level of hierarchy they want.

        >>> ms2 = meter.MeterSequence('4/4')
        >>> ms2.subdividedNestedHierarchy(3)
        <music21.meter.core.MeterSequence {{{{1/8+1/8}+{1/8+1/8}}+{{1/8+1/8}+{1/8+1/8}}}}>

        * New in v11: replaces `subdivideNestedHierarchy()`, which changed the sequence in place.
        '''
        # as a hierarchical representation, zeroth subdivision must be 1
        ms = self.partitioned(1)
        depthCount = 0

        # initial divisions are often based on numerator or are provided
        # by looking at the number of top-level beat partitions
        # thus, 6/8 will have 2, 18/4 should have 5
        if isinstance(firstPartitionForm, MeterSequence):
            ms = _buildSequence(firstPartitionForm.getLevel(0))
            depthCount += 1
        else:  # can be just a number
            if firstPartitionForm is None:
                firstPartitionForm = self.numerator
            # use a fixed mapping for first divider; may be a good algo solution
            if firstPartitionForm in [1, 2, 4, 8, 16, 32]:
                divFirst = 2
            elif firstPartitionForm in [3]:
                divFirst = 3
            # otherwise, set the first div to the number of beats; in 18/4
            # this should be 6
            else:  # set to numerator
                divFirst = firstPartitionForm

            # use partitions equal, divide by number
            ms = ms.subdividedPartitionsEqual(divFirst)
            depthCount += 1

        # all other partitions are recursive; start first with list of paths
        post: list[tuple[int, ...]] = [(0,)]
        while depthCount < depth:
            # setting divisions to None will get either 2/3 for all components
            ms, post = _subdivideNestedByPaths(ms, post, None)
            depthCount += 1
            # need to detect cases of unequal denominators
            if not normalizeDenominators:
                continue
            while True:
                d = []
                for p in post:
                    den = _getAtPath(ms, p).denominator
                    if den not in d:
                        d.append(den)
                # if we have more than one denominator; we need to normalize
                if len(d) > 1:
                    postNew: list[tuple[int, ...]] = []
                    minD = min(d)
                    for p in post:
                        # if this is a lower denominator (1/4 not 1/8),
                        # process again
                        if _getAtPath(ms, p).denominator == minD:
                            ms, childPaths = _subdivideNestedByPaths(ms, [p], None)
                            postNew += childPaths
                        else:  # keep original if no problem
                            postNew.append(p)
                    post = postNew  # reassigning to original
                else:
                    break

        return ms

    # --------------------------------------------------------------------------
    @property
    def partitionStr(self):
        '''
        Return the number of top-level partitions in this MeterSequence as a string.

        >>> ms = meter.MeterSequence('2/4+2/4')
        >>> ms
        <music21.meter.core.MeterSequence {2/4+2/4}>
        >>> ms.partitionStr
        'Duple'

        >>> ms = meter.MeterSequence('6/4', 6)
        >>> ms
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4+1/4+1/4}>
        >>> ms.partitionStr
        'Sextuple'

        >>> ms = meter.MeterSequence('6/4', 2)
        >>> ms.partitionStr
        'Duple'

        >>> ms = meter.MeterSequence('6/4', 3)
        >>> ms.partitionStr
        'Triple'

        Anything larger than 8 is simply the number followed by '-uple'

        >>> ms = meter.MeterSequence('13/4', 13)
        >>> ms.partitionStr
        '13-uple'

        Single partition:

        >>> ms = meter.MeterSequence('3/4', 1)
        >>> ms.partitionStr
        'Single'
        '''
        count = len(self)
        countName = ('Empty',  # should not happen
                     'Single',
                     'Duple', 'Triple', 'Quadruple', 'Quintuple',
                     'Sextuple', 'Septuple', 'Octuple')

        if count < len(countName):
            return countName[count]
        else:
            return str(count) + '-uple'

    # --------------------------------------------------------------------------
    # properties
    # do not permit setting of numerator/denominator

    @property
    def numerator(self) -> int:
        '''
        Return the numerator of what the MeterSequence adds up to: 3/4+3/8 is 9/8.

        >>> meter.MeterSequence('3/4+3/8').numerator
        9
        '''
        return self._numerator

    @property
    def denominator(self) -> int:
        '''
        Return the denominator of what the MeterSequence adds up to: 3/4+3/8 is 9/8.

        >>> meter.MeterSequence('3/4+3/8').denominator
        8
        '''
        return self._denominator

    @property
    def weight(self) -> float:
        '''
        Return the weight for the MeterSequence: the sum of the weights of each
        object in this MeterSequence.

        By default, all the partitions of a MeterSequence's weights sum to 1.0

        >>> a = meter.MeterSequence('3/4')
        >>> a.weight
        1.0
        >>> a = a.partitioned(3)
        >>> a
        <music21.meter.core.MeterSequence {1/4+1/4+1/4}>
        >>> a.weight
        1.0
        >>> a[0].weight
        0.3333...

        When creating a new MeterSequence from MeterTerminals, the sequence has
        the weight of the sum of those creating it.

        >>> downbeat = meter.MeterTerminal('1/4', 0.5)
        >>> upbeat = meter.MeterTerminal('1/4', 0.25)
        >>> accentSequence = meter.MeterSequence([downbeat, upbeat])
        >>> accentSequence.weight
        0.75
        '''
        # TODO: can this be cached if it's used a lot?
        summation = 0.0
        for obj in self._partition:
            summation += obj.weight  # may be a MeterTerminal or MeterSequence
        return summation

    def withWeight(self, targetWeight: float) -> MeterSequence:
        '''
        Return a new MeterSequence whose weights add up to ``targetWeight``.
        Longer parts get more of it:

        >>> threePlusOne = meter.MeterSequence('4/4').partitioned(['3/4', '1/4'])
        >>> threePlusOne.getLevelWeight()
        [0.75, 0.25]
        >>> threePlusOne.withWeight(2.0).getLevelWeight()
        [1.5, 0.5]

        * New in v11: use instead of ``ms.weight = x``.
        '''
        partition = _applyWeight(
            self._partition, self._numerator, self._denominator, targetWeight
        )
        return self._rebuild(partition)

    def _getFlatList(self):
        '''
        Return a flattened version of this
        MeterSequence as a list of MeterTerminals.

        This return a list and not a new MeterSequence b/c MeterSequence objects
        are generally immutable and thus it does not make sense
        to concatenate them.

        >>> a = meter.MeterSequence('3/4')
        >>> a = a.partitioned(3)
        >>> b = a._getFlatList()
        >>> b
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>]
        >>> len(b)
        3

        >>> a = a.setIndex(1, a[1].subdivide(4))
        >>> len(a)
        3
        >>> a
        <music21.meter.core.MeterSequence {1/4+{1/16+1/16+1/16+1/16}+1/4}>

        >>> b = a._getFlatList()
        >>> len(b)
        6
        >>> b
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/16>,
         <music21.meter.core.MeterTerminal 1/16>,
         <music21.meter.core.MeterTerminal 1/16>,
         <music21.meter.core.MeterTerminal 1/16>,
         <music21.meter.core.MeterTerminal 1/4>]

        >>> a = a.setIndex(1, a[1].setIndex(2, a[1][2].subdivide(4)))
        >>> a
        <music21.meter.core.MeterSequence {1/4+{1/16+1/16+{1/64+1/64+1/64+1/64}+1/16}+1/4}>
        >>> b = a._getFlatList()
        >>> len(b)
        9
        '''
        # Is this the same as getLevelList(0)?
        mtList: list[MeterNode] = []
        for obj in self._partition:  # or for obj in self
            if not isinstance(obj, MeterSequence):
                mtList.append(obj)
            else:  # its a meter sequence
                mtList += obj._getFlatList()
        return mtList

    def flatten(self) -> MeterSequence:
        '''
        Return a new MeterSequence composed of the flattened representation.

        Here a sequence is already flattened:

        >>> ms = meter.MeterSequence('3/4', 3)
        >>> ms
        <music21.meter.core.MeterSequence {1/4+1/4+1/4}>
        >>> b = ms.flatten()
        >>> b
        <music21.meter.core.MeterSequence {1/4+1/4+1/4}>
        >>> len(b)
        3

        Now take a MeterSequence and subdivide the second beat into 4 parts:

        >>> ms = meter.MeterSequence('3/4', 3)
        >>> ms = ms.setIndex(1, ms[1].subdivide(4))
        >>> ms
        <music21.meter.core.MeterSequence {1/4+{1/16+1/16+1/16+1/16}+1/4}>
        >>> b = ms.flatten()
        >>> len(b)
        6
        >>> b
        <music21.meter.core.MeterSequence {1/4+1/16+1/16+1/16+1/16+1/4}>

        >>> ms = ms.setIndex(1, ms[1].setIndex(2, ms[1][2].subdivide(4)))
        >>> ms
        <music21.meter.core.MeterSequence {1/4+{1/16+1/16+{1/64+1/64+1/64+1/64}+1/16}+1/4}>
        >>> b = ms.flatten()
        >>> len(b)
        9
        >>> b
        <music21.meter.core.MeterSequence {1/4+1/16+1/16+1/64+1/64+1/64+1/64+1/16+1/4}>
        '''
        return MeterSequence(self._getFlatList())

    @property
    def flatWeight(self):
        '''
        Return a list of flat weight values
        '''
        post = []
        for mt in self._getFlatList():
            post.append(mt.weight)
        return post

    @property
    def depth(self):
        '''
        Return how many unique levels deep this part is
        '''
        depth = 0  # start with 0, will count this level

        lastMatch = None
        while True:
            test = self.getLevelList(depth)
            if test != lastMatch:
                depth += 1
                lastMatch = test
            else:
                break
        return depth

    def isUniformPartition(self, *, depth=0):
        # noinspection PyShadowingNames
        '''
        Return True if the top-level partitions (if depth=0)
        or a lower-level section has equal durations

        >>> ms = meter.MeterSequence('3/8+2/8+3/4')
        >>> ms.isUniformPartition()
        False
        >>> ms = meter.MeterSequence('4/4')
        >>> ms.isUniformPartition()
        True
        >>> ms = ms.partitioned(4)
        >>> ms.isUniformPartition()
        True
        >>> ms = ms.setIndex(0, ms[0].subdivideByCount(2))
        >>> ms = ms.setIndex(1, ms[1].subdivideByCount(4))
        >>> ms.isUniformPartition()
        True
        >>> ms.isUniformPartition(depth=1)
        False

        >>> ms = meter.MeterSequence('2/4+2/4')
        >>> ms.isUniformPartition()
        True

        >>> ms = meter.MeterSequence('5/8', 5)
        >>> ms.isUniformPartition()
        True
        >>> ms = ms.partitioned(2)
        >>> ms.isUniformPartition()
        False

        * Changed in v7: depth is keyword only.
        '''
        n = []
        d = []
        for ms in self.getLevelList(depth):
            if ms.numerator not in n:
                n.append(ms.numerator)
            if ms.denominator not in d:
                d.append(ms.denominator)
            # as soon as we have more than on entry, we do not have uniform
            if len(n) > 1 or len(d) > 1:
                return False
        return True

    # --------------------------------------------------------------------------
    # alternative representations

    def getLevelList(self, levelCount: int, flat: bool = True) -> list[MeterNode]:
        '''
        Recursive utility function that gets everything at a certain level.

        If flat is True, it guarantees to return a list of MeterTerminals and not
        MeterSequences.  Otherwise, there may be Sequences in there.

        Example: a Sequence representing something in 4/4 divided as
        1 quarter, 2 eighth, 1 quarter, ((2-sixteenths) + 1 eighth).

        >>> b = meter.MeterSequence('4/4', 4)
        >>> b = b.setIndex(1, b[1].subdivide(2))
        >>> b = b.setIndex(3, b[3].subdivide(2))
        >>> b = b.setIndex(3, b[3].setIndex(0, b[3][0].subdivide(2)))
        >>> b
        <music21.meter.core.MeterSequence {1/4+{1/8+1/8}+1/4+{{1/16+1/16}+1/8}}>

        Get the top level of this structure, flattening everything underneath:

        >>> b.getLevelList(0)
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>]

        One level down:

        >>> b.getLevelList(1)
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/8>,
         <music21.meter.core.MeterTerminal 1/8>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/8>,
         <music21.meter.core.MeterTerminal 1/8>]

        Without flattening, first two levels:

        >>> b.getLevelList(0, flat=False)
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterSequence {1/8+1/8}>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterSequence {{1/16+1/16}+1/8}>]

        (Note that levelList 0, flat=False is essentially the same as iterating
        over a MeterSequence)

        >>> list(b)
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterSequence {1/8+1/8}>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterSequence {{1/16+1/16}+1/8}>]

        >>> b.getLevelList(1, flat=False)
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/8>,
         <music21.meter.core.MeterTerminal 1/8>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterSequence {1/16+1/16}>,
         <music21.meter.core.MeterTerminal 1/8>]

        Generally, these level lists will be converted back to MeterSequences:

        >>> meter.MeterSequence(b.getLevelList(0))
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
        >>> meter.MeterSequence(b.getLevelList(1))
        <music21.meter.core.MeterSequence {1/4+1/8+1/8+1/4+1/8+1/8}>
        >>> meter.MeterSequence(b.getLevelList(2))
        <music21.meter.core.MeterSequence {1/4+1/8+1/8+1/4+1/16+1/16+1/8}>
        >>> meter.MeterSequence(b.getLevelList(3))
        <music21.meter.core.MeterSequence {1/4+1/8+1/8+1/4+1/16+1/16+1/8}>

        OMIT_FROM_DOCS

        Each call returns a new list, so changing it is safe:

        >>> b = meter.MeterSequence('3/4', 3)
        >>> o = b.getLevelList(0)
        >>> o.append(meter.core.MeterTerminal('1/8'))
        >>> len(o)
        4
        >>> b.getLevelList(0)
        [<music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>,
         <music21.meter.core.MeterTerminal 1/4>]
        >>> b.getLevelList(0)[0] is o[0]
        True
        '''
        mtList: list[MeterNode] = []
        for partition_i in self._partition:
            if not isinstance(partition_i, MeterSequence):
                mtList.append(partition_i)  # a MeterTerminal
            else:  # it is a MeterSequence
                if levelCount > 0:  # retain this sequence but get lower level
                    # reduce level by 1 when recursing; do not
                    # change levelCount here
                    mtList += partition_i.getLevelList(levelCount - 1, flat)
                else:  # level count is at zero
                    if flat:  # make sequence into a terminal
                        # weight matches that of the sequence it flattens
                        mtList.append(getMeterTerminal(
                            partition_i.numerator,
                            partition_i.denominator,
                            weight=partition_i.weight,
                        ))
                    else:  # it is not a terminal, it is a meter sequence
                        mtList.append(partition_i)

        return mtList

    def getLevel(self, level=0, flat=True):
        '''
        Return a complete MeterSequence with the same numerator/denominator
        relationship but that represents any partitions found at the requested
        level. A sort of flatness with variable depth.

        >>> b = meter.MeterSequence('4/4', 4)
        >>> b = b.setIndex(1, b[1].subdivide(2))
        >>> b = b.setIndex(3, b[3].subdivide(2))
        >>> b = b.setIndex(3, b[3].setIndex(0, b[3][0].subdivide(2)))
        >>> b
        <music21.meter.core.MeterSequence {1/4+{1/8+1/8}+1/4+{{1/16+1/16}+1/8}}>
        >>> b.getLevel(0)
        <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
        >>> b.getLevel(1)
        <music21.meter.core.MeterSequence {1/4+1/8+1/8+1/4+1/8+1/8}>
        >>> b.getLevel(2)
        <music21.meter.core.MeterSequence {1/4+1/8+1/8+1/4+1/16+1/16+1/8}>
        '''
        return MeterSequence(self.getLevelList(level, flat))

    def getLevelSpan(self, level=0):
        '''
        For a given level, return the time span of each terminal or sequence

        >>> b = meter.MeterSequence('4/4', 4)
        >>> b = b.setIndex(1, b[1].subdivide(2))
        >>> b = b.setIndex(3, b[3].subdivide(2))
        >>> b = b.setIndex(3, b[3].setIndex(0, b[3][0].subdivide(2)))
        >>> b
        <music21.meter.core.MeterSequence {1/4+{1/8+1/8}+1/4+{{1/16+1/16}+1/8}}>
        >>> b.getLevelSpan(0)
        [(0.0, 1.0), (1.0, 2.0), (2.0, 3.0), (3.0, 4.0)]
        >>> b.getLevelSpan(1)
        [(0.0, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 3.0), (3.0, 3.5), (3.5, 4.0)]
        >>> b.getLevelSpan(2)
        [(0.0, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 3.0), (3.0, 3.25), (3.25, 3.5), (3.5, 4.0)]
        '''
        ms = self.getLevelList(level, flat=True)
        mapping = []
        pos = 0.0

        for i in range(len(ms)):
            start = pos
            end = opFrac(pos + ms[i].duration.quarterLength)
            mapping.append((start, end))
            pos = end
        return mapping

    def getLevelWeight(self, level=0):
        '''
        The weightList is an array of weights found in the components.
        The MeterSequence has a ._weight attribute, but it is not used here

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a.getLevelWeight()
        [0.25, 0.25, 0.25, 0.25]

        >>> b = meter.MeterSequence('4/4', 4)
        >>> b.getLevelWeight(0)
        [0.25, 0.25, 0.25, 0.25]

        >>> b = b.setIndex(1, b[1].subdivide(2))
        >>> b = b.setIndex(3, b[3].subdivide(2))
        >>> b.getLevelWeight(0)
        [0.25, 0.25, 0.25, 0.25]

        >>> b = b.setIndex(3, b[3].setIndex(0, b[3][0].subdivide(2)))
        >>> b
        <music21.meter.core.MeterSequence {1/4+{1/8+1/8}+1/4+{{1/16+1/16}+1/8}}>
        >>> b.getLevelWeight(0)
        [0.25, 0.25, 0.25, 0.25]
        >>> b.getLevelWeight(1)
        [0.25, 0.125, 0.125, 0.25, 0.125, 0.125]
        >>> b.getLevelWeight(2)
        [0.25, 0.125, 0.125, 0.25, 0.0625, 0.0625, 0.125]
        '''
        post = []
        for mt in self.getLevelList(level):
            post.append(mt.weight)
        return post

    def withLevelWeight(self, weightList, level=0) -> MeterSequence:
        '''
        The `weightList` is an array of weights to be applied to a
        single level of the MeterSequence.  Returns a new MeterSequence.

        >>> a = meter.MeterSequence('4/4', 4)
        >>> a = a.withLevelWeight([1.0, 2.0, 3.0, 4.0])
        >>> a.getLevelWeight()
        [1.0, 2.0, 3.0, 4.0]

        >>> b = meter.MeterSequence('4/4', 4)
        >>> b = b.withLevelWeight([2.0, 3.0])
        >>> b.getLevelWeight(0)
        [2.0, 3.0, 2.0, 3.0]

        >>> b = b.setIndex(1, b[1].subdivide(2))
        >>> b = b.setIndex(3, b[3].subdivide(2))
        >>> b.getLevelWeight(0)
        [2.0, 3.0, 2.0, 3.0]

        >>> b = b.setIndex(3, b[3].setIndex(0, b[3][0].subdivide(2)))
        >>> b
        <music21.meter.core.MeterSequence {1/4+{1/8+1/8}+1/4+{{1/16+1/16}+1/8}}>
        >>> b.getLevelWeight(0)
        [2.0, 3.0, 2.0, 3.0]
        >>> b.getLevelWeight(1)
        [2.0, 1.5, 1.5, 2.0, 1.5, 1.5]
        >>> b.getLevelWeight(2)
        [2.0, 1.5, 1.5, 2.0, 0.75, 0.75, 1.5]

        * New in v11: replaces `setLevelWeight()`, which changed the sequence in place.
        '''
        new, unused_idx = self._withLevelWeights(weightList, level, 0)
        return new

    def _withLevelWeights(self, weightList, level, startIndex=0) -> tuple[MeterSequence, int]:
        '''
        Set the weights at `level` from `weightList`, repeating it as needed, going
        through the same places in the same order as :meth:`getLevelList`.  Returns
        the new MeterSequence and how far through `weightList` it got.
        '''
        idx = startIndex
        newPartition = list(self._partition)
        for i, partition_i in enumerate(self._partition):
            if not isinstance(partition_i, MeterSequence):
                newWeight = weightList[idx % len(weightList)]
                newPartition[i] = getMeterTerminal(
                    partition_i.numerator, partition_i.denominator, weight=newWeight)
                idx += 1
            elif level > 0:
                child, idx = partition_i._withLevelWeights(weightList, level - 1, idx)
                newPartition[i] = child
            else:
                # getLevelList treats this whole sequence as one temporary terminal,
                # so there is nowhere to keep a weight, but it still uses one up.
                idx += 1
        return self._rebuild(newPartition), idx

    # --------------------------------------------------------------------------
    # given a quarter note position, return the active index

    def offsetToIndex(self, qLenPos, includeCoincidentBoundaries=False) -> int:
        '''
        Given an offset in quarterLengths (0.0 through self.duration.quarterLength), return
        the index of the active MeterTerminal or MeterSequence

        >>> a = meter.MeterSequence('4/4')
        >>> a.offsetToIndex(0.5)
        0
        >>> a.offsetToIndex(3.5)
        0
        >>> a = a.partitioned(4)
        >>> a.offsetToIndex(0.5)
        0
        >>> a.offsetToIndex(3.5)
        3

        >>> a = a.partitioned([1, 2, 1])
        >>> len(a)
        3
        >>> a.offsetToIndex(2.9)
        1
        >>> a[a.offsetToIndex(2.9)]
        <music21.meter.core.MeterTerminal 2/4>

        >>> a = meter.MeterSequence('4/4')
        >>> a.offsetToIndex(5.0)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: cannot access from qLenPos 5.0
            where total duration is 4.0

        Negative numbers also raise an exception:

        >>> a.offsetToIndex(-0.5)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: cannot access from qLenPos -0.5
            where total duration is 4.0
        '''
        if qLenPos >= self.duration.quarterLength or qLenPos < 0:
            raise MeterException(
                f'cannot access from qLenPos {qLenPos} '
                f'where total duration is {self.duration.quarterLength}'
            )

        qPos: OffsetQL = 0.0
        match = -1  # no match -- will not happen.
        for i in range(len(self)):
            start = qPos
            end = opFrac(qPos + self[i].duration.quarterLength)
            # if adjoining ends are permitted, first match is found
            if includeCoincidentBoundaries:
                if start <= qLenPos <= end:
                    match = i
                    break
            else:
                # note that this is <=, meaning that the first boundary
                # is coincident.
                if start <= qLenPos < end:
                    match = i
                    break
            qPos = opFrac(qPos + self[i].duration.quarterLength)
        return match

    def offsetToAddress(self, qLenPos, includeCoincidentBoundaries=False):
        '''
        Give a list of values that show all indices necessary to access
        the exact terminal at a given qLenPos.

        The len of the returned list also provides the depth at the specified qLen.

        >>> a = meter.MeterSequence('3/4', 3)
        >>> a = a.setIndex(1, a[1].subdivide(4))
        >>> a
        <music21.meter.core.MeterSequence {1/4+{1/16+1/16+1/16+1/16}+1/4}>
        >>> len(a)
        3
        >>> a.offsetToAddress(0.5)
        [0]
        >>> a[0]
        <music21.meter.core.MeterTerminal 1/4>
        >>> a.offsetToAddress(1.0)
        [1, 0]
        >>> a.offsetToAddress(1.5)
        [1, 2]
        >>> a[1][2]
        <music21.meter.core.MeterTerminal 1/16>
        >>> a.offsetToAddress(1.99)
        [1, 3]
        >>> a.offsetToAddress(2.5)
        [2]
        '''
        if qLenPos >= self.duration.quarterLength or qLenPos < 0:
            raise MeterException(f'cannot access from qLenPos {qLenPos}')

        start = 0
        qPos = 0
        match = []
        i = None
        for i in range(len(self)):
            start = qPos
            end = opFrac(qPos + self[i].duration.quarterLength)
            # if adjoining ends are permitted, first match is found
            if includeCoincidentBoundaries:
                if start <= qLenPos <= end:
                    match.append(i)
                    break
            else:
                if start <= qLenPos < end:
                    match.append(i)
                    break
            qPos = opFrac(qPos + self[i].duration.quarterLength)

        if i is not None and isinstance(self[i], MeterSequence):  # recurse
            # qLenPosition needs to be relative to this subdivision
            # start is our current position that this subdivision
            # starts at
            qLenPosShift = opFrac(qLenPos - start)
            match += self[i].offsetToAddress(qLenPosShift,
                                             includeCoincidentBoundaries)

        return match

    def offsetToSpan(self, qLenPos, permitMeterModulus=False):
        '''
        Given a qLenPos, return the span of the active region.
        Only applies to the top most level of partitions

        If `permitMeterModulus` is True, quarter length positions
        greater than the duration of the Meter will be accepted
        as the modulus of the total meter duration.

        >>> a = meter.MeterSequence('3/4', 3)
        >>> a.offsetToSpan(0.5)
        (0, 1.0)
        >>> a.offsetToSpan(1.5)
        (1.0, 2.0)

        This is the same as 1.5:

        >>> a.offsetToSpan(4.5, permitMeterModulus=True)
        (1.0, 2.0)

        Make sure it works for tuplets even with so-so rounding:

        >>> a.offsetToSpan(4.33333336, permitMeterModulus=True)
        (1.0, 2.0)
        '''
        qLenPos = opFrac(qLenPos)
        if qLenPos >= self.duration.quarterLength or qLenPos < 0:
            if not permitMeterModulus:
                # environLocal.printDebug(['exceeding range:', self,
                #   'self.duration', self.duration])
                raise MeterException(
                    f'cannot access qLenPos {qLenPos} when total duration is '
                    f'{self.duration.quarterLength} and ts is {self}'
                )

            # environLocal.printDebug(['offsetToSpan', 'got qLenPos old', qLenPos])
            qLenPos = qLenPos % self.duration.quarterLength
            # environLocal.printDebug(['offsetToSpan', 'got qLenPos old', qLenPos])

        iMatch = self.offsetToIndex(qLenPos)
        pos = 0
        start = None
        end = None
        for i in range(len(self)):
            # print(i, iMatch, self[i])
            if i == iMatch:
                start = pos
                end = opFrac(pos + self[i].duration.quarterLength)
            else:
                pos = opFrac(pos + self[i].duration.quarterLength)
        # environLocal.printDebug(['start, end', start, end])
        return start, end

    def offsetToWeight(self, qLenPos):
        '''
        Given a lenPos, return the weight of the active region.
        Only applies to the top-most level of partitions

        >>> a = meter.MeterSequence('3/4', 3)
        >>> a.offsetToWeight(0.0)
        Fraction(1, 3)
        >>> a.offsetToWeight(1.5)
        Fraction(1, 3)
        '''
        # Not sure what this does!
        qLenPos = opFrac(qLenPos)
        if qLenPos >= self.duration.quarterLength or qLenPos < 0:
            raise MeterException(
                f'cannot access qLenPos {qLenPos} when total duration is '
                f'{self.duration.quarterLength} and ts is {self}'
            )
        iMatch = self.offsetToIndex(qLenPos)
        return opFrac(self[iMatch].weight)

    def offsetToDepth(self, qLenPos: OffsetQLIn, align: str = 'quantize', index: int|None = None):
        '''
        Given a qLenPos, return the maximum available depth at this position.  Align can be
        start, quantize, or end.

        >>> b = meter.MeterSequence('4/4', 4)
        >>> b = b.setIndex(1, b[1].subdivide(2))
        >>> b = b.setIndex(3, b[3].subdivide(2))
        >>> b = b.setIndex(3, b[3].setIndex(0, b[3][0].subdivide(2)))
        >>> b
        <music21.meter.core.MeterSequence {1/4+{1/8+1/8}+1/4+{{1/16+1/16}+1/8}}>
        >>> b.offsetToDepth(0)
        3
        >>> b.offsetToDepth(0.25)  # quantizing active by default
        3
        >>> b.offsetToDepth(1)
        3
        >>> b.offsetToDepth(1.5)
        2

        >>> b.offsetToDepth(-1)
        Traceback (most recent call last):
        music21.exceptions21.MeterException: cannot access from qLenPos -1.0

        * Changed in v7: `index` can be provided, if known, for a long
          `MeterSequence` to improve performance.
        '''
        # TODO: Change the aligns to be StrEnums.
        qLenPos = opFrac(qLenPos)
        if qLenPos >= self.duration.quarterLength or qLenPos < 0:
            raise MeterException(f'cannot access from qLenPos {qLenPos}')

        srcMatch = ''

        # need to quantize by lowest level
        mapMin = self.getLevelSpan(self.depth - 1)
        msMin = self.getLevel(self.depth - 1)
        if index is None:
            index = msMin.offsetToIndex(qLenPos)
        qStart, unused_qEnd = mapMin[index]
        if align == 'quantize':
            posMatch = opFrac(qStart)
        else:
            posMatch = qLenPos

        score = 0
        for level in range(self.depth):
            mapping = self.getLevelSpan(level)  # get mapping for each level
            for start, end in mapping:
                if align in ('start', 'quantize'):
                    srcMatch = start
                elif align == 'end':
                    srcMatch = end
                if srcMatch == posMatch:
                    score += 1

        return score

    partition = _removedInPlaceMethod('partition', 'partitioned')
    partitionByCount = _removedInPlaceMethod('partitionByCount', 'partitionedByCount')
    partitionByList = _removedInPlaceMethod('partitionByList', 'partitionedByList')
    partitionByOtherMeterSequence = _removedInPlaceMethod(
        'partitionByOtherMeterSequence', 'partitionedByOtherMeterSequence')
    subdividePartitionsEqual = _removedInPlaceMethod(
        'subdividePartitionsEqual', 'subdividedPartitionsEqual')
    subdivideNestedHierarchy = _removedInPlaceMethod(
        'subdivideNestedHierarchy', 'subdividedNestedHierarchy')
    setLevelWeight = _removedInPlaceMethod('setLevelWeight', 'withLevelWeight')


# -----------------------------------------------------------------------------
# functions that build MeterSequences

@lru_cache(4096)
def makeSequence(
    numerator: int,
    denominator: int,
    partition: tuple,
    *,
    parenthesis: bool = False,
    summedNumerator: bool = False,
) -> MeterSequence:
    '''
    Return a MeterSequence from parts already worked out, reusing the one from an
    earlier call if there is one.  The 4096 most recently used are kept.  Nothing
    checks that `partition` adds up to `numerator` over `denominator`, so this is
    faster than :func:`getMeterSequence`:

    >>> quarter = meter.core.getMeterTerminal(1, 4)
    >>> fourBeats = meter.core.makeSequence(4, 4, (quarter, quarter, quarter, quarter))
    >>> fourBeats
    <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
    '''
    ms = MeterSequence.__new__(MeterSequence)
    object.__setattr__(ms, '_numerator', numerator)
    object.__setattr__(ms, '_denominator', denominator)
    object.__setattr__(ms, '_partition', partition)
    object.__setattr__(ms, 'parenthesis', parenthesis)
    object.__setattr__(ms, 'summedNumerator', summedNumerator)
    return ms


def getMeterSequence(
    value: str | MeterTerminal | Sequence[MeterTerminal] | Sequence[str] | None = None,
    partitionRequest: t.Any | None = None,
) -> MeterSequence:
    '''
    Return a :class:`MeterSequence` made from the same arguments its constructor
    takes, reusing the one from an earlier call if there is one.

    >>> fourBeats = meter.core.getMeterSequence('4/4', 4)
    >>> fourBeats
    <music21.meter.core.MeterSequence {1/4+1/4+1/4+1/4}>
    >>> meter.core.getMeterSequence('4/4', 4) is fourBeats
    True

    Sequences cannot change, so every plain 4/4 TimeSignature can share them:

    >>> meter.TimeSignature('4/4').beatSequence is meter.TimeSignature('4/4').beatSequence
    True
    '''
    built = MeterSequence(value, partitionRequest)
    return makeSequence(
        built._numerator, built._denominator, built._partition,
        parenthesis=built.parenthesis, summedNumerator=built.summedNumerator)


def _coerceTerminal(value: MeterNode | str) -> MeterNode:
    '''
    Turn a string into its MeterTerminal.  A MeterTerminal or MeterSequence comes
    back as it is.

    >>> meter.core._coerceTerminal('3/8')
    <music21.meter.core.MeterTerminal 3/8>
    '''
    # NOTE: this is a performance critical helper
    if isinstance(value, MeterNode):  # MeterTerminal or MeterSequence
        return value
    # assume it is a string
    values = tools.slashToTuple(value)
    return getMeterTerminal(values.numerator, values.denominator)


def _ratioFromPartition(partition) -> tuple[int, int]:
    '''
    Add up the parts of a partition, returning (numerator, denominator).  The answer
    is not reduced:

    >>> threeEighths = meter.MeterTerminal('3/8')
    >>> oneEighth = meter.MeterTerminal('1/8')
    >>> meter.core._ratioFromPartition([threeEighths, oneEighth])
    (4, 8)
    '''
    return tools.fractionSum(tuple((mt.numerator, mt.denominator) for mt in partition))


def _applyWeight(partition, numerator: int, denominator: int, targetWeight: float) -> list:
    '''
    Return a new partition list whose weights add up to `targetWeight`, with longer
    parts getting more of it.  Nested sequences are weighted the same way.

    >>> parts = [meter.MeterTerminal('3/4'), meter.MeterTerminal('1/4')]
    >>> weighted = meter.core._applyWeight(parts, 4, 4, 1.0)
    >>> [part.weight for part in weighted]
    [0.75, 0.25]
    '''
    totalRatio = numerator / denominator
    out: list[MeterNode] = []
    for mt in partition:
        partRatio = mt.numerator / mt.denominator
        newWeight = targetWeight * (partRatio / totalRatio)
        if isinstance(mt, MeterSequence):
            out.append(mt.withWeight(newWeight))
        else:
            out.append(getMeterTerminal(mt.numerator, mt.denominator, weight=newWeight))
    return out


def _loadData(
    value: str | MeterTerminal | Sequence[MeterTerminal] | Sequence[str] | None = None,
    *,
    autoWeight: bool = False,
    targetWeight: float | None = None,
) -> tuple[int, int, list, bool]:
    '''
    Work out what a MeterSequence needs from a value, returning
    ``(numerator, denominator, partitionList, summedNumerator)``.

    >>> meter.core._loadData('3/8+2/8')
    (5, 8, [<music21.meter.core.MeterTerminal 3/8>,
            <music21.meter.core.MeterTerminal 2/8>], False)

    If `autoWeight` is True and `targetWeight` is given, the weights of the parts
    are set to add up to `targetWeight`.
    '''
    # NOTE: this is a performance critical helper
    if not autoWeight:
        targetWeight = None

    if value is None:
        value = '1/1'

    summedNumerator = False
    partition: list[MeterNode] = []

    if isinstance(value, str):
        ratioList, summedNumerator = tools.slashMixedToFraction(value)
        for n, d in ratioList:
            partition.append(getMeterTerminal(n, d))
        numerator, denominator = _ratioFromPartition(partition)
        if targetWeight is not None:
            partition = _applyWeight(partition, numerator, denominator, targetWeight)

    elif isinstance(value, MeterNode):  # a MeterTerminal or MeterSequence
        if targetWeight is not None:
            if isinstance(value, MeterSequence):
                value = value.withWeight(targetWeight)
            else:
                # a terminal is immutable: swap in a re-weighted cached one
                value = getMeterTerminal(value.numerator, value.denominator,
                                         weight=targetWeight)
        partition.append(value)
        numerator, denominator = _ratioFromPartition(partition)

    elif common.isIterable(value):  # a list of Terminals or Sequences
        for obj in value:
            partition.append(_coerceTerminal(obj))
        numerator, denominator = _ratioFromPartition(partition)
        if targetWeight is not None:
            partition = _applyWeight(partition, numerator, denominator, targetWeight)
    else:
        raise MeterException(f'cannot create a MeterSequence with a {value!r}')

    return numerator, denominator, partition, summedNumerator


def _buildSequence(
    value=None,
    partitionRequest=None,
    *,
    autoWeight: bool = False,
    targetWeight: float | None = None,
) -> MeterSequence:
    '''
    Like :func:`getMeterSequence`, but can also set the weights: see
    :func:`_loadData` for `autoWeight` and `targetWeight`.

    >>> halves = meter.core._buildSequence('4/4', 2, autoWeight=True, targetWeight=2.0)
    >>> halves
    <music21.meter.core.MeterSequence {1/2+1/2}>
    >>> halves.getLevelWeight()
    [1.0, 1.0]
    '''
    numerator, denominator, partition, summedNumerator = _loadData(
        value, autoWeight=autoWeight, targetWeight=targetWeight)
    ms = makeSequence(numerator, denominator, tuple(partition),
                       summedNumerator=summedNumerator)
    if partitionRequest is not None:
        ms = ms.partitioned(partitionRequest)
    return ms


def _getAtPath(root: MeterSequence, path: tuple[int, ...]) -> MeterNode:
    '''
    Follow `path`, a tuple of indices, down from `root`: `(1, 0)` means `root[1][0]`.

    >>> ms = meter.MeterSequence('2/4', 2).subdividedPartitionsEqual(2)
    >>> ms
    <music21.meter.core.MeterSequence {{1/8+1/8}+{1/8+1/8}}>
    >>> meter.core._getAtPath(ms, (1, 0))
    <music21.meter.core.MeterTerminal 1/8>
    '''
    node: MeterNode = root
    for i in path:
        node = t.cast('MeterSequence', node)[i]
    return node


def _replaceAtPaths(
    root: MeterSequence,
    replacements: dict[tuple[int, ...], MeterNode],
) -> MeterSequence:
    '''
    Return a new `root` with the node at each path in `replacements` (see
    :func:`_getAtPath`) swapped for its value.  No path may lie inside another.

    >>> ms = meter.MeterSequence('2/4', 2).subdividedPartitionsEqual(2)
    >>> ms
    <music21.meter.core.MeterSequence {{1/8+1/8}+{1/8+1/8}}>
    >>> sixteenths = meter.MeterSequence('1/8').withWeight(0.25).subdivide(2)
    >>> sixteenths
    <music21.meter.core.MeterSequence {1/16+1/16}>
    >>> meter.core._replaceAtPaths(ms, {(0, 1): sixteenths, (1, 0): sixteenths})
    <music21.meter.core.MeterSequence {{1/8+{1/16+1/16}}+{{1/16+1/16}+1/8}}>

    This is a private function because it does not check that the replacements
    are in the original MeterSequence or that they are equivalent durations
    as the original subsequence they will replace.
    '''
    ancestors: set[tuple[int, ...]] = set()
    for path in replacements:
        for depth in range(len(path)):
            ancestors.add(path[:depth])
    return t.cast(
        'MeterSequence',
        _rebuildWithReplacements(root, replacements, ancestors, ()),
    )


def _rebuildWithReplacements(
    node: MeterNode,
    replacements: dict[tuple[int, ...], MeterNode],
    ancestors: set[tuple[int, ...]],
    currentPath: tuple[int, ...],
) -> MeterNode:
    '''
    Recursive step of :func:`_replaceAtPaths`: return `node`, which sits at
    `currentPath`, replaced if it is a target, rebuilt if it is in `ancestors`
    (holds a target), otherwise unchanged.

    >>> ms = meter.MeterSequence('2/4', 2).subdividedPartitionsEqual(2)
    >>> ms
    <music21.meter.core.MeterSequence {{1/8+1/8}+{1/8+1/8}}>

    >>> sixteenths = meter.MeterSequence('1/8').withWeight(0.25).subdivide(2)
    >>> sixteenths
    <music21.meter.core.MeterSequence {1/16+1/16}>

    We will replace the first 1/8 of the second quarter with 1/16+1/16. The
    path to that eighth note is `(1, 0)`.

    The left half of `ms`, path `(0,)` is not an ancestor of `(1, 0)` (i.e., `(1,)`),
    so the original `ms[0]` is returned and no further searches take place:

    >>> left = meter.core._rebuildWithReplacements(ms[0], {(1, 0): sixteenths}, {(1,)}, (0,))
    >>> left
    <music21.meter.core.MeterSequence {1/8+1/8}>
    >>> left is ms[0]
    True

    The right half or second part of `ms`, `{1/8+1/8}`, is in `ancestors` as `(1,)`
    and once it is the currentPath will be searched lower down to `(1, 0)` and
    replaced in a new MeterSequence:

    >>> meter.core._rebuildWithReplacements(ms[1], {(1, 0): sixteenths}, {(1,)}, (1,))
    <music21.meter.core.MeterSequence {{1/16+1/16}+1/8}>

    Note that this routine requires both the inner MeterNode/MeterSequence and the
    path to it to be passed in; hence why it's a private function. There are no
    checks to ensure that the path is correct or that the new Sequence has the
    same implied duration as the original.
    '''
    if currentPath in replacements:
        return replacements[currentPath]
    if currentPath not in ancestors:
        return node
    # at this point, if the ancestors set has been built properly
    # then node is definitely a MeterSequence
    sequence = t.cast('MeterSequence', node)
    newPartition = [
        _rebuildWithReplacements(child, replacements, ancestors, currentPath + (i,))
        for i, child in enumerate(sequence)
    ]
    return sequence._rebuild(newPartition)


def _subdivideNestedByPaths(
    root: MeterSequence,
    paths: list[tuple[int, ...]],
    divisions,
) -> tuple[MeterSequence, list[tuple[int, ...]]]:
    '''
    Call :meth:`MeterSequence.subdividedPartitionsEqual` on each MeterSequence at
    `paths`.  Returns the new root and the paths to what is now inside them, ready
    to pass back in to go one level deeper.  No path may lie inside another.

    >>> root = meter.MeterSequence('4/4').partitioned(1).subdividedPartitionsEqual(2)
    >>> root
    <music21.meter.core.MeterSequence {{1/2+1/2}}>
    >>> meter.core._subdivideNestedByPaths(root, [(0,)], 2)
    (<music21.meter.core.MeterSequence {{{1/4+1/4}+{1/4+1/4}}}>, [(0, 0), (0, 1)])
    '''
    replacements: dict[tuple[int, ...], MeterNode] = {}
    newPaths: list[tuple[int, ...]] = []
    for p in paths:
        node = t.cast('MeterSequence', _getAtPath(root, p))
        newNode = node.subdividedPartitionsEqual(divisions)
        replacements[p] = newNode
        for j in range(len(newNode)):
            newPaths.append(p + (j,))
    return _replaceAtPaths(root, replacements), newPaths


if __name__ == '__main__':
    import music21
    music21.mainTest()
