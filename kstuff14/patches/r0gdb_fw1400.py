#!/usr/bin/env python3
"""Pinned, opt-in firmware-14.00 fixes for kstuff-ng src/core/r0gdb.c.

Fix the sysctl output-size contract, propagate failure as unknown version,
and reject non-14.00 firmware before initializing kernel-access state.
These changes are source-only: no published ELF has been rebuilt.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

UPSTREAM_COMMIT = "8823d2308273b7bfbac85cbf9fc6e7c2935ded5a"
ORIGINAL_GIT_BLOB = "f80571eaa7c048a1e1ae66ce24d3731fff8789cb"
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

def blob_sha(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()

def transform(src: str) -> str:
    for label, before, after in (
        ("firmware guard", OLD_INIT, NEW_INIT),
        ("sysctl output length and return check", OLD_VERSION, NEW_VERSION),
    ):
        if src.count(before) != 1:
            raise ValueError(f"{label}: expected one upstream anchor, got {src.count(before)}")
        if after in src:
            raise ValueError(f"{label}: patch already applied")
        src = src.replace(before, after, 1)
    return src

def self_test() -> None:
    fixture = "start\n" + OLD_INIT + "\n" + OLD_VERSION + "\nend\n"
    modified = transform(fixture)
    assert modified.count("!= 0x1400") == 1
    assert "unsigned long size = sizeof(version);" in modified
    assert "size != sizeof(version)" in modified
    try:
        transform(modified)
    except ValueError:
        pass
    else:
        raise AssertionError("Patch silently reapplied")
    print("PASS: fw14-only init and checked sysctl source transformations")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", nargs="?", help="Pinned kstuff-ng repository root")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.repository:
        parser.error("repository required")
    target = Path(args.repository) / "src/core/r0gdb.c"
    raw = target.read_bytes()
    sha = blob_sha(raw)
    if sha != ORIGINAL_GIT_BLOB:
        raise SystemExit("Unexpected upstream src/core/r0gdb.c blob: " + sha)
    patched = transform(raw.decode("utf-8")).encode("utf-8")
    target.write_bytes(patched)
    print("Applied firmware 14.00-only r0gdb source checks")
    print("Patched SHA-256:", hashlib.sha256(patched).hexdigest())
    print("Source only: not compiled or hardware-tested")

if __name__ == "__main__":
    main()
