#!/usr/bin/env python3
"""Host-only failure-injection checks for the *patched* PS5 14.00 r0gdb setup.

Extracts actual C functions from an already patched, pinned kstuff-ng checkout.
Mocks memory/device primitives. Never runs ELF code, kernel exploits or PS5 syscalls.
This is a structural/unit test of failure handling, not a kernel-safety proof.
"""
from __future__ import annotations
import argparse
import pathlib
import subprocess
import tempfile

GADGET = "static int initialize_gadget_stack(uint64_t gadget_stack)\n{"
SETUP = "static int r0gdb_setup(void)\n{"
RESTORE_VOID = "static void r0gdb_restore_gates(void)\n{"
RESTORE_INT = "static int r0gdb_restore_gates(void)\n{"
ROP = "static uint64_t rop_kfncall(uint64_t fn, const uint64_t* args)\n{"

def region(src: str, begin: str, end: str) -> str:
    if src.count(begin) != 1 or src.count(end) != 1:
        raise ValueError(f"missing/ambiguous function delimiters: {begin}")
    a = src.index(begin)
    b = src.index(end, a + len(begin))
    if b <= a:
        raise ValueError("invalid function order")
    return src[a:b]

PREFIX = r'''
#define KSTUFF_FW1400_ONLY 1
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>

enum { R0GDB_CPU_COUNT=16, R0GDB_GADGET_STACK_SIZE=2048, R0GDB_PCPU_STRIDE_7_PLUS=0x980 };
enum { TSS_BASE=0x100000, IDT_BASE=0x200000 };
static struct { uint64_t tss_array, idt, doreti_iret, add_rsp_iret, rep_movsb_pop_rbp_ret, pcpu_array; } offsets
   = { TSS_BASE, IDT_BASE, 0x7fff2000, 0x7fff2100, 0x7fff2200, 0x300000 };

static unsigned char tss[R0GDB_CPU_COUNT][0x68], original_tss[R0GDB_CPU_COUNT][0x68];
static unsigned char idt[180][16], original_idt[180][16];
static unsigned char gadget_pool[R0GDB_CPU_COUNT][R0GDB_GADGET_STACK_SIZE];
static unsigned char test_image[4096];

static int init_run, r0gdb_setup_poisoned;
static char og_idt1[16], og_idt9[16], og_idt179[16];
static uint64_t og_tss[R0GDB_CPU_COUNT][3], gadget_stacks[R0GDB_CPU_COUNT];
static char r0gdb_original_tss[R0GDB_CPU_COUNT][0x68];
static uint64_t kframe, uretframe, kstack, iret;

static int simulated_mlock_failure, simulated_bind_failure, simulated_cpu, simulated_cpu_second, cpu_lookup_count, allocation_idx;
static int fail_read_at, fail_write_at, fail_gadget_at, fail_restore_at;
static int lie_write_at;
static int reads, writes, gadget_writes, rop_executions;
static int write_failed_once, restore_failed_once;

struct regs {
    uint64_t rax, rip, rdi, rsi, rdx, rcx, r8, r9, rsp;
    uint32_t eflags;
};

static void require(int pass, const char* description) {
    if(!pass) {
        fprintf(stderr, "FAIL: %s (read=%d write=%d gadget=%d init=%d poison=%d)\n",
                description, reads, writes, gadget_writes, init_run, r0gdb_setup_poisoned);
        exit(1);
    }
}

static void* mapped(uint64_t addr, size_t n) {
    if(addr >= TSS_BASE && addr - TSS_BASE <= sizeof(tss)
       && n <= sizeof(tss) - (size_t)(addr-TSS_BASE))
       return (void*)((unsigned char*)tss + (size_t)(addr-TSS_BASE));
    if(addr >= IDT_BASE && addr - IDT_BASE <= sizeof(idt)
       && n <= sizeof(idt) - (size_t)(addr-IDT_BASE))
       return (void*)((unsigned char*)idt + (size_t)(addr-IDT_BASE));
    return NULL;
}
static ssize_t copyout(void* dst, uint64_t src, size_t n) {
    void* p = mapped(src,n);
    require(p != NULL, "copyout address mapped");
    ++reads;
    if(reads==fail_read_at) {
        size_t partial=n/2;
        memcpy(dst,p,partial);
        return (ssize_t)partial;
    }
    memcpy(dst,p,n);
    return (ssize_t)n;
}
static ssize_t copyin(uint64_t dst, const void* src, size_t n) {
    void* p = mapped(dst,n);
    require(p != NULL, "copyin address mapped");
    ++writes;
    if(writes==lie_write_at) {
        // Simulate an underlying write primitive incorrectly reporting success.
        return (ssize_t)n;
    }
    if(writes==fail_write_at && !write_failed_once) {
        write_failed_once=1;
        size_t partial=n/2;
        memcpy(p,src,partial);
        return (ssize_t)partial;
    }
    if(write_failed_once && writes==fail_restore_at && !restore_failed_once) {
        restore_failed_once=1;
        return -1;
    }
    memcpy(p,src,n);
    return (ssize_t)n;
}
static int kwrite20(uint64_t p, uint64_t a, uint64_t b, uint32_t c) {
    ++gadget_writes;
    if(gadget_writes==fail_gadget_at)
        return -1;
    // Mock gadget writes to the allocated memory; never dereference kernel pointers.
    uintptr_t base=(uintptr_t)&gadget_pool[0][0];
    uintptr_t end=(uintptr_t)&gadget_pool[R0GDB_CPU_COUNT-1][R0GDB_GADGET_STACK_SIZE-1] + 1;
    if(p < base || p >= end || (size_t)(end-p) < 20)
        return -1;
    unsigned char* out=(unsigned char*)(uintptr_t)p;
    memcpy(out,&a,8);
    memcpy(out+8,&b,8);
    memcpy(out+16,&c,4);
    return 0;
}
static uint64_t kmalloc(int n) {
    if(n!=R0GDB_GADGET_STACK_SIZE || allocation_idx >= R0GDB_CPU_COUNT)
        return 0;
    return (uint64_t)(uintptr_t)gadget_pool[allocation_idx++];
}
static int mlock(const void* p, size_t n) {
    (void)p; (void)n;
    return simulated_mlock_failure ? -1 : 0;
}
static int bind_to_some_cpu(int skip) {
    (void)skip;
    return simulated_bind_failure ? -1 : 0;
}
static int find_current_tss_cpu(void) {
    ++cpu_lookup_count;
    if(cpu_lookup_count>=2 && simulated_cpu_second!=-1000)
        return simulated_cpu_second;
    return simulated_cpu;
}
static void klog_printf(const char* format, ...) { (void)format; }
static int set_user_gsbase(uint64_t address) { (void)address; return 0; }
static void run_in_kernel_rop(struct regs* regs, uint64_t chain) {
    require(chain!=0, "ROP chain initialized");
    ++rop_executions;
    regs->rax=0xA55A;
}
static void reset(void) {
    init_run=0; r0gdb_setup_poisoned=0; simulated_mlock_failure=0;
    simulated_bind_failure=0; simulated_cpu=0; simulated_cpu_second=-1000; cpu_lookup_count=0; allocation_idx=0;
    fail_read_at=-1; fail_write_at=-1; fail_gadget_at=-1; fail_restore_at=-1;
    lie_write_at=-1;
    reads=0; writes=0; gadget_writes=0; rop_executions=0;
    write_failed_once=0; restore_failed_once=0;
    memset(gadget_stacks,0,sizeof(gadget_stacks));
    memset(gadget_pool,0,sizeof(gadget_pool));
    memset(r0gdb_original_tss,0,sizeof(r0gdb_original_tss));
    memset(og_tss,0,sizeof(og_tss));
    memset(test_image,0,sizeof(test_image));
    for(size_t i=0;i<sizeof(tss);i++) ((unsigned char*)tss)[i]=(unsigned char)((i*23+41)&255);
    for(size_t i=0;i<sizeof(idt);i++) ((unsigned char*)idt)[i]=(unsigned char)((i*17+7)&255);
    // The early-kfncall mocked ROP chain needs a plausible nonzero rsp0.
    uint64_t rsp0=UINT64_C(0xffff800000004000);
    memcpy(tss[0]+4,&rsp0,sizeof(rsp0));
    memcpy(original_tss,tss,sizeof(tss));
    memcpy(original_idt,idt,sizeof(idt));
}
static void unchanged(void) {
    require(memcmp(tss,original_tss,sizeof(tss))==0, "TSS restored to original");
    require(memcmp(idt,original_idt,sizeof(idt))==0, "IDT restored to original");
}
'''

