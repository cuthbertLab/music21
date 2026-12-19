---
name: no-octave-only-pitch-shortcut
description: Never build a Pitch from an octave alone (Pitch(octave=4)), relying on the default step; Pitch(step='C', octave=4) is fine where it is faster
metadata:
  type: feedback
---

Never create a Pitch with an octave but no step or name (e.g. `Pitch(octave=4)`, relying
on a new Pitch's default step C), and don't optimize code paths for that case.  Naming
both, `Pitch(step='C', octave=4)`, is fine where it measurably beats parsing `'C4'`.

**Why:** Myke, 2026-10-07: "giving an octave but no pitch. that's absurd" and "If saying
step='C', octave='4' saves __init__ speed, by all means do it -- but don't ever just call
octave='4'".  An agent had used `Pitch(octave=4)` in `Note.__init__` to skip parsing the
default 'C4' (about 80 ns cheaper than going through the step setter).

**How to apply:** measure before choosing between `Pitch('C4')` and
`Pitch(step='C', octave=4)` (with a name cache the parse wins: 221 vs 289 ns; without it,
step/octave wins: ~540 vs 289 ns); never leave the step implicit.
