# A familiar interface to the demo, nothing more: each target runs a script of bin/, which holds the logic (as Arbace's
# Makefile does). `make help` lists them; `make check-makefile` checks that every script a target runs exists.

.PHONY: help check judge fetch arbace demo g1 g2 g3 g4 g5 status pitch check-makefile

help: ## this list
	@grep -E '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/' | expand -t 18

check: check-makefile ## Level 1: every judge over the committed records, with its controls, and the summary table (light)
	bin/demo check

judge: ## the milestones' judges alone, each run directly (light; G4's and G5's say "not yet" until judged)
	bin/run-g1 judge
	bin/antlr-g1 judge
	bin/test-g1 judge
	bin/test-g2 judge
	bin/run-g3 judge-record
	-bin/run-g4 judge
	-bin/run-g5 judge

fetch: ## the pinned inputs into the store, every byte checked (Ghidra 12.2, the Maven artifacts; network)
	bin/demo fetch

arbace: ## Arbace's stage 0, program base and javac's tool (ARBACE=...; heavy)
	bin/demo arbace

demo: ## Level 2, the whole reproduction: fetch, arbace, g1 ... g5, then check (heavy, resumable)
	bin/demo all

g1: ## G1: SleighCompile, ANTLR's tool, the tests and the read (heavy, resumable)
	bin/demo g1
g2: ## G2: DB's and Generic's tests (heavy, resumable)
	bin/demo g2
g3: ## G3: the disassembler and p-code over 88 objects (heavy, resumable)
	bin/demo g3
g4: ## G4: the headless analyzer over 6 ELFs (heavy, resumable)
	bin/demo g4
g5: ## G5: the decompiler over the same ELFs (heavy, resumable)
	bin/demo g5

status: ## what the demo's work directory holds, step by step
	bin/demo status

pitch: ## PITCH.pdf, the demo's pitch, from pitch/make_pitch.py (Python's standard library alone), with its layout check (light)
	bin/pitch

check-makefile: ## every bin/ script this Makefile runs exists and is executable
	@st=0; for s in $$(sed -n 's/^\t-\{0,1\}\(bin\/[a-z0-9-]*\).*/\1/p' $(MAKEFILE_LIST) | sort -u); do \
	  [ -x "$$s" ] || { echo "Makefile: $$s is missing or not executable"; st=1; }; done; \
	[ $$st = 0 ] && echo "Makefile: every script it runs exists"; exit $$st
