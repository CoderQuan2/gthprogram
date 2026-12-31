#!/usr/bin/env python3
"""
CI Axiom & Static Verification Script for the GTH Lean 4 Suite.
Author: T. Abram

Usage:
  python3 scripts/verify_axioms.py           # Runs `lake env lean GTH/Audit.lean` if lake is installed,
                                             # otherwise falls back to static checks with exit code 2 (pending kernel check).
  python3 scripts/verify_axioms.py --static  # Runs static syntax / sorry / axiom / delimiter checks only.
"""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import sys

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

LEAN_FILES = [
    "GTH.lean",
    "GTH/Potential/Convexity.lean",
    "GTH/Variational/FaddeevBound.lean",
    "GTH/Algebra/Invariants.lean",
    "GTH/Topology/Helicity.lean",
    "GTH/Audit.lean",
]


def strip_lean_comments(src: str) -> str:
    """Remove `-- ...` line comments and nested `/- ... -/` block comments."""
    out = []
    i = 0
    n = len(src)
    depth = 0
    while i < n:
        if depth == 0 and src[i : i + 2] == "--":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if src[i : i + 2] == "/-":
            depth += 1
            i += 2
            continue
        if depth > 0 and src[i : i + 2] == "-/":
            depth -= 1
            i += 2
            continue
        if depth == 0:
            out.append(src[i])
        i += 1
    return "".join(out)


def check_delimiters(text: str, path: str) -> list[str]:
    errs = []
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {v: k for k, v in pairs.items()}
    stack = []
    for idx, ch in enumerate(text):
        if ch in pairs:
            stack.append((ch, idx))
        elif ch in closing:
            if not stack or stack[-1][0] != closing[ch]:
                errs.append(f"{path}: unmatched closing '{ch}' at char offset {idx}")
                return errs
            stack.pop()
    if stack:
        ch, idx = stack[-1]
        errs.append(f"{path}: unclosed '{ch}' at char offset {idx}")
    return errs


def check_import_order(raw: str, path: str) -> list[str]:
    """Fail if any Lean 4 module docstring (`/-!`), doc comment (`/--`), or
    non-comment token appears before an `import` line."""
    errs: list[str] = []
    i = 0
    n = len(raw)
    seen_non_import = False
    while i < n:
        ch = raw[i]
        if ch in " \t\r\n":
            i += 1
            continue
        if raw[i : i + 2] == "--":
            nl = raw.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        if raw[i : i + 2] == "/-":
            # In Lean 4, `/-!` and `/--` are NOT allowed before `import`.
            is_doc = raw[i : i + 3] in ("/-!", "/--")
            line_no = raw[:i].count("\n") + 1
            depth = 1
            i += 2
            while i < n and depth > 0:
                if raw[i : i + 2] == "/-":
                    depth += 1
                    i += 2
                elif raw[i : i + 2] == "-/":
                    depth -= 1
                    i += 2
                else:
                    i += 1
            if is_doc:
                seen_non_import = True
                # Only report if an import follows later
                if re.search(r"^\s*import\s+", raw[i:], re.MULTILINE):
                    errs.append(f"{path}:{line_no}: doc comment before `import` (move after imports)")
            continue
        # At start of a code line
        line_end = raw.find("\n", i)
        line_end = n if line_end == -1 else line_end
        line = raw[i:line_end]
        line_no = raw[:i].count("\n") + 1
        if re.match(r"import\s+", line):
            if seen_non_import:
                errs.append(f"{path}:{line_no}: `import` must appear before all commands/docstrings")
            i = line_end + 1
            continue
        seen_non_import = True
        i = line_end + 1
    return errs


