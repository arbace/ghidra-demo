# G2 M3: run-g2 analyze (plan/G2.md §6.2), on the Mac VM

Run 2026-11-19 17:56-18:37 UTC on the VM (Alpine aarch64, 62 GB), queue task 404: `bin/run-g2 analyze` on g2-medium 6c44ae0
(with BC-5: bouncycastle's module-info.java removed), j2g under bin/heavy-lock (ARBACE_HEAVY_CMD).

- Arbace: n-all4 88b8e7f1a; the tools' host nx's stage 0 (arm64); javac's tool the VM's arm64 build (key 826af88b2119),
  the platform 68 of 68 modules equal to its pin (as M2, results/m2-xml-g2/).
- The read: 16 modules (java.xml and the program's 15), 0 failed, in 120 s (read-summary.txt).
- j2g `--analyze-only` over the G2 program with :jdk-extra: **0 analysis failures, 15,239 classes** (report.edn).
- Wall 2,570 s in all (40.8 min); peak 6.35 GB (within MEDIUM's ~10 GiB per process).

A14's rank (`bin/run-g2 rank`) still refuses: R2 (the JDK reference runs) is the main host's oracle tier, not recorded.
