# arbace-ghidra

Ghidra as the subject of a verifiable Java → Go transpilation through Arbace.

- **Subject:** Ghidra 12.2, tag `Ghidra_12.2_build`, commit `8ca9077040cc43cd790babcfccf19475622a3e9a`, Apache License 2.0.
  Ghidra is pinned and fetched, never forked or edited: no Ghidra source is committed here.
- **This repository holds** everything specific to Ghidra: the pin and fetch, the build plan of Ghidra's modules, the launcher and
  export glue, any program variants (each with its reason; target: none through G3), the recorded JDK references, Arbace's results
  and the check driver with its negative controls.
- **Arbace holds** only general machinery for large Java programs, tested by Arbace's own fixtures. Rule: a change goes into Arbace
  only if it would serve another large Java program unchanged.
- **Results** are reported here, not in Arbace's REAP matrix or crops score.

The plan (milestones G0-G5) and the survey behind it: Arbace's `.tmp/plans/GHIDRA-CASE-STUDY.md` (2026-11-10).
