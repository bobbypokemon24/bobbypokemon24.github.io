# FreeJefff vs MotoSquid kstuff — firmware 14.00 audit

**Date:** 2026-12-22. **Scope:** PlayStation 5 firmware 14.00 only. This is a source/release-evidence and binary metadata comparison, not a console test, exploit run or compatibility certification.

## Source identities

| | FreeJefff unofficial | MotoSquid P3 + mprotect |
| --- | --- | --- |
| Repository | [FreeJefff/Kstuff.elf-14.00-unofficial](https://github.com/FreeJefff/Kstuff.elf-14.00-unofficial) | [MotoSquid/PS5-Kraken-Jailbreak](https://github.com/MotoSquid/PS5-Kraken-Jailbreak) |
| Pinned revision | `07532b954ad05671bd8be1669e5012f3e65b4463` | `3792bbd4af60b2e3a20929442f8c003cbb0afe0c` |
| ELF path | `kstuff-14.00.elf` | `artifacts/kstuff/kstuff-ng-14.00-notf-fpkgp2-p3.elf` |
| ELF bytes | 2,038,360 | 2,073,600 |
| SHA-256 | `bc0bf2f619c425f6923aa342023e4fb4c596e19bf2e0c313bf8850d707bec026` | `86ef057dfb1bbd787b0c8e8e9d388bb48a9a5ed6f142172c64031a5ba8cdd0d5` |
| Git blob | `35769d6418206ec6f20d6298920d393083c42f5b` | `a8da75a6428bb9485097e13ebbd2dc5cb6d2e443` |
| ELF metadata | ELF64 x86-64 PIE, SYSV ABI, stripped | ELF64 x86-64 PIE, FreeBSD ABI, stripped |
| Build reproducibility | No pinned underlying upstream commit, build script, SDK version or patch diff supplied by repo README | Pinned upstream commit, local patch, build flags, test record |
| Firmware 14.00 test evidence | Author says “tested with 2 games”, without naming the games or furnishing outcomes/logs | MotoSquid reports retail 14.00 tests including P3 FSELF launch, mprotect and RetroArch core loading |
| Verification on owner's PS5 Slim 14.00 | None | None |

The two ELFs are not binary-identical. Embedded `strings` comparison is inconclusive for individual features, because stripping and optimization may remove symbols and logs. Both contain `Welcome To Kstuff NG` and `FPKG patch installed successfully`. Both also contain `mprotect_fix_start`, which alone does **not** prove that the 14.00-specific no-TF mprotect hook is implemented or functions.

FreeJefff published a single ELF and a README. As of this audit there are no GitHub releases or issues with independent test evidence in that repository. Its author credits mja00/kstuff-ng and states only that this build was compiled from source; the exact source state cannot be reconstructed from the available README alone.

MotoSquid documents the newer P3/no-TF mprotect feature plus [retail 14.00 verification evidence](https://github.com/MotoSquid/PS5-Kraken-Jailbreak/blob/3792bbd4af60b2e3a20929442f8c003cbb0afe0c/artifacts/kstuff/VERIFICATION.md). That record is stronger, but still represents another test console. Console crashes, Safe Mode and potential data loss remain a significant concern.

## Recommendation

**Prefer MotoSquid's pinned P3 + mprotect build for any future controlled 14.00 qualification**, because its source patch and test evidence are substantially better documented. Do not infer that it is safe or compatible with this owner's PS5 Slim 14.00.

**Keep FreeJefff as an alternative research candidate, not the default.** To revisit, require an exact upstream source commit, build flags, compiler/SDK versions, patch diff, reproducible digest, and concrete game/test logs. A smaller ELF or a successful compile is not evidence of superior stability.

Do **not** overwrite published `kstuff14/kstuff.elf`, `kstuff14/hardened/kstuff.elf`, or the manual-only `kstuff14/motosquid-p3/` candidate. Do not auto-load or combine two kernel patching variants.

## Audit evidence

[CI comparison run 51161873484](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51161873484), reproducible script [`kstuff14-freejefff-compare.yml`](../.github/workflows/kstuff14-freejefff-compare.yml). CI fetched both **pinned** ELFs, verified both Git blob identities and ELF headers, verified MotoSquid's SHA-256, computed both SHA-256 digests, and recorded non-executing ELF metadata and string inventories. The job was successful and published **text-only** audit output. Neither ELF was executed or loaded on a PS5.
