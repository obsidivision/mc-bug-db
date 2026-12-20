#!/usr/bin/env python3
"""Compare the arguments passed to Component.translatable("key", ...) with the placeholders en_us.json gives that key.

Usage: python3 tools/scans/translation_arg_count.py ../mc-workbench/versions/26.4.1 [--all]
Prints file:line, the key, how many arguments the code passes and how many placeholders the text uses.
FEWER means the text asks for an argument the code never passes; EXTRA (only with --all) means an argument is
ignored, which is often deliberate. Calls whose arguments are an array or a spread variable are skipped, and so
are keys built at run time. deprecated.json renames are applied first, as the game does.
"""
import json, re, sys
from pathlib import Path

root = Path(sys.argv[1])
show_extra = "--all" in sys.argv
lang = json.loads((root / "jar_res/assets/minecraft/lang/en_us.json").read_text())
dep = json.loads((root / "jar_res/assets/minecraft/lang/deprecated.json").read_text())
for k in dep["removed"]:
    lang.pop(k, None)
for old, new in dep["renamed"].items():
    if old in lang:
        lang[new] = lang.pop(old)

START = re.compile(r'\b(translatable|translatableEscape|translatableWithFallback)\(\s*"([a-z0-9_.\-]+)"')
PH = re.compile(r"%(?:(\d+)\$)?([sd%])")


def needed(text):
    """Number of arguments a format string consumes (positional %n$s counts as n)."""
    seq, top = 0, 0
    for idx, kind in PH.findall(text):
        if kind == "%":
            continue
        if idx:
            top = max(top, int(idx))
        else:
            seq += 1
    return max(seq, top)


def split_args(src, i):
    """Split the call's arguments starting just after its opening parenthesis; return (args, end) or None."""
    depth, cur, args, j = 0, [], [], i
    while j < len(src):
        c = src[j]
        if c in "\"'":
            q, k = c, j + 1
            if src.startswith('"""', j):
                k = src.index('"""', j + 3) + 3
                cur.append(src[j:k]); j = k; continue
            while k < len(src) and src[k] != q:
                k += 2 if src[k] == "\\" else 1
            cur.append(src[j:k + 1]); j = k + 1; continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                args.append("".join(cur).strip())
                return args, j
            depth -= 1
        elif c == "," and depth == 0:
            args.append("".join(cur).strip()); cur = []; j += 1; continue
        cur.append(c); j += 1
    return None


for p in sorted((root / "src/net/minecraft").rglob("*.java")):
    src = p.read_text(errors="replace")
    for m in START.finditer(src):
        fn, key = m.group(1), m.group(2)
        if key not in lang:
            continue
        res = split_args(src, src.index("(", m.start()) + 1)
        if not res:
            continue
        args = res[0][1:]
        if fn == "translatableWithFallback":
            args = args[1:]  # the first extra argument is the fallback text
        if any(a.startswith("new Object[") or "toArray(" in a or a in ("args", "arguments", "params", "objects") for a in args):
            continue
        need, have = needed(lang[key]), len([a for a in args if a])
        if have < need or (show_extra and have > need):
            line = src.count("\n", 0, m.start()) + 1
            tag = "FEWER" if have < need else "EXTRA"
            print(f"{tag}  {p.relative_to(root / 'src/net/minecraft')}:{line}  {key}  passes {have}, text uses {need}: {lang[key]!r}")
