# Firmware 14.00 — staged RIK probe validation plan

**Scope:** PS5 Slim, retail firmware **14.00 only**. This is an experimental diagnostic plan, not a verified jailbreak or an installation guide. No console execution has been observed or confirmed by CI.

## Purpose and important distinction

The new `rik_probe_fw1400.py` source patch adds `KSTUFF_RIK_STAGE_MAX` to the existing upstream `KSTUFF_RIK_PROBE` path. With `KSTUFF_RIK_PROBE=1` and `KSTUFF_RIK_STAGE_MAX=1`, code returns from `r0gdb_rik_probe` after `r0gdb_setup()` and a best-effort `r0gdb_restore_gates()`; it **does not run the RIK1 INT9 call, RIK2 return chain or RIK8 kernel-function malloc**.

**Crucial caveat:** even stage 1 runs `r0gdb_init` and `r0gdb_setup`. Setup reads and modifies TSS/IDT structures and uses the socket-backed `kmalloc` primitive to allocate gadget stacks. Stage 1 is not read-only or harmless, and failed restorations can leave the kernel in an unsafe state. It is **not** proof that any firmware-specific offsets are valid.

## Stage matrix (source defines all stages; CI is currently stage 1 only)

| Stage | Stop point | What it can establish if independently observed on a console |
| --- | --- | --- |
| 1 | After setup; restore attempted | Setup reached its final return and attempted restoration. **Not** proof that restoration succeeded. |
| 2 | After direct INT9/doreti transition; restore attempted | Trampoline returned to user code; does not validate a kernel function call. |
| 3 | After bare-ret ROP chain; restore attempted | ROP returned from a trivial instruction; does not validate malloc. |
| 4 | Existing GSBASE and two malloc calls; restore attempted | Later kernel calls returned. A nonzero pointer alone does not prove allocation safety or general FPKG/FSELF functionality. |

Only stage 1 is compiled in `.github/workflows/kstuff14-1400-rik-stage1-build.yml`. Stages 2–4 are **not** authorized to be treated as stable or routinely deployed.

## Verification and interpretation

- Inspect the [stage-1 CI workflow](../.github/workflows/kstuff14-1400-rik-stage1-build.yml) and its successful source-validation evidence before considering any physical test.
- Record the precise source commit, workflow run ID, artifact SHA-256, firmware display, loader/entry mechanism, and every visible log marker. Keep prior known-good files separate; do not overwrite the GitHub Pages launcher or published ELF.
- Expected log progression for stage 1: `core_main entry`, `r0gdb_init ok`, `RIK0 setup ok`, `RIK_STAGE1 reached after TSS/IDT setup; attempting restore`, `RIK_STAGE1 restore attempted; early exit`. Missing markers are **inconclusive**, not proof of success or failure.
- `RIK_STAGE1 restore attempted` means **only that the restore code was invoked**. It does not attest that all writes succeeded; check prior `cleanup restore failures=` diagnostics, console behavior and recovery.
- A notification, HTTP response, or successful ELF compilation alone cannot prove correct on-device execution. Treat an unexpected console reboot, freeze, missing log, or partial restoration as a test failure/unknown outcome; do not repeatedly retry an uncertain kernel state.
- Do not move to stage 2 or routine payload loading without verifying the underlying 14.00 kernel image and an independent method to recover from a failed test.

## Work completed

- `rik_probe_fw1400.py`: exact-source, opt-in staged probe with CPU and stack-pointer checks in later diagnostic stages, plus source self-test.
- `kstuff14-1400-source-validate.yml`: adds staged patch verification, 131 host fault-injection cases and 78-offset/35-ShellCore-table structural audit.
- `kstuff14-1400-rik-stage1-build.yml`: builds only stage 1 against a pinned upstream commit and SDK, uploads an expiring CI artifact, and **never pushes an ELF to GitHub Pages**.

**Limits:** CI cannot validate the retail kernel bytes, actual TSS/IDT layout, live interrupt behavior, physical hardware stability or FPKG/FSELF functionality.