TESTS = r'''
int main(void) {
    int count=0;
    reset();
    require(r0gdb_setup()==0, "success setup");
    require(init_run && !r0gdb_setup_poisoned, "success marks initialized");
    require(memcmp(tss, original_tss, sizeof(tss))!=0, "TSS gates modified on success");
    require(memcmp(idt, original_idt, sizeof(idt))!=0, "IDT gates modified on success");
    require(test_restore()==0, "TSS/IDT restoration returns success when verified");
    unchanged();
    ++count;

#if RESTORE_HAS_RESULT
    reset();
    require(r0gdb_setup()==0, "verified restore test setup");
    lie_write_at=20; // Setup writes 16 TSS + 3 IDT entries. First restoration silently no-ops.
    require(test_restore()!=0, "readback detects a false-successful restore write");
    require(r0gdb_setup_poisoned, "failed restore readback latches retry prohibition");
    require(memcmp(tss,original_tss,sizeof(tss))!=0, "fault model left TSS changed");
    ++count;

    reset();
    require(r0gdb_setup()==0, "verified restore short-read setup");
    fail_read_at=20; // 19 preflight reads; first restore copyout is short.
    require(test_restore()!=0, "short restoration read reports failure");
    require(r0gdb_setup_poisoned, "short restoration read blocks retry");
    ++count;
#endif

    reset();
    simulated_mlock_failure=1;
    require(r0gdb_setup()!=0, "mlock error rejects before writes");
    require(writes==0 && !init_run && !r0gdb_setup_poisoned, "mlock error did not mutate kernel");
    unchanged();
    ++count;

    reset();
    simulated_bind_failure=1;
    require(r0gdb_setup()!=0 && writes==0, "affinity error before writes");
    unchanged();
    ++count;

    reset();
    simulated_cpu=-1;
    require(r0gdb_setup()!=0 && writes==0, "missing CPU mapping before writes");
    unchanged();
    ++count;

    for(int fault=1;fault<=19;fault++) {
        reset();
        fail_read_at=fault;
        require(r0gdb_setup()!=0, "short preflight TSS/IDT read rejects setup");
        require(writes==0 && !init_run && !r0gdb_setup_poisoned, "preflight failure did not change kernel state");
        unchanged();
        ++count;
    }

    for(int fault=1;fault<=80;fault++) {
        reset();
        fail_gadget_at=fault;
        require(r0gdb_setup()!=0, "gadget write failure rejects setup");
        require(writes==0 && !init_run && !r0gdb_setup_poisoned, "gadget setup failure before TSS mutation");
        unchanged();
        ++count;
    }

    // Fail each TSS write and each IDT gate write, including partial transfers.
    for(int fault=1;fault<=19;fault++) {
        reset();
        fail_write_at=fault;
        require(r0gdb_setup()!=0, "partial TSS/IDT write reports failure");
        require(!init_run && r0gdb_setup_poisoned, "failed write latches setup as unsafe");
        unchanged();
        int prior=writes;
        require(r0gdb_setup()!=0 && writes==prior, "poison latch blocks repeat write");
        ++count;
    }

    reset();
    fail_write_at=17; // first IDT gate
    fail_restore_at=18; // first attempted IDT rollback fails too
    require(r0gdb_setup()!=0, "rollback failure still aborts");
    require(r0gdb_setup_poisoned && !init_run && restore_failed_once, "rollback failure remains latched");
    int before=writes;
    require(r0gdb_setup()!=0 && writes==before, "uncertain rollback cannot be retried");
    ++count;

    // CPU lookup may change between TSS setup and ROP entry. The
    // second lookup is intentionally invalid, without ever executing ROP.
    reset();
    simulated_cpu_second=16;
    uint64_t params[6]={0};
    require(rop_kfncall(0x1234,params)==0, "ROP rejects out-of-range second CPU lookup");
    require(rop_executions==0 && cpu_lookup_count>=2,
            "invalid CPU cannot reach the kernel-call ROP trampoline");
    ++count;

    reset();
    simulated_mlock_failure=1;
    require(rop_kfncall(0x1234,params)==0, "first kernel call blocked by failed preflight");
    require(rop_executions==0, "no kernel execution after preflight failure");
    simulated_mlock_failure=0;
    require(rop_kfncall(0x1234,params)==0xA55A, "first mocked kernel call reaches ROP stub after setup");
    require(rop_executions==1, "first mocked kernel call executed exactly once");
    ++count;

    // Invalid TSS RSP0 values must fail BEFORE choosing a ROP chain address.
    const uint64_t bad_rsp0[] = {
        0, 0x80002000ULL, 0x1000ULL, UINT64_C(0xffff800000000000),
        UINT64_C(0xffff7fffffffffff)
    };
    for(size_t i=0;i<sizeof(bad_rsp0)/sizeof(bad_rsp0[0]);i++) {
        reset();
        memcpy(tss[0]+4,&bad_rsp0[i],sizeof(bad_rsp0[i]));
        require(rop_kfncall(0x1234,params)==0, "ROP rejects invalid or underflowing kernel RSP0");
        require(rop_executions==0, "invalid RSP0 prevented kernel-call trampoline");
        ++count;
    }

    reset();
    fail_read_at=20; // 16 TSS + 3 IDT preflight reads, then RSP0
    require(rop_kfncall(0x1234,params)==0, "ROP rejects truncated TSS RSP0 copyout");
    require(rop_executions==0, "truncated RSP0 blocks kernel-call trampoline");
    ++count;

    printf("PASS: %d deterministic 14.00 r0gdb setup / first-call fault-injection cases\n",count);
    return 0;
}
'''