def run_static_checks(root: pathlib.Path) -> tuple[bool, list[str]]:
    errors: list[str] = []
    declared_theorems: list[str] = []
    printed_axioms: set[str] = set()

    for rel in LEAN_FILES:
        p = root / rel
        if not p.exists():
            errors.append(f"Missing file: {rel}")
            continue
        raw = p.read_text(encoding="utf-8")
        code = strip_lean_comments(raw)

        # Lean 4 import ordering (forbid `/-!`, `/--`, or commands before `import`)
        errors.extend(check_import_order(raw, rel))

        # Delimiter balance
        errors.extend(check_delimiters(code, rel))

        # Forbidden tokens in code (outside comments)
        for tok, label in [
            (r"\bsorry\b", "sorry"),
            (r"\badmit\b", "admit"),
            (r"^\s*axiom\s+", "custom axiom declaration"),
            (r"\bunsafe\s+", "unsafe declaration"),
        ]:
            for m in re.finditer(tok, code, re.MULTILINE):
                line_no = code[: m.start()].count("\n") + 1
                errors.append(f"{rel}:{line_no}: forbidden {label}")

        # Collect theorems/lemmas & `#print axioms`
        if rel not in ("GTH.lean", "GTH/Audit.lean"):
            ns_match = re.search(r"^\s*namespace\s+([\w.]+)", code, re.MULTILINE)
            ns = ns_match.group(1) if ns_match else ""
            for m in re.finditer(r"^\s*theorem\s+(\w+)", code, re.MULTILINE):
                name = m.group(1)
                declared_theorems.append(f"{ns}.{name}" if ns else name)
        else:
            for m in re.finditer(r"^\s*#print\s+axioms\s+([\w.]+)", code, re.MULTILINE):
                printed_axioms.add(m.group(1))

    missing_audits = [t for t in declared_theorems if t not in printed_axioms]
    for t in missing_audits:
        errors.append(f"GTH/Audit.lean: missing `#print axioms {t}`")

    print(f"[STATIC] Files checked: {len(LEAN_FILES)}")
    print(f"[STATIC] Theorems declared: {len(declared_theorems)}")
    print(f"[STATIC] `#print axioms` entries: {len(printed_axioms)}")
    return (len(errors) == 0, errors)


def run_kernel_axiom_check(root: pathlib.Path) -> tuple[bool, list[str]]:
    errors: list[str] = []
    cmd = ["lake", "env", "lean", "GTH/Audit.lean"]
    print(f"[KERNEL] Running: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    stdout = proc.stdout + "\n" + proc.stderr
    print(stdout.strip())

    if proc.returncode != 0:
        errors.append(f"lake env lean exited with code {proc.returncode}")
        return False, errors

    # Parse every `'thm' depends on axioms: [a, b, c]` line
    pattern = re.compile(r"'([^']+)' depends on axioms: \[([^\]]*)\]")
    matches = list(pattern.finditer(stdout))
    if not matches:
        errors.append("No `#print axioms` output parsed from GTH/Audit.lean")
        return False, errors

    for m in matches:
        thm = m.group(1)
        ax_list = [a.strip() for a in m.group(2).split(",") if a.strip()]
        bad = [a for a in ax_list if a not in ALLOWED_AXIOMS]
        if bad:
            errors.append(f"{thm}: disallowed axioms {bad}")

    print(f"[KERNEL] Verified {len(matches)} theorem axiom reports.")
    return (len(errors) == 0, errors)


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    static_only = "--static" in sys.argv

    ok_static, static_errs = run_static_checks(root)
    if static_errs:
        print("\n[STATIC ERRORS]")
        for e in static_errs:
            print("  -", e)
    else:
        print("[STATIC] PASS (0 errors, 0 sorry, 0 custom axioms, full audit coverage).")

    if static_only:
        return 0 if ok_static else 1

    if shutil.which("lake") is None:
        print("[KERNEL] SKIPPED: `lake` / `lean` toolchain not found in PATH.")
        print("[KERNEL] Run this script on a machine with Lean 4 + Mathlib4 installed for kernel verification.")
        return 2 if ok_static else 1

    ok_kernel, kernel_errs = run_kernel_axiom_check(root)
    if kernel_errs:
        print("\n[KERNEL ERRORS]")
        for e in kernel_errs:
            print("  -", e)
        return 1

    print("[KERNEL] PASS: all theorems depend strictly on subset of [propext, Classical.choice, Quot.sound].")
    return 0 if ok_static else 1


if __name__ == "__main__":
    raise SystemExit(main())
