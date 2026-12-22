#!/usr/bin/env python3
"""Small fail-closed diagnostic-only hardening patch for mja00/kstuff-ng.

Applies exclusively to src/main.c from upstream commit
8823d2308273b7bfbac85cbf9fc6e7c2935ded5a.

Changes do NOT touch trap handling, kernel patches, offsets, FPKG/FSELF
emulation, payload startup, or kernel hooks. They are strictly diagnostics:
  1. Refuse non-kernel-half thread pointers in the status reporter,
     as proposed in mja00/kstuff-ng pull request #2 (unmerged).
  2. Handle partial/failed diagnostic log writes and fsync errors, recording
     a dropped-buffer count instead of reporting a false successful drain.
  3. Bound the diagnostics queue copy using subtraction instead of potentially
     overflowing size_t addition; refuse corrupt queue lengths.

Refuses unknown source revisions or missing/duplicated anchor sequences.
It does not assert any runtime stability improvement; on-device testing is
still necessary.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import hashlib
import sys

UPSTREAM_COMMIT = "8823d2308273b7bfbac85cbf9fc6e7c2935ded5a"
SOURCE_GIT_BLOB_SHA = "6e448b6eea909ae8c7ca5d1ec364f78a1b0508db"

# Source fragments are strict: if upstream changes, re-audit before applying.
OLD_QUEUE = """    if(q->len + n <= sizeof(q->buf))
    {
        memcpy(q->buf + q->len, s, n);
        q->len += n;
    }
    else
        __atomic_add_fetch(&q->dropped, 1, __ATOMIC_RELAXED);
"""
NEW_QUEUE = """    // Keep queue bounds valid even when n is very large or state is corrupted.
    if(q->len <= sizeof(q->buf) && n <= sizeof(q->buf) - q->len)
    {
        memcpy(q->buf + q->len, s, n);
        q->len += n;
    }
    else
        __atomic_add_fetch(&q->dropped, 1, __ATOMIC_RELAXED);
"""

OLD_INCLUDE = "#include <fcntl.h>\n#include <stdarg.h>\n"
NEW_INCLUDE = "#include <fcntl.h>\n#include <errno.h>\n#include <stdarg.h>\n"

OLD_THREAD = """        // Thread structs come from a type-stable zone, so a stale td still reads as a thread.
        if(td && (status_copyout(td + TD_STATE, &td_state, sizeof(td_state))
"""
NEW_THREAD = """        // Never try to read non-canonical/non-kernel-half thread addresses.
        // This is a diagnostic relay only; it must not create a new panic.
        // Matches the scope pointer guard proposed upstream in PR #2.
        if(td && (td >> 48) != 0xffff)
            continue;
        // Thread structs come from a type-stable zone, so a stale td still reads as a thread.
        if(td && (status_copyout(td + TD_STATE, &td_state, sizeof(td_state))
"""

OLD_LOG = """        if(fd < 0)
            fd = open("/data/kstuff_p3.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
        if(fd < 0)
            continue;
        uint64_t start = p3_now_ms();
        write(fd, batch, len);
        fsync(fd);
        __atomic_add_fetch(&s_p3_file.drained, 1, __ATOMIC_RELAXED);
        uint64_t took = p3_now_ms() - start;
"""

NEW_LOG = """        if(fd < 0)
            fd = open("/data/kstuff_p3.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
        if(fd < 0)
        {
            // The drained batch could not be persisted. Do not count it as saved.
            __atomic_add_fetch(&s_p3_file.dropped, 1, __ATOMIC_RELAXED);
            continue;
        }
        uint64_t start = p3_now_ms();
        size_t remaining = len;
        const char* cursor = batch;
        int persisted = 1;
        unsigned interrupts = 0;
        while(remaining)
        {
            ssize_t n = write(fd, cursor, remaining);
            // Retry transient EINTR only a bounded number of times.
            if(n < 0 && errno == EINTR && interrupts++ < 3)
                continue;
            if(n <= 0)
            {
                persisted = 0;
                break;
            }
            cursor += n;
            remaining -= (size_t)n;
        }
        if(persisted && fsync(fd) != 0)
            persisted = 0;
        if(persisted)
            __atomic_add_fetch(&s_p3_file.drained, 1, __ATOMIC_RELAXED);
        else
        {
            // Close and reopen on the next batch. Avoid recursive logging here.
            __atomic_add_fetch(&s_p3_file.dropped, 1, __ATOMIC_RELAXED);
            close(fd);
            fd = -1;
        }
        uint64_t took = p3_now_ms() - start;
"""

PATCHES = [
    ("overflow-safe diagnostic queue", OLD_QUEUE, NEW_QUEUE),
    ("errno include", OLD_INCLUDE, NEW_INCLUDE),
    ("kernel thread-pointer guard", OLD_THREAD, NEW_THREAD),
    ("bounded write/fsync error handling", OLD_LOG, NEW_LOG),
]

def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def transform(source: str) -> str:
    for label, old, new in PATCHES:
        if source.count(old) != 1:
            raise ValueError(f"{label}: expected 1 original anchor, found {source.count(old)}")
        if new in source:
            raise ValueError(f"{label}: patch already applied")
        source = source.replace(old, new, 1)
    return source

def self_test() -> None:
    fixture = "BEFORE\n" + "\n".join(old for _,old,_ in PATCHES) + "\nAFTER\n"
    changed = transform(fixture)
    for label, old, new in PATCHES:
        assert changed.count(new) == 1, label
        # The pointer-guard replacement intentionally embeds its original
        # status_copyout anchor, so test the complete new sequence instead.
        if label != "kernel thread-pointer guard":
            assert changed.count(old) == 0, label
    try:
        transform(changed)
    except ValueError:
        pass
    else:
        raise AssertionError("Patch must not be silently reapplied")
    assert changed.startswith("BEFORE\n") and changed.endswith("\nAFTER\n")
    print("PASS: 4 fail-closed source patch checks")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", nargs="?", help="Cloned kstuff-ng root")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.repository:
        parser.error("repository path required")
    main_c = Path(args.repository) / "src" / "main.c"
    raw = main_c.read_bytes()
    actual = git_blob_sha(raw)
    if actual != SOURCE_GIT_BLOB_SHA:
        raise SystemExit("Refusing unknown src/main.c Git blob: " + actual)
    source = raw.decode("utf-8")
    patched = transform(source).encode("utf-8")
    main_c.write_bytes(patched)
    print("PASS: patched four diagnostic-only cases, upstream blob verified")
    print("New source SHA256:", hashlib.sha256(patched).hexdigest())
    print("No changes to kernel hook algorithms, FPKG/FSELF, firmware offsets or loader")

if __name__ == "__main__":
    main()
