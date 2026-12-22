#!/usr/bin/env python3
"""Pinned PS5 firmware 14.00-only staged RIK diagnostic source patch.

Apply AFTER r0gdb_tss_idt_fw1400.py to its exact resulting r0gdb.c.
Only affects code under KSTUFF_RIK_PROBE=1. A stage-1 probe intentionally
stops after r0gdb_setup and attempts to restore patched TSS/IDT entries,
without running the INT9 ROP trampoline or allocating from kernel malloc.
It still exercises kernel read/write primitives and may crash a real PS5.
This does not install, publish, or execute any ELF.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

EXPECTED_SHA256 = "298c64ba59cfa131b1aaf0b406bc261966e273e40c0644f11d51445a1f2dee72"

OLD_RIK_HEADER = """#if KSTUFF_RIK_PROBE
// Bisects kernel exec on 14.00 without #DB:"""
NEW_RIK_HEADER = """#if KSTUFF_RIK_PROBE
#ifndef KSTUFF_RIK_STAGE_MAX
#error "Choose KSTUFF_RIK_STAGE_MAX=1..4 for explicit 14.00 RIK staging"
#endif
#if KSTUFF_RIK_STAGE_MAX < 1 || KSTUFF_RIK_STAGE_MAX > 4
#error "KSTUFF_RIK_STAGE_MAX must be 1..4"
#endif
// Bisects kernel exec on 14.00 without #DB:"""

OLD_STAGE1 = """    klog_printf("kstuff-ng: RIK0 setup ok kstack=0x%lx kframe=0x%lx uretframe=0x%lx iret=0x%lx\\n",
        (unsigned long)kstack, (unsigned long)kframe, (unsigned long)uretframe, (unsigned long)iret); usleep(150000);
"""
NEW_STAGE1 = OLD_STAGE1 + """#if KSTUFF_RIK_STAGE_MAX == 1
    klog_printf("kstuff-ng: RIK_STAGE1 reached after TSS/IDT setup; attempting restore\\n");
    r0gdb_restore_gates();
    init_run = 0;
    klog_printf("kstuff-ng: RIK_STAGE1 restore attempted; early exit (no int9 or malloc)\\n");
    return 0;
#endif
"""

OLD_STAGE2 = """    klog_printf("kstuff-ng: RIK1 int9 trampoline ok (no #DB)\\n"); usleep(150000);
"""
NEW_STAGE2 = OLD_STAGE2 + """#if KSTUFF_RIK_STAGE_MAX == 2
    klog_printf("kstuff-ng: RIK_STAGE2 int9 reached; attempting restore\\n");
    r0gdb_restore_gates();
    init_run = 0;
    return 0;
#endif
"""

OLD_STAGE3 = """    klog_printf("kstuff-ng: RIK2 ROP return ok rax=0x%llx (expect 0x1111)\\n", regs.rax); usleep(150000);
"""
NEW_STAGE3 = OLD_STAGE3 + """#if KSTUFF_RIK_STAGE_MAX == 3
    klog_printf("kstuff-ng: RIK_STAGE3 ret chain reached; attempting restore\\n");
    r0gdb_restore_gates();
    init_run = 0;
    return 0;
#endif
"""

OLD_CPU = """    int cpu = find_current_tss_cpu();
    uint64_t pcpu = offsets.pcpu_array + (uint64_t)cpu * R0GDB_PCPU_STRIDE_7_PLUS;
    if(cpu < 0 || set_user_gsbase(pcpu))
"""
NEW_CPU = """    int cpu = find_current_tss_cpu();
    if(cpu < 0 || cpu >= R0GDB_CPU_COUNT)
    {
        klog_printf("kstuff-ng: RIK3 rejected invalid cpu=%d\\n", cpu);
        r0gdb_restore_gates();
        init_run = 0;
        return -2;
    }
    uint64_t pcpu = offsets.pcpu_array + (uint64_t)cpu * R0GDB_PCPU_STRIDE_7_PLUS;
    if(set_user_gsbase(pcpu))
"""

OLD_RSP0 = """    copyout(&rsp0, offsets.tss_array + (uint64_t)cpu * 0x68 + 4, sizeof(rsp0));
    uint64_t td_chain = ((rsp0 - 0x2000) & ~0xfull) | 8;
"""
NEW_RSP0 = """    if(copyout(&rsp0, offsets.tss_array + (uint64_t)cpu * 0x68 + 4,
               sizeof(rsp0)) != sizeof(rsp0)
       || (rsp0 >> 48) != 0xffff
       || rsp0 < UINT64_C(0xffff800000002000))
    {
        klog_printf("kstuff-ng: RIK7 rejected unavailable or invalid RSP0\\n");
        r0gdb_restore_gates();
        init_run = 0;
        return -3;
    }
    uint64_t td_chain = ((rsp0 - 0x2000) & ~0xfull) | 8;
"""

REPLACEMENTS = (
    ("probe stage declaration", OLD_RIK_HEADER, NEW_RIK_HEADER),
    ("stage 1 setup boundary", OLD_STAGE1, NEW_STAGE1),
    ("stage 2 int9 boundary", OLD_STAGE2, NEW_STAGE2),
    ("stage 3 bare return boundary", OLD_STAGE3, NEW_STAGE3),
    ("CPU bounds for probe stage 4", OLD_CPU, NEW_CPU),
    ("RSP0 bounds for probe stage 4", OLD_RSP0, NEW_RSP0),
)

def transform(src: str) -> str:
    for name, before, after in REPLACEMENTS:
        if src.count(before) != 1 or after in src:
            raise ValueError(f"{name}: unknown source, duplicate or already patched")
        src = src.replace(before, after, 1)
    return src

def self_test() -> None:
    original = "start\n" + "\n".join(before for _, before, _ in REPLACEMENTS) + "\nend\n"
    changed = transform(original)
    for stage in (1, 2, 3):
        assert f"RIK_STAGE{stage}" in changed
    assert "cpu >= R0GDB_CPU_COUNT" in changed
    assert "rsp0 >> 48" in changed
    assert changed.count("r0gdb_restore_gates();") >= 5
    try:
        transform(changed)
        raise AssertionError("re-application should fail closed")
    except ValueError:
        pass
    print("PASS: pinned 14.00 RIK probe staging and preflight anchors")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", nargs="?")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.repository:
        parser.error("repository path required")
    file = Path(args.repository) / "src/core/r0gdb.c"
    raw = file.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != EXPECTED_SHA256:
        raise SystemExit("Refusing unreviewed patched r0gdb.c SHA-256: " + actual)
    patched = transform(raw.decode("utf-8")).encode("utf-8")
    file.write_bytes(patched)
    print("PASS: 14.00-only staged RIK probe source patch applied")
    print("SHA-256:", hashlib.sha256(patched).hexdigest())
    print("No compilation, deployment or physical PS5 testing performed by this script")

if __name__ == "__main__":
    main()