def run(patched_source: pathlib.Path) -> None:
    src = patched_source.read_text(encoding="utf-8")
    gadget = region(src, GADGET, "\nstatic int find_current_tss_cpu(void)")
    if RESTORE_INT in src:
        restore_signature, has_result = RESTORE_INT, True
    elif RESTORE_VOID in src:
        restore_signature, has_result = RESTORE_VOID, False
    else:
        raise ValueError("Missing known TSS/IDT restore signature")
    setup = region(src, SETUP, "\n" + restore_signature)
    restore = region(src, restore_signature, "\nstatic int set_user_gsbase(uint64_t base);")
    first_call = region(src, ROP, "\nvoid r0gdb_cleanup(void)")
    if "r0gdb_setup_poisoned" not in setup or "rollback:" not in setup:
        raise RuntimeError("Expected patched firmware 14.00 setup, not upstream implementation")
    if "size != sizeof(version)" not in src or "!= 0x1400" not in src:
        raise RuntimeError("Firmware 14.00 sysctl/gating patches absent")
    # Replace *only* the linker-provided image bounds with a deterministic host array.
    # All fault-prone TSS/IDT and ROP control flow remains original patched C.
    setup = setup.replace("_start", "test_image").replace("_end", "(test_image + sizeof(test_image))")
    if "_start" in setup or "_end" in setup:
        raise RuntimeError("Linker image substitution incomplete")
    wrapper = (
        "static int test_restore(void) { return r0gdb_restore_gates(); }\n"
        if has_result else
        "static int test_restore(void) { r0gdb_restore_gates(); return 0; }\n"
    )
    c_source = (
        ("#define RESTORE_HAS_RESULT %d\n" % int(has_result))
        + PREFIX + "\n" + gadget + "\n" + setup + "\n"
        + restore + "\n" + wrapper + first_call + "\n" + TESTS
    )
    with tempfile.TemporaryDirectory(prefix="fw1400-fault-") as tmp:
        src_file = pathlib.Path(tmp) / "harness.c"
        exe = pathlib.Path(tmp) / "test-harness"
        src_file.write_text(c_source)
        build = ["cc", "-std=gnu11", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
                 "-fno-omit-frame-pointer", "-fsanitize=address,undefined",
                 str(src_file), "-o", str(exe)]
        subprocess.run(build, check=True)
        subprocess.run([str(exe)], check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("patched_r0gdb", type=pathlib.Path)
    args = parser.parse_args()
    run(args.patched_r0gdb)