## First stage-1 CI build (source-and-binary verification only)

[Run 51016804557](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51016804557) completed successfully on December 22, 2026. [CI artifact 17529387568](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51016804557/artifacts/17529387568) contains `kstuff-14.00-rik-stage1-experimental.elf` (2,013,800 bytes, SHA-256 `bede377a7d4d1f0cf377d12e508d87ace54c0043458a620d2ed0e75db4e935cc`), SHA256SUMS and BUILD_INFO.txt. The downloaded bundle's checksums and ELF format were independently checked.

This diagnostic does not call the later RIK INT9/ROP sequence or the `r0gdb_kmalloc` function, but stage 1 **still runs early bootstrap code, a `kekcall` check, and the socket-backed `kmalloc` inside `r0gdb_setup`**. Do not confuse skipping the later kernel malloc with avoiding all privileged operations.

The source and artifact have **not** been run on a real console. The existing published GitHub Pages ELF has not been changed.

## Restored-state readback update (2026-12-22)

The staged `rik_probe_fw1400.py` source patch now changes the Stage 1 restore helper to return a result and verifies the TSS IST pointer fields and all three modified IDT gates by reading them back and comparing against the saved originals. The Stage 1 path reports `RIK_STAGE1 RESTORE_VERIFIED` only after those comparisons pass. On any detected restoration failure it reports `RIK_STAGE1 RESTORE_FAILED`, latches `r0gdb_setup_poisoned`, and exits without allowing a second setup in that process. Earlier text saying only `restore attempted` is superseded for builds carrying this patch.

[Source-validation run 51020669921](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51020669921) passed **133/133** host-side deterministic fault tests under AddressSanitizer/UndefinedBehaviorSanitizer (including simulated false-positive write completion and short restoration reads), plus the pinned 78-offset and 35-patch-site structural checks. This does not prove that readback guarantees integrity under interrupts, live CPU scheduling, or inconsistent kernel-memory primitives.

**Artifact distinction:** The earlier Stage 1 ELF associated with run 51016804557 **does not include the new readback verification code**. Do not interpret its `restore attempted` text as `RESTORE_VERIFIED`. The revised Stage 1 artifact requires a separate passing cross-compile, hash, and provenance record. GitHub Pages has not been changed.

## Stage 1 readback-verified cross-compile — December 22, 2026

**Updated diagnostic build:** [GitHub Actions run 51021169464](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51021169464) completed successfully. The source and firmware-14.00-only patches compiled with PS5 Payload SDK v0.50; the ELF passed the ELF64 x86-64 header checks and checksum verification. The archived [CI artifact 17529514138](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51021169464/artifacts/17529514138) expires December 29, 2026.

- File: `kstuff-14.00-rik-stage1-experimental.elf`
- Exact size: **2,013,800 bytes**
- SHA-256: **`7eb6d99329355f920123b013ef4b1cc0234f6bd5f2e9a7003280b9d112f05bfd`**
- Artifact ZIP SHA-256: **`9b1cfa25003bf1145f214296a45f58897195ef1b60778647d8d7c48a0d85d5b1`**
- Independent recheck after downloading: `sha256sum -c SHA256SUMS` passed, ELF64 x86-64 header verified and both `RESTORE_VERIFIED` and `RESTORE_FAILED` strings were present.
- Host-only validation: [run 51020669921](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51020669921) passed 133 source-extracted fault-injection cases with sanitizers.
- This supersedes the earlier Stage 1 artifact from run 51016804557; only the new artifact includes restored-state readback diagnostics.
- Published GitHub Pages ELFs remain unchanged; no console runtime or firmware-offset authentication test was run.

**Interpretation:** Even `RESTORE_VERIFIED` establishes only that the named TSS IST pointers and three IDT gate entries matched saved snapshots at the time of the readback. It does not prove thread scheduling, hidden kernel state, all CPU structures, or the system's safety to retry. A console failure or missing logs remains inconclusive; do not automate repeat launches.
