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

## TSS/IDT setup audit and source patch — 2026-12-22

Source inspected: `mja00/kstuff-ng` commit `8823d2308273b7bfbac85cbf9fc6e7c2935ded5a`, `src/core/r0gdb.c`, Git blob `f80571eaa7c048a1e1ae66ce24d3731fff8789cb`.

### Confirmed source risks

- `r0gdb_setup()` ignored the return value of `mlock()` and each TSS/IDT `copyout()`/`copyin()`. Partial TSS reads could be consumed as uninitialized bytes, and partial TSS/IDT writes could leave modified kernel structures without a complete snapshot or rollback.
- `initialize_gadget_stack()` ignored `kwrite20()` return values; a failed gadget-frame initialization could be followed by installing TSS references to a nonfunctional stack.
- Original `r0gdb_restore_gates()` did not check the outcomes of its restoration reads/writes.
- The underlying kernel primitive `copyout()` uses a forged pipe and its error paths can trap or leave inconsistent state. No software-only restoration scheme can guarantee recovery from a kernel panic, unexpected CPU scheduling, or a partially functioning kernel-write primitive.

### Implemented experimental source patch

[`patches/r0gdb_tss_idt_fw1400.py`](patches/r0gdb_tss_idt_fw1400.py) applies an integrated set of **14.00-only** changes to the pinned pristine `src/core/r0gdb.c`: firmware check and checked sysctl query, checked gadget-stack writes, TSS and IDT snapshots before modification, explicit transfer-length checking, attempted rollback of modified TSS/IDT data on error, and an in-process latch that disables a second setup attempt following an uncertain partial failure. It also checks `mlock()` and active CPU range before writes. The patch requires building with `-DKSTUFF_FW1400_ONLY=1` and intentionally fails compilation if that flag is not supplied.

[`patches/fw1400_only.py`](patches/fw1400_only.py) applies the additional 14.00-only check in pristine `src/core/core_main.c`. The integrated TSS/IDT patch **already includes** the independent `r0gdb_fw1400.py` firmware-query change: do **not** run both scripts on the same copy of `r0gdb.c`. All scripts check original Git blob hashes and refuse unknown source revisions.

### Source-validation evidence

[GitHub Actions run 51012200693](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51012200693) completed successfully: Python parsing and self-tests, checkout of pinned upstream commit, application of the three complementary source patches, and `git diff --check`.

This is **source transformation validation only**. It is not a compilation of the modified kstuff ELF, not execution on PS5 hardware, and not a safety guarantee. No binary has been published with these modifications. Do not substitute the previous `hardened/kstuff.elf` for a newly validated build; the existing ELF is unchanged.

### Remaining highest-risk validation

1. Use the pinned PS5 SDK to compile the integrated 14.00-only source with the explicit `KSTUFF_FW1400_ONLY` define, saving build logs and compiler version.
2. Independently verify offsets, entry points, TSS/IDT layout and memory-map anchors against an authentic PS5 Slim retail 14.00 kernel image.
3. Inject deterministic partial read/write failures in a separate host test harness to exercise the rollback branches. This does not replace console validation.
4. Run carefully controlled and backed-up hardware testing to identify whether the *first* `r0gdb_kmalloc` failure occurs in the syscall/interrupt setup rather than the allocation itself.

## Pinned 14.00-only ELF compile verification — 2026-12-22

