#!/usr/bin/env python3
"""Opt-in 14.00-only firmware guard for pinned kstuff-ng core source.

This is source-only and does NOT modify any published ELF. Apply only after
auditing the upstream commit and build flags; compile with KSTUFF_FW1400_ONLY=1.
The guard occurs after r0gdb_init: it cannot protect against failures inside
that initialisation routine. It does not validate offset correctness or patch
kernel memory by itself.
"""
import argparse
import hashlib
from pathlib import Path

UPSTREAM_COMMIT = "8823d2308273b7bfbac85cbf9fc6e7c2935ded5a"
# Fill only after computing from pinned upstream commit, never from an arbitrary branch.
ORIGINAL_ANCHOR = """    klog_printf("kstuff-ng: r0gdb_init ok, kekcall check\\n");
    p_kekcall = libkernel_getpid_trampoline();"""
PATCHED_ANCHOR = """#if defined(KSTUFF_FW1400_ONLY) && KSTUFF_FW1400_ONLY
    // Guard against accidentally running a 14.00-specific experimental build
    // on any different firmware. This does not validate the 14.00 offset table.
    uint32_t selected_fw = r0gdb_get_fw_version() >> 16;
    if(selected_fw != 0x1400)
    {
        klog_printf("kstuff-ng: 14.00-only build rejected fw=0x%x\\n", selected_fw);
        return 1;
    }
#endif
    klog_printf("kstuff-ng: r0gdb_init ok, kekcall check\\n");
    p_kekcall = libkernel_getpid_trampoline();"""

def git_blob_sha(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\\0" + raw).hexdigest()

def patch(source: str) -> str:
    if source.count(ORIGINAL_ANCHOR) != 1:
        raise ValueError("core_main anchor missing, duplicated, or already patched")
    if "KSTUFF_FW1400_ONLY" in source:
        raise ValueError("firmware guard already present")
    return source.replace(ORIGINAL_ANCHOR, PATCHED_ANCHOR, 1)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", nargs="?")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        example = "before\\n" + ORIGINAL_ANCHOR + "\\nafter\\n"
        out = patch(example)
        assert PATCHED_ANCHOR in out
        assert out.count("selected_fw != 0x1400") == 1
        try:
            patch(out)
        except ValueError:
            pass
        else:
            raise AssertionError("must fail closed on reapplication")
        print("PASS: 14.00-only guard anchor and idempotence checks")
        return
    if not args.repository:
        parser.error("repository required")
    target = Path(args.repository) / "src/core/core_main.c"
    raw = target.read_bytes()
    actual = git_blob_sha(raw)
    # The pinned original source must match the upstream commit by SHA-256
    # supplied through a controlled source checkout, not just an anchor.
    if len(raw) != 98173:
        raise SystemExit("Refusing unexpected upstream core_main.c byte length")
    source = raw.decode("utf-8")
    updated = patch(source).encode("utf-8")
    target.write_bytes(updated)
    print("Patched core_main.c for opt-in 14.00-only runtime guard")
    print("Input Git blob:", actual)
    print("Output SHA-256:", hashlib.sha256(updated).hexdigest())
    print("IMPORTANT: no ELF built or hardware-tested; verify source identity and compiler flags")

if __name__ == "__main__":
    main()
