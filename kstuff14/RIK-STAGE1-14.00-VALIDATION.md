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
