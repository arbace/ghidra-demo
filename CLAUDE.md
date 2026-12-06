# CLAUDE.md

Guidance for Claude Code working in this repository.

## What this is

Ghidra 12.2 translated to Go by Arbace (https://github.com/arbace/arbace) and judged against the JDK's runs, byte for byte
(README.md). Two rules hold everything else:

- **The subject is pinned and never edited.** Ghidra is fetched by its pin (`pin/ghidra.edn`, `bin/fetch-ghidra`) into the
  store. No Ghidra source is committed, forked or patched. A change Ghidra seems to need is either a launcher or export of
  the demo's own (Ghidra's public API only), or an Arbace gap. Library patches (`patches/`) are the exception: each carries
  its reason and a decision.
- **Only general machinery goes into Arbace.** A change enters Arbace only if it would serve another large Java program
  unchanged, tested by Arbace's own fixtures. Ghidra's specifics (plans, roots, launchers, references, judges) stay here.

## How it fits

- **Milestones** G1-G5, each a Ghidra program Arbace builds (`plan/G*.md`; the overview `plan/STATUS.md`). A plan names
  the program as Arbace's `program.edn` additions (`plan/*.edn`), the JDK reference to record, Arbace's work items, and the
  judge.
- **References** (`ref/`): the JDK's runs, recorded by the oracle tier's scripts `bin/ref-gN` on jdk26u's build, by hand.
  Each reference has controls: a second run, another path, crossed pairs, and for G4 and G5 the knob runs.
- **Results** (`results/`): the Go build's runs, written by the drivers (`bin/run-gN`, `bin/test-gN`, `bin/antlr-g1`,
  `bin/read-g1`) in the references' shape. A record names the Arbace commit that made it.
- **Judges** (each driver's `judge` step) compare results with references. Every judge has **negative controls**: a
  tampered row, crossed pairs, a mutant. They must fail, and a control that passes fails the judge.
- **Every non-pass is in a recorded class**, with its reason (`test/gN/divergences.edn`, or the class in the plan and the
  judge, as GJ1 and GJ2). A class is added only after the difference is shown not to be a translation fault. A record whose
  check is not run says so; it never claims a pass.

## The store

`ARBACE_GHIDRA_STORE` (resolved in `bin/lib/store.bash`; by default Arbace's `.tmp/ghidra`): `src/` the pinned tree,
`deps/` the artifacts, `work/` each run's work directory, `demo/` `bin/demo`'s marks and logs. Never committed. `ARBACE`
names Arbace's checkout (default: an Arbace checkout above this clone, else `../arbace`), and `JDK` names jdk26u's tree. No
script hard-codes a host path.

## Commands

- `bin/demo check` (`make check`): every judge over the committed records, with its controls. Light; run it after any
  change to a judge, a record or `bin/lib/`.
- `bin/demo fetch | arbace | g1 … g5 | all | status`: Level 2's steps (README.md), resumable. The builds are heavy (one
  whole-program j2g, 25-36 GiB, 1-3 h each): run them only when asked.
- `bin/ref-gN STEP...`: the JDK references, the oracle tier, by hand only.
- Each script's header lists its steps and environment; `make help` lists the targets.

## House rules (from Arbace's)

- Scratch goes in `.tmp/` (gitignored), never `/tmp`. Set `TMPDIR` there; `bin/lib/store.bash` sets it to the store's
  `tmp/` when unset.
- Records are reproducible: each is written by a script from pinned inputs, names its inputs and the commit that made it,
  and is rewritten only by that script, never by hand. A record transcribed from a run's log says so in its header.
- Data files target the Clojure reader (`read`), not strict EDN.
- The plans and `plan/STATUS.md` say where things stand. Correct a plan with a new dated note; don't rewrite the history
  of a decision.
- `LICENSE.md` holds every license; extend it when vendoring or patching from a new source.
