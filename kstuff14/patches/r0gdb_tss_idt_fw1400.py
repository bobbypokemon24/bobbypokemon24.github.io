#!/usr/bin/env python3
"""Apply integrated 14.00-only r0gdb fw gate and TSS/IDT and first-call guards to pinned kstuff-ng.

PS5 firmware 14.00 only. Requires compiler flag -DKSTUFF_FW1400_ONLY=1.
Includes checked firmware sysctl query and early 14.00 rejection.
Does not verify firmware-specific offsets, make kernel writes atomic, or prove
hardware safety. No published ELF is modified by this script.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

UPSTREAM_COMMIT = "8823d2308273b7bfbac85cbf9fc6e7c2935ded5a"
EXPECTED_BLOB = "f80571eaa7c048a1e1ae66ce24d3731fff8789cb"
ANCHORS = [
    ("gadget", "static void initialize_gadget_stack(uint64_t gadget_stack)\n{", "\nstatic int find_current_tss_cpu(void)"),
    ("setup", "static int r0gdb_setup(void)\n{", "\nstatic void r0gdb_restore_gates(void)"),
    ("restore", "static void r0gdb_restore_gates(void)\n{", "\nstatic int set_user_gsbase(uint64_t base);"),
]
BEFORE_GLOBAL = "static uint64_t gadget_stacks[R0GDB_CPU_COUNT];"
AFTER_GLOBAL = BEFORE_GLOBAL + "\nstatic char r0gdb_original_tss[R0GDB_CPU_COUNT][0x68];\nstatic int r0gdb_setup_poisoned;"

# First 14.00 ROP kernel-call preflight: reject out-of-range CPU IDs and
# noncanonical/insufficient kernel stack pointers before using them as a chain.
OLD_ROP_CPU = """        if(found < 0 || set_user_gsbase(offsets.pcpu_array + (uint64_t)found * R0GDB_PCPU_STRIDE_7_PLUS))
            return 0;"""
NEW_ROP_CPU = """        if(found < 0 || found >= R0GDB_CPU_COUNT)
            return 0;
        if(set_user_gsbase(offsets.pcpu_array + (uint64_t)found * R0GDB_PCPU_STRIDE_7_PLUS))
            return 0;"""
OLD_ROP_STACK = """    if(copyout(&rsp0, offsets.tss_array + (uint64_t)cpu * 0x68 + 4, sizeof(rsp0)) != sizeof(rsp0) || !rsp0)
        return 0;"""
NEW_ROP_STACK = """    if(copyout(&rsp0, offsets.tss_array + (uint64_t)cpu * 0x68 + 4, sizeof(rsp0)) != sizeof(rsp0))
        return 0;
    // Kernel stack must be in the canonical high-half, with space for a
    // 0x2000-byte ROP chain below rsp0. This does NOT prove it is mapped.
    if((rsp0 >> 48) != 0xffff || rsp0 < UINT64_C(0xffff800000002000))
        return 0;"""


NEW_GADGET = r"""static int initialize_gadget_stack(uint64_t gadget_stack)
{
    uint64_t tframe = gadget_stack + 0x1a0;
    // Avoid marking setup ready if an IST/frame write was rejected.
    if(kwrite20(tframe, iret, 0x20, 0)
       || kwrite20(tframe+16, 2, gadget_stack + 0x1c8, 0)
       || kwrite20(gadget_stack+0x408, 0, iret, 0)
       || kwrite20(gadget_stack+0x500, offsets.rep_movsb_pop_rbp_ret, 0x20, 0)
       || kwrite20(gadget_stack+0x510, 0x40002, gadget_stack+0x408, 0))
        return -1;
    return 0;
}"""
NEW_SETUP = r"""static int r0gdb_setup(void)
{
#if !defined(KSTUFF_FW1400_ONLY) || !KSTUFF_FW1400_ONLY
#error "r0gdb_setup audit patch requires an explicit 14.00-only build"
#endif
    if(init_run)
        return 0;
    if(r0gdb_setup_poisoned)
        return -1;

    // Refuse incomplete mapping / failed pin before any TSS or IDT modifications.
    if((uintptr_t)_end <= (uintptr_t)_start)
        return -1;
    const size_t image_size = (size_t)((uintptr_t)_end - (uintptr_t)_start);
    if(mlock(_start, image_size) != 0)
        return -1;
    for(size_t i = 0; i < image_size; i += 4096)
        *(volatile char*)(_start+i);
    if(bind_to_some_cpu(0))
        return -1;
    int active_cpu = find_current_tss_cpu();
    if(active_cpu < 0 || active_cpu >= R0GDB_CPU_COUNT)
        return -1;

    iret = offsets.doreti_iret;
    volatile uint64_t add_rsp_0xe8_iret = offsets.add_rsp_iret;

    // Snapshot every TSS and the three original gates BEFORE changing any of them.
    // Partial copyout must not be interpreted as an initialized source buffer.
    for(int cpu = 0; cpu < R0GDB_CPU_COUNT; cpu++)
    {
        uint64_t address = offsets.tss_array + (uint64_t)cpu * 0x68;
        if(copyout(r0gdb_original_tss[cpu], address,
                   sizeof(r0gdb_original_tss[cpu])) != sizeof(r0gdb_original_tss[cpu]))
            return -1;
        memcpy(&og_tss[cpu][0], r0gdb_original_tss[cpu] + 0x34, 8);
        memcpy(&og_tss[cpu][1], r0gdb_original_tss[cpu] + 0x3c, 8);
        memcpy(&og_tss[cpu][2], r0gdb_original_tss[cpu] + 0x4c, 8);
    }
    if(copyout(og_idt1, offsets.idt+1*16, sizeof(og_idt1)) != sizeof(og_idt1)
       || copyout(og_idt9, offsets.idt+9*16, sizeof(og_idt9)) != sizeof(og_idt9)
       || copyout(og_idt179, offsets.idt+179*16, sizeof(og_idt179)) != sizeof(og_idt179))
        return -1;
    if(og_tss[active_cpu][1] < 0x28)
        return -1;
    kstack = og_tss[active_cpu][1] - 0x28;

    // No IDT/TSS mutation has occurred yet: these errors can return normally.
    for(int cpu = 0; cpu < R0GDB_CPU_COUNT; cpu++)
    {
        if(!gadget_stacks[cpu])
            gadget_stacks[cpu] = kmalloc(R0GDB_GADGET_STACK_SIZE);
        if(!gadget_stacks[cpu])
            return -1;
        for(int previous = 0; previous < cpu; previous++)
            if(gadget_stacks[previous] == gadget_stacks[cpu])
                return -1;
        if(initialize_gadget_stack(gadget_stacks[cpu]))
            return -1;
    }

    int modified_tss = 0;
    int started_gates = 0;
    for(int cpu = 0; cpu < R0GDB_CPU_COUNT; cpu++)
    {
        const uint64_t address = offsets.tss_array + (uint64_t)cpu * 0x68;
        const uint64_t stack = gadget_stacks[cpu];
        char utss[0x68];
        uint64_t new_ist;
        memcpy(utss, r0gdb_original_tss[cpu], sizeof(utss));
        new_ist = stack + 0xe0;
        memcpy(utss+0x34, &new_ist, 8);
        new_ist = stack + 0x1f0;
        memcpy(utss+0x3c, &new_ist, 8);
        new_ist = stack + 0x440;
        memcpy(utss+0x4c, &new_ist, 8);

        // The write might have partially succeeded, so include this TSS in rollback.
        modified_tss = cpu + 1;
        r0gdb_setup_poisoned = 1;
        if(copyin(address, utss, sizeof(utss)) != sizeof(utss))
            goto rollback;
    }

    uint64_t active_stack = gadget_stacks[active_cpu];
    kframe = active_stack + 0x1c8;
    uretframe = active_stack + 0x2b0;
    volatile char* addr = (void*)&add_rsp_0xe8_iret;
    char gate[16] = {0};
    gate[0] = addr[0];
    gate[1] = addr[1];
    gate[2] = 0x20;
    gate[4] = 4;
    gate[5] = 0x8e;
    gate[6] = addr[2];
    gate[7] = addr[3];
    gate[8] = addr[4];
    gate[9] = addr[5];
    gate[10] = addr[6];
    gate[11] = addr[7];
    started_gates = 1;
    if(copyin(offsets.idt+1*16, gate, sizeof(gate)) != sizeof(gate))
        goto rollback;
    gate[4] = 3;
    gate[5] = 0xee;
    if(copyin(offsets.idt+9*16, gate, sizeof(gate)) != sizeof(gate))
        goto rollback;
    gate[4] = 6;
    if(copyin(offsets.idt+179*16, gate, sizeof(gate)) != sizeof(gate))
        goto rollback;

    init_run = 1;
    r0gdb_setup_poisoned = 0;
    klog_printf("kstuff-ng: DIAG SET_OK r0gdb_setup checked (idt gates installed)\n");
    return 0;

rollback:
    // Best-effort recovery only: a partial kernel write may already have
    // compromised state. Do not attempt setup again in this process.
    {
        int failures = 0;
        if(started_gates)
        {
            if(copyin(offsets.idt+1*16, og_idt1, sizeof(og_idt1)) != sizeof(og_idt1))
                failures++;
            if(copyin(offsets.idt+9*16, og_idt9, sizeof(og_idt9)) != sizeof(og_idt9))
                failures++;
            if(copyin(offsets.idt+179*16, og_idt179, sizeof(og_idt179)) != sizeof(og_idt179))
                failures++;
        }
        for(int cpu = modified_tss - 1; cpu >= 0; cpu--)
        {
            uint64_t address = offsets.tss_array + (uint64_t)cpu * 0x68;
            char current[0x68];
            if(copyout(current, address, sizeof(current)) != sizeof(current))
            {
                failures++;
                continue;
            }
            // Restore only IST pointers, leaving unrelated live TSS fields intact.
            memcpy(current+0x34, &og_tss[cpu][0], 8);
            memcpy(current+0x3c, &og_tss[cpu][1], 8);
            memcpy(current+0x4c, &og_tss[cpu][2], 8);
            if(copyin(address, current, sizeof(current)) != sizeof(current))
                failures++;
        }
        klog_printf("kstuff-ng: DIAG SET_FAIL rollback incomplete=%d; retry disabled\n",
                    failures);
    }
    return -1;
}"""
NEW_RESTORE = r"""static void r0gdb_restore_gates(void)
{
    int failures = 0;
    for(int cpu = 0; cpu < R0GDB_CPU_COUNT; cpu++)
    {
        uint64_t address = offsets.tss_array + (uint64_t)cpu * 0x68;
        char utss[0x68];
        if(copyout(utss, address, sizeof(utss)) != sizeof(utss))
        {
            failures++;
            continue;
        }
        memcpy(utss+0x34, &og_tss[cpu][0], 8);
        memcpy(utss+0x3c, &og_tss[cpu][1], 8);
        memcpy(utss+0x4c, &og_tss[cpu][2], 8);
        if(copyin(address, utss, sizeof(utss)) != sizeof(utss))
            failures++;
    }
    if(copyin(offsets.idt+1*16, og_idt1, sizeof(og_idt1)) != sizeof(og_idt1))
        failures++;
    if(copyin(offsets.idt+9*16, og_idt9, sizeof(og_idt9)) != sizeof(og_idt9))
        failures++;
    if(copyin(offsets.idt+179*16, og_idt179, sizeof(og_idt179)) != sizeof(og_idt179))
        failures++;
    if(failures)
        klog_printf("kstuff-ng: DIAG cleanup restore failures=%d\n", failures);
}"""

OLD_INIT = """int r0gdb_init(void* ds, int a, int b, uintptr_t c, uintptr_t d)
{
    master_fd = a;
"""
NEW_INIT = """int r0gdb_init(void* ds, int a, int b, uintptr_t c, uintptr_t d)
{
#if defined(KSTUFF_FW1400_ONLY) && KSTUFF_FW1400_ONLY
    // Fail before changing kernel-access state if firmware is not exactly 14.00.
    // This does not validate the firmware-specific offsets.
    if((r0gdb_get_fw_version() >> 16) != 0x1400)
        return -1;
#endif
    master_fd = a;
"""
OLD_VERSION = """    unsigned long size = sizeof(mib);
    unsigned int version = 0;
    sysctl(mib, 2, &version, &size, 0, 0);
    return version;
"""
NEW_VERSION = """    unsigned int version = 0;
    unsigned long size = sizeof(version);
    if(sysctl(mib, 2, &version, &size, 0, 0) != 0
       || size != sizeof(version))
        return 0;
    return version;
"""

def git_blob_sha(b: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(b)).encode("ascii") + b"\0" + b).hexdigest()

def transform(src: str) -> str:
    # Combine the earlier r0gdb_fw1400.py source fix in one pinned pass:
    # both patches otherwise require the same pristine Git blob.
    for label, before, after in (
        ("firmware gate", OLD_INIT, NEW_INIT),
        ("sysctl firmware query", OLD_VERSION, NEW_VERSION),
    ):
        if src.count(before) != 1 or after in src:
            raise ValueError(label + ": unexpected upstream or previously patched source")
        src = src.replace(before, after, 1)
    patches = {"gadget": NEW_GADGET, "setup": NEW_SETUP, "restore": NEW_RESTORE}
    if src.count(BEFORE_GLOBAL) != 1 or AFTER_GLOBAL in src:
        raise ValueError("unexpected/reapplied global state")
    for name, start, end in ANCHORS:
        if src.count(start) != 1 or src.count(end) != 1:
            raise ValueError(name + ": unexpected upstream anchors")
        a = src.index(start)
        b = src.index(end, a + len(start))
        if b < a:
            raise ValueError(name + ": invalid anchor order")
        src = src[:a] + patches[name] + src[b:]
    for label, before, after in (
        ("ROP CPU bounds", OLD_ROP_CPU, NEW_ROP_CPU),
        ("ROP stack-pointer bounds", OLD_ROP_STACK, NEW_ROP_STACK),
    ):
        if src.count(before) != 1 or after in src:
            raise ValueError(label + ": expected exactly one pristine ROP anchor")
        src = src.replace(before, after, 1)
    return src.replace(BEFORE_GLOBAL, AFTER_GLOBAL, 1)

def self_test() -> None:
    # Reproduce exact function adjacency including the signature used as an
    # end anchor of the preceding function.
    fixture = (
        BEFORE_GLOBAL + "\n"
        + ANCHORS[0][1] + "\nplaceholder\n}\n"
        + "static int find_current_tss_cpu(void)\n{\nplaceholder\n}\n"
        + ANCHORS[1][1] + "\nplaceholder\n}\n"
        + ANCHORS[2][1] + "\nplaceholder\n}\n"
        + ANCHORS[2][2] + "\n"
        + OLD_ROP_CPU + "\n" + OLD_ROP_STACK + "\n"
        + OLD_INIT + "\n" + OLD_VERSION
    )
    transformed = transform(fixture)
    assert "r0gdb_setup_poisoned" in transformed
    assert "r0gdb_original_tss" in transformed
    assert "rollback:" in transformed
    assert "sizeof(og_idt179)" in transformed
    assert "initialize_gadget_stack(gadget_stacks[cpu])" in transformed
    assert "size != sizeof(version)" in transformed
    assert "found >= R0GDB_CPU_COUNT" in transformed
    assert "0xffff800000002000" in transformed
    assert transformed.count("!= 0x1400") == 1
    try:
        transform(transformed)
        raise AssertionError("patch must reject a second application")
    except ValueError:
        pass
    print("PASS: pinned 14.00 firmware, TSS/IDT, and ROP preflight transformations")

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
    target = Path(args.repository) / "src/core/r0gdb.c"
    raw = target.read_bytes()
    actual = git_blob_sha(raw)
    if actual != EXPECTED_BLOB:
        raise SystemExit("Refusing unknown r0gdb.c blob: " + actual)
    output = transform(raw.decode("utf-8")).encode("utf-8")
    target.write_bytes(output)
    print("14.00-only TSS/IDT source patch applied")
    print("SHA-256:", hashlib.sha256(output).hexdigest())
    print("Not compiled; no PS5 hardware test")

if __name__ == "__main__":
    main()
