---
name: scale-immutability-direction
description: Myke's direction for scales — make Node/Edge, then IntervalNetwork, then AbstractScale immutable, in its own PR; concrete scales stay mutable
metadata:
  type: project
---

Direction set by Myke 2026-10-07 (during the Accidental-creation speedup for #2010):
work toward immutability bottom-up.  First `intervalNetwork` Node and Edge objects become
immutable (and so reusable), then IntervalNetworks, then AbstractScales.  Concrete scales
stay mutable.  AbstractScale and IntervalNetwork should probably merge into one idea.

Sharing abstract scales among concrete scales for speed was rejected 2026-10-08; what Myke
wanted was fewer `MajorScale(...)`/`Key(...)`/`getScale()` calls.

**Why:** Myke wants immutability designed in deliberately, not introduced as a side effect
of a speed change.

**How to apply:** don't make Node/Edge/network/abstract-scale objects immutable inside
unrelated PRs; propose it as the separate refactor.  Related: [[issue-2010-accidental-always-real]].
