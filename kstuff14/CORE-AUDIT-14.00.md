# kstuff-ng PS5 firmware 14.00 — core source audit (2026-12-22)

Scope: the **actual** upstream C/assembly source pinned to `mja00/kstuff-ng@8823d2308273b7bfbac85cbf9fc6e7c2935ded5a`. This document is for **firmware 14.00 only**, not another 14.xx firmware. No physical-console testing has been performed.

## Concrete source observations

1. `src/core/offsets.c` explicitly registers `case 0x1400: set_offsets_1400();` and checks unsupported zero-delta entries; `src/core/offsets/14_00.h` includes concrete kernel addresses, but the values have not been verified against a retail 14.00 kernel image during this review.
2. `src/core/shellcore_patches/14_00.h` identifies one retail ShellCore SHA-256 (`0bedc8200120870cd55dfdd36e8cbba488b1a5b59f2f56d2b364ec6c9e49a619`) and 14.00-specific patch sites. Patch sites remain unverified against local retail image bytes, and that SHA is a reference, not an on-device hash check.
3. `src/core/core_main.c` calls `r0gdb_init` and sets up a syscall trampoline before installing the main kernel hooks. It also reads per-CPU TSS and IDT structures and executes a sequence of `r0gdb_kmalloc(0x100)` calls. Crashes during the first allocation may also implicate the preceding trace, syscall, or IDT setup; do not assume `malloc` itself is at fault.
4. Under `KSTUFF_KELF_NO_TF`, `core_main.c` computes `savectx_cr0` and `resumectx_cr3` using two hardcoded relative values (`-0xa95c0d`, `-0xa95a28`). These are firmware-specific assumptions requiring verification for 14.00, not evidence of confirmed validity.
5. `src/main.c` p3 file logger originally consumes a queue batch before checking whether `open`, `write`, and `fsync` succeed. It can silently lose diagnostic records. The existing local diagnostic source patch addresses this incomplete-result reporting.
6. `src/main.c` queue capacity uses `q->len + n <= sizeof(q->buf)`, which permits unsigned addition overflow in the capacity test. The local diagnostic source patch now uses subtraction with a prior bound check; this is not yet incorporated into an ELF.

## Changes prepared — source only

- [`patches/diagnostic_hardening.py`](patches/diagnostic_hardening.py): pointer sanity guard, write/fsync status reporting, overflow-safe diagnostic queue capacity. Exact upstream `src/main.c` blob is pinned.
- [`patches/fw1400_only.py`](patches/fw1400_only.py): adds an **opt-in** `KSTUFF_FW1400_ONLY=1` runtime reject check for firmware other than 14.00, after `r0gdb_init`; pinned to exact upstream `src/core/core_main.c` blob. Does not prevent a fault inside `r0gdb_init`, validate firmware offsets, or change published ELF files.

## Remaining validation

1. Verify every 14.00-specific offset and expected code bytes against an authentic, correctly identified retail 14.00 image, not neighboring firmware assumptions.
2. Trace the `r0gdb_init` -> early copyout -> TSS/IDT -> first `r0gdb_kmalloc` path and examine failure returns and memory lifetimes. Isolate the earliest confirmed fault from logs.
3. Compile the pinned upstream source and patches with an explicitly recorded SDK and toolchain. Exercise patch-script self-tests and verify exact source hashes. A self-test is not a hardware reliability test.
4. Inspect FPKG profile selection and ShellCore patch preparation for missing or mismatched 14.00 identity checks.
5. Perform controlled PS5 Slim 14.00 tests with backups, single-run logs, and recovery provisions. Never claim FPKG functionality solely from a success notification.

**Status:** firmware 14.00 source changes prepared and published; binaries unchanged, no successful build or PS5 hardware test verified.

## Follow-up: early kernel access review

Inspected pinned `src/core/r0gdb.c` (Git blob `f80571eaa7c048a1e1ae66ce24d3731fff8789cb`). Its `r0gdb_get_fw_version()` passes `sizeof(mib)` (8 bytes on this ABI) as the output length while writing into a 4-byte `unsigned int version`, and ignores `sysctl` status/returned length. The size mismatch is a concrete source-level risk: a larger-than-expected kernel response could overwrite neighboring stack memory, and a failed response can be misclassified. [Pinned source patch](patches/r0gdb_fw1400.py) corrects the buffer length, checks status and returned length, and, when `KSTUFF_FW1400_ONLY=1`, rejects non-14.00 firmware before assigning the kernel-access bootstrap state.

**This does not fix a confirmed hardware crash**, nor certify any firmware offsets. Existing `fw1400_only.py` provides a later redundant check in `core_main.c`. Neither new source patch is present in the published ELF. No compilation or physical-console validation has occurred in this follow-up.

The `r0gdb_setup()` path also uses `mlock()`, allocates per-CPU gadget stacks, reads and writes TSS descriptors, and installs IDT gates. Its unchecked/partial I/O paths merit further inspection before any experimental hardware build, especially cleanup of partially installed gates and failure paths. Do not alter those paths without a reproducible build and rollback-aware testing.
