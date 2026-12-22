# kstuff14 artifact records

Both variants are experimental. These records describe published artifacts; they do not certify runtime reliability.

| Variant | Record | Status |
| --- | --- | --- |
| Original | [BUILD_INFO.txt](BUILD_INFO.txt) | Physical-console validation not verified |
| Experimental diagnostics | [hardened/BUILD_INFO.txt](hardened/BUILD_INFO.txt) | Physical-console validation not verified |

Each record has a distinct variant ID based on the committed binary's Git blob. The historical `hardened` directory name is retained for existing references; it is not a claim of proven stability.

## Verification limits

- Matching values in BUILD_INFO.txt and a checksum file establish metadata agreement only.
- A Git blob SHA-1 identifies repository content and is different from a file's SHA-256.
- A publication commit timestamp is not a build timestamp.
- Identifying the current patch script does not independently establish the provenance of an existing binary.
- Successful compilation, artifact integrity, reproducibility, and physical-console validation are separate claims.
- No independent binary hashing, rebuild, or hardware test was performed for this documentation update.

## Future release metadata

Record the actual build time in UTC, originating workflow run URL, source commit, patch content hash, SDK digest, compiler version, dependency revisions, build settings, artifact size, and SHA-256 together when publishing. Include the tested console model and firmware only when backed by an actual test record. Preserve unknown values explicitly rather than inferring them.

Use the variant ID when reporting an issue; the shared filename and file size do not distinguish these two artifacts.

## 14.00-only patched source compile (2026-12-22)

The [14.00-only source compile workflow](../.github/workflows/kstuff14-1400-build-check.yml) successfully compiled the pinned upstream source with the diagnostic queue, firmware sysctl, and TSS/IDT failure-handling patches. [CI run and experimental artifact](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51012571650): ELF SHA-256 `2e15cb5b17380556899a4004c3814967ece732278127098aeddbdf056ae2f263`, size 2,062,952 bytes. The artifact is retained for seven days. This is **not** a tested release or a deployed update: the existing published ELF binaries and launchers remain unchanged. Physical PS5 Slim 14.00 execution and stability are not verified; see [the 14.00 core audit](CORE-AUDIT-14.00.md).

## MotoSquid PS5 firmware 14.00 P3 + mprotect build (optional, December 22, 2026)

A separate [`motosquid-p3/` page](motosquid-p3/) contains an optional 14.00-only build copied **byte-for-byte** from [MotoSquid/PS5-Kraken-Jailbreak commit `3792bbd4`](https://github.com/MotoSquid/PS5-Kraken-Jailbreak/commit/3792bbd4af60b2e3a20929442f8c003cbb0afe0c). It is **not** a rebuild of our modified core and **does not** include our earlier TSS/IDT source-hardening patches.

- ELF: [`motosquid-p3/kstuff.elf`](motosquid-p3/kstuff.elf), 2,073,600 bytes.
- SHA-256: `86ef057dfb1bbd787b0c8e8e9d388bb48a9a5ed6f142172c64031a5ba8cdd0d5`.
- Git blob: `a8da75a6428bb9485097e13ebbd2dc5cb6d2e443`.
- Exact source patch and licensing: [`SOURCE-PATCH.patch`](motosquid-p3/SOURCE-PATCH.patch) and [`LICENSE`](motosquid-p3/LICENSE), with [provenance](motosquid-p3/BUILD_INFO.txt).
- [GitHub Actions staging run 51161055714](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51161055714) checked exact source commit, Git blobs, checksum, ELF header, file size, and a manual-only page before committing.
- **Hardware evidence is external:** MotoSquid reports FPKG/FSELF and RetroArch core-loading tests on a different PS5 14.00 console (CFI-7119 B01X). This does not prove compatibility or stability on the owner's PS5 Slim 14.00.
- **No auto-execution:** the new page only offers a manual ELF download and an optional browser-side SHA-256 check. Existing `kstuff14/kstuff.elf`, `kstuff14/hardened/kstuff.elf`, Kraken HEN boot order and HEN UI remain unchanged.

The original `kstuff14/` launcher explicitly links to this newer option but still sends its own older artifact if manually triggered. Do **not** assume the new optional P3 binary includes the 133-case host hardening or diagnostic readback code; those are different, untested experimental artifacts. Kernel panic, Safe Mode recovery and data-loss risk remain unresolved.
