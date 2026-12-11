---
name: issue-2010-accidental-always-real
description: Decision for GitHub #2010 — Pitch.accidental will always be a real Accidental, created eagerly; no lazy creation on first read
metadata:
  type: project
---

Decided by Myke 2026-10-07 for GitHub issue #2010 (pitches always have accidentals):
`Pitch.accidental` will always hold a real Accidental object, made with the Pitch.
Unaltered notes get a natural.  The lazy variant (keep `_accidental` None and make the
natural on first `.accidental` read, like `.microtone`) was proposed on the issue and rejected.

**Why:** the point of #2010 is to make programming against Pitch simpler and less
error-prone; lazy creation only moves the complicated part onto Myke's plate.

**How to apply:** don't propose or build lazy/on-demand accidentals.  The speedups that
pay for the eager natural landed first (#2065, #2070-#2072, #2075, #2077); flip the
default in its own PR.  Related: #2063 (Accidental `_client` never set), out of scope.