**Result:** GitHub Actions [run #51012571650](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51012571650) completed successfully. The workflow [kstuff14-1400-build-check.yml](../.github/workflows/kstuff14-1400-build-check.yml) checked out pinned upstream commit `8823d2308273b7bfbac85cbf9fc6e7c2935ded5a`, applied `diagnostic_hardening.py`, the integrated `r0gdb_tss_idt_fw1400.py` source patch, and `fw1400_only.py`. It used pinned PS5 Payload SDK `v0.50` (SHA-256 `2993a69e52fea04a32bf1753318fc60b3f918ab635bdf946870e7d1849557bb2`) with explicit `-DKSTUFF_FW1400_ONLY=1` and compiled the complete kstuff ELF.

- Compiled artifact: [GitHub Actions artifact 17528000303](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51012571650/artifacts/17528000303) (retained for 7 days).
- ELF: `kstuff-14.00-experimental.elf`; size **2,062,952 bytes**; SHA-256 **`2e15cb5b17380556899a4004c3814967ece732278127098aeddbdf056ae2f263`**.
- Additional checks: successful `readelf` ELF64/x86-64 validation; independent checksum validation of the downloaded CI artifact; compiled strings for firmware reject and rollback diagnostics found.
- The workflow **does not deploy, auto-load, or update GitHub Pages**, and leaves the pre-existing `kstuff14/kstuff.elf` and `kstuff14/hardened/kstuff.elf` untouched.
- **Not validated:** physical PS5 Slim 14.00 execution, first kfncall, FPKG/FSELF runtime behavior, source offset correctness, recovery after partial kernel writes, or safe shutdown. Build success is not a runtime guarantee.

Toolchain output included linker warnings concerning relocation/textrel and an assembler object lacking `.note.GNU-stack`; these are not compiler errors, but should be investigated in a later binary-hardening review rather than described as cleared.

## Firmware 14.00 first-call / TSS/IDT fault injection — 2026-12-22

Added [`tests/fw1400_fault_injection.py`](tests/fw1400_fault_injection.py), which extracts the **actual patched** `initialize_gadget_stack`, `r0gdb_setup`, `r0gdb_restore_gates`, and early `rop_kfncall` C bodies from the pinned source checkout. It substitutes host-side implementations of `copyout`, `copyin`, `kwrite20`, `kmalloc`, firmware-independent CPU selection, `mlock`, and the final kernel execution trampoline. The host harness is compiled with `cc -std=gnu11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined`.

**Result:** [GitHub Actions run #51013544223](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51013544223) passed all **124 deterministic host cases**. Coverage includes successful setup/restore; pre-mutation mlock, CPU-affinity, and CPU-selection failures; 19 truncated TSS/IDT reads; 80 gadget-write failures; 19 partial TSS/IDT writes (with post-failure rollback and retry-latch assertions); one deliberately failed restoration; and one first mocked kernel-call scenario that verifies blocked execution after failed setup and an issued call after setup. These checks executed under ASan and UBSan without reported errors.

The initial CI attempt (run #51013449965) failed solely because a harness stub was unused with `-Werror`; the unused stub was removed and the succeeding run passed. The patched PS5 source itself was **not modified** in this follow-up, and the previously compiled 14.00 ELF remains unchanged.

**Boundaries:** The harness models synchronous partial copyin/copyout failures but **cannot** reproduce hardware concurrency, interrupt delivery, kernel scheduling, asynchronous panics, actual firmware offsets, privileged stack transitions, or true exploit side effects. The mocked `run_in_kernel_rop` is not real kernel execution. Hardware stability and FPKG/FSELF functionality remain unverified.

## 14.00 offset/first-ROP-call follow-up — 2026-12-22

The pinned source patch [`r0gdb_tss_idt_fw1400.py`](patches/r0gdb_tss_idt_fw1400.py) now checks that the CPU index returned just before the first ROP call is in `[0, R0GDB_CPU_COUNT)`, and that TSS `rsp0` is a canonical, sufficiently high kernel-half pointer before forming a chain at `(rsp0 - 0x2000)`. These are **preflight checks, not proof that the RSP0 points to mapped/writable memory**. The original published ELF does not have these new guards.

The updated [host-only fault harness](tests/fw1400_fault_injection.py) passed **131/131** deterministic tests in [GitHub Actions run 51014061857](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51014061857), including seven added CPU, TSS stack and short-copyout cases. No kernel code was executed.

The [pinned offline offset-table audit](tests/fw1400_offsets_audit.py) independently parses the 14.00 header, the common offset inventory, and the 14.00 retail ShellCore patch list. [GitHub Actions run 51014405465](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51014405465) passed: **78/78 source inventory definitions accounted for** and **35 retail ShellCore patch sites with no size mismatches or overlaps**. The parsed source names and values are internally consistent. No Sony retail 14.00 executable or memory dump was used to independently validate the actual address bytes, nor was runtime kernel or ShellCore identification validated.

The revised artifact-only [build-validation workflow](../.github/workflows/kstuff14-1400-build-check.yml) now invokes both host tests before building. **Do not label the previous 14.00 ELF as including these new CPU/stack checks**; check the run-specific ELF SHA-256 after the latest build completes.

## Revised firmware 14.00-only compiled artifact — 2026-12-22

[GitHub Actions run 51014515868](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51014515868) completed successfully after applying the new early ROP CPU-index and TSS stack-pointer guards. The workflow first reran **131 host-only fault-injection tests** and the **78-offset / 35-ShellCore-site structural audit**, then compiled and hash-verified the ELF with pinned SDK v0.50. [CI artifact 17528036565](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51014515868/artifacts/17528036565) contains the ELF, SHA256SUMS and build provenance (retention 7 days).

- Revised ELF: `kstuff-14.00-experimental.elf`, **2,062,952 bytes**, SHA-256 **`69edab8584790d02f9064735398b352c883758ce9b126a03c6c23142479a6a1d`**.
- The artifact ZIP was downloaded and independently checked: its SHA256SUMS matches the embedded ELF's SHA-256, the ELF begins with the expected ELF64 header, and the build's source commit and SDK digest are recorded.
- Supersedes the earlier source-only compile hash `2e15cb5b17380556899a4004c3814967ece732278127098aeddbdf056ae2f263` as the **newest experimental CI build**. Neither build is a stable release.
- **No installation, on-device test, GitHub Pages deployment, or change to either published ELF** was performed. Structural offset checks **do not** establish correctness of firmware 14.00 addresses against the real PS5 kernel or ShellCore image.

## Firmware 14.00 stage-1 RIK diagnostic artifact — 2026-12-22

An exact-source staged RIK diagnostic was added at [`patches/rik_probe_fw1400.py`](patches/rik_probe_fw1400.py), with firmware-14.00-only CPU-index and RSP0 validation for later stages. The stage-1 workflow [`kstuff14-1400-rik-stage1-build.yml`](../.github/workflows/kstuff14-1400-rik-stage1-build.yml) pins `KSTUFF_FW1400_ONLY=1`, `KSTUFF_RIK_PROBE=1`, and `KSTUFF_RIK_STAGE_MAX=1`, and builds a separate diagnostics-only ELF **without publishing it to GitHub Pages**.

[GitHub Actions build #51016804557](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51016804557) **passed** the patch-script self-tests, 131 host fault-injection cases, 78-offset/35-patch-site structural tests and PS5 SDK v0.50 compilation. [Separate CI artifact #17529387568](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51016804557/artifacts/17529387568) contains the diagnostic ELF, SHA256SUMS and BUILD_INFO.txt (7-day retention).

- Name: `kstuff-14.00-rik-stage1-experimental.elf`
- Size: **2,013,800 bytes**
- SHA-256: **`bede377a7d4d1f0cf377d12e508d87ace54c0043458a620d2ed0e75db4e935cc`**
- Independent local verification of the downloaded zip: `sha256sum -c SHA256SUMS` passed; ELF64 x86-64, position-independent, RIK_STAGE1 log markers present.
- The build still reported linker relocation / DT_TEXTREL and missing `.note.GNU-stack` warnings; these are not cleared.
- At stage 1, `r0gdb_setup()` **still accesses and writes kernel TSS/IDT and invokes the socket-backed allocator**. The main diagnostic does not execute later RIK INT9/ROP or `r0gdb_kmalloc()` calls, but a failure in bootstrap/setup can still cause a kernel panic, and restoration remains **best effort**.
- **No physical PS5 test occurred**, no 14.00 retail kernel bytes were independently validated, and the two existing published ELF files remain unchanged.

Interpret the stage-1 output using [`RIK-STAGE1-14.00-VALIDATION.md`](RIK-STAGE1-14.00-VALIDATION.md), not as an indication that a jailbreak or FPKG/FSELF support is operational.

## Stage 1 restore-readback validation — 2026-12-22

The firmware-14.00-only `rik_probe_fw1400.py` source patch now substitutes a verification-returning `r0gdb_restore_gates()` for the Stage 1 diagnostic build. It reads back and compares the saved IST pointers across the target TSS entries and the three IDT gates. It logs `RESTORE_VERIFIED` only on matching readbacks; errors produce `RESTORE_FAILED`, keep a poisoned-setup latch, and return a nonzero result to Stage 1.

[Source-validation CI run 51020669921](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51020669921) passed **133 fault-injection cases**, including incorrect-success write reports and short restoration reads. [Cross-compile CI run 51021169464](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51021169464) passed and uploaded [artifact 17529514138](https://github.com/bobbypokemon24/bobbypokemon24.github.io/actions/runs/51021169464/artifacts/17529514138). Independent local verification of downloaded bytes: **2,013,800-byte** x86-64 ELF, SHA-256 `7eb6d99329355f920123b013ef4b1cc0234f6bd5f2e9a7003280b9d112f05bfd`; ZIP SHA-256 `9b1cfa25003bf1145f214296a45f58897195ef1b60778647d8d7c48a0d85d5b1`. The restore success and failure strings are present.

**Warning:** No PS5 hardware testing was performed. Readback does not establish that firmware 14.00 offsets are accurate, that other privileged state was untouched, or that the system can safely retry after any failure. Published ELFs remain unchanged.
