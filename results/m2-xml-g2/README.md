# G2 M2: the java.xml read of A15's full cut (plan/G2.md §6.2), on the Mac VM

Run 2026-11-19 17:41-17:45 UTC on the VM (Alpine aarch64, 62 GB), queue task 403, under bin/heavy-lock:
`bin/read-xml-g2 --check front`, then `--check nread`, chunk 200, plan `plan/xml-g2.edn`.

- Arbace: n-all4 88b8e7f1a; the tools' host nx's stage 0 (seed 3c48859d, arm64).
- javac's tool: arm64, built on the VM for this (key 826af88b2119): `ARBACE_GO_ARCHES=arm64 bin/arbace-go --build`
  (36.6 min, peak 42.4 GB), then `--build-java` with J2G_GO_EXE on it and GOMEMLIMIT=40GiB (38.9 min, peak 44.9 GB).
- jdk26u at baf63fbe; the platform (javac-platform-baf63fbe.tar.xz from the main host, sha256 8c0d04b0...) checked
  module by module against jdk/javac/platform.sha256: 68 of 68 equal.

| check | files | converted | failed | javac errors | differ | wall | peak |
|---|---|---|---|---|---|---|---|
| front (both trees) | 1,493 | 1,493 | 0 | 0 | 0 files | 110 s, 9 processes | 1.95 GiB |
| nread (without javac) | 1,493 | 1,493 | 0 | 0 | 0 files (1,302 native, 191 fallbacks to javac) | 142 s, 9 processes | 1.56 GiB |

The closure kept 1,493 files of java.xml's 1,854 (0 left out, 1 round); the merged forms are 1,590 files with 218
resources. The per-chunk times and peaks are in front.log and nread.log beside this file. Both checks passed.
