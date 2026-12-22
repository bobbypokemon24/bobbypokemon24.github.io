#!/usr/bin/env python3
"""Offline structural audit of pinned PS5 firmware 14.00 offset/patch tables.

Inspects ONLY pinned mja00/kstuff-ng source files. It cannot establish that an
address is correct for a real retail PS5 kernel or ShellCore build.
No kernel code or ELF is executed or generated.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
from pathlib import Path
import re

PINNED = {
    "src/core/offsets/14_00.h": "c9c3a50122861943067b401def190a93fbf9aaf3",
    "src/core/offsets/offset_list.txt": "890e7806c449c00240ee336425f1f588bf08f27d",
    "src/core/shellcore_patches/14_00.h": "550753098db04d60c0f5dd41b0ffdfacf1ef3b36",
}
SHELLCORE_RETAIL_SHA256 = "0bedc8200120870cd55dfdd36e8cbba488b1a5b59f2f56d2b364ec6c9e49a619"
NEEDED_FIRST_CALL = (
    "idt", "tss_array", "pcpu_array", "doreti_iret", "add_rsp_iret",
    "rep_movsb_pop_rbp_ret", "malloc", "M_something", "sysents",
    "syscall_cfi_table_jmp_int3",
)
INVENTORY_PATTERN = re.compile(
    r"^(KDATA_OFFSET|OPTIONAL_KDATA_OFFSET|ABSOLUTE_OFFSET)\((\w+)\)$", re.M
)
DEFINE_PATTERN = re.compile(r"^DEF\((\w+),\s*(.*?)\)$", re.M)
PATCH_PATTERN = re.compile(
    r'\{\s*(0x[0-9a-fA-F]+)\s*,\s*"((?:\\x[0-9a-fA-F]{2})+)"\s*,\s*(\d+)\s*\}'
)

def git_blob_sha(raw: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()

def checked_files(root: Path) -> dict[str, str]:
    content = {}
    for file, expected_sha in PINNED.items():
        raw = (root / file).read_bytes()
        actual_sha = git_blob_sha(raw)
        if actual_sha != expected_sha:
            raise ValueError(f"{file}: unreviewed source blob {actual_sha}")
        content[file] = raw.decode("utf-8")
    return content

def evaluate(expr: str, symbols: dict[str, int]) -> int:
    """Evaluate only numeric literals, earlier names, +/- operators."""
    def walk(node: ast.AST) -> int:
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Name):
            if node.id not in symbols:
                raise ValueError(f"Unknown/out-of-order offset name: {node.id}")
            return symbols[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            val = walk(node.operand)
            return val if isinstance(node.op, ast.UAdd) else -val
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            a, b = walk(node.left), walk(node.right)
            return a + b if isinstance(node.op, ast.Add) else a - b
        raise ValueError(f"Disallowed/unknown offset expression: {expr}")
    return walk(ast.parse(expr, mode="eval").body)

def check_offsets(header: str, inventory: str) -> dict[str, int]:
    if "START_FW(1400)" not in header or "START_FW(1410)" in header:
        raise ValueError("Not exactly the expected 14.00 offset header")
    requested = INVENTORY_PATTERN.findall(inventory)
    definitions = DEFINE_PATTERN.findall(header)
    if not requested or not definitions:
        raise ValueError("No offset inventory/definitions")
    wanted = [name for _, name in requested]
    defined = [name for name, _ in definitions]
    if len(set(wanted)) != len(wanted) or len(set(defined)) != len(defined):
        raise ValueError("Repeated 14.00 offset symbol")
    if set(wanted) != set(defined):
        raise ValueError(f"Missing={set(wanted)-set(defined)} excess={set(defined)-set(wanted)}")
    symbols = {}
    for name, expression in definitions:
        value = evaluate(expression, symbols)
        if not -(1 << 31) <= value < (1 << 31):
            raise ValueError(f"{name} has unusual 32-bit offset delta: {value:#x}")
        symbols[name] = value
    for category, name in requested:
        value = symbols[name]
        if category != "OPTIONAL_KDATA_OFFSET" and value == 0:
            raise ValueError(f"Required kernel/symbol offset {name} is zero")
    for name in NEEDED_FIRST_CALL:
        if name not in symbols or symbols[name] == 0:
            raise ValueError(f"Missing early kernel-call offset: {name}")
    if symbols["add_rsp_iret"] != symbols["doreti_iret"] - 7:
        raise ValueError("add_rsp_iret not consistent with doreti_iret")
    return symbols

def check_shellcore(header: str) -> list[tuple[int, bytes]]:
    sha_match = re.search(r"Retail SceShellCore SHA-256:\s*([0-9a-f]{64})", header)
    if not sha_match or sha_match.group(1) != SHELLCORE_RETAIL_SHA256:
        raise ValueError("Unrecognized 14.00 retail ShellCore reference SHA")
    if "shellcore_patches_1400_retail" not in header:
        raise ValueError("Retail 14.00 patch table missing")
    block = header.split("shellcore_patches_1400_retail[]", 1)[1].split("};", 1)[0]
    sites = []
    for off, cbytes, size in PATCH_PATTERN.findall(block):
        offset = int(off, 16)
        raw = bytes.fromhex(cbytes.replace(r"\x", ""))
        if len(raw) != int(size):
            raise ValueError(f"ShellCore patch {offset:#x}: declared size {size}, actual {len(raw)}")
        sites.append((offset, raw))
    if not sites:
        raise ValueError("No 14.00 retail ShellCore patch sites parsed")
    sites.sort(key=lambda entry: entry[0])
    for prev, next_site in zip(sites, sites[1:]):
        if prev[0] + len(prev[1]) > next_site[0]:
            raise ValueError(f"Overlapping 14.00 ShellCore patches {prev[0]:#x}, {next_site[0]:#x}")
    return sites

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", type=Path, help="Checkout of pinned mja00/kstuff-ng")
    args = parser.parse_args()
    contents = checked_files(args.repository)
    offsets = check_offsets(
        contents["src/core/offsets/14_00.h"],
        contents["src/core/offsets/offset_list.txt"],
    )
    sites = check_shellcore(contents["src/core/shellcore_patches/14_00.h"])
    print(f"PASS: {len(offsets)} complete 14.00 offset definitions; "
          f"{len(sites)} non-overlapping retail ShellCore patch sites")
    for name in NEEDED_FIRST_CALL:
        print(f"  first-call symbol {name}: relative delta {offsets[name]:+#x}")
    print("LIMIT: structural source consistency only; no offset bytes checked against a PS5 image")

if __name__ == "__main__":
    main()
