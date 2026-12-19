#!/usr/bin/env python3
"""List literal translation keys used in code that en_us.json does not define.

Usage: python3 tools/scans/missing_lang_keys.py ../mc-workbench/versions/26.4.1
Prints file:line and the key. The deprecated.json renames are applied first, as the game does.
Keys built at run time (prefix + id) are not checked; keys with a
translatableWithFallback fallback are marked, since they show the fallback instead of the raw key.
"""
import json, re, sys
from pathlib import Path

root = Path(sys.argv[1])
lang = json.loads((root / "jar_res/assets/minecraft/lang/en_us.json").read_text())
# The game applies deprecated.json at load: "removed" keys are dropped, "renamed" keys move to their new name.
dep = json.loads((root / "jar_res/assets/minecraft/lang/deprecated.json").read_text())
for k in dep["removed"]:
    lang.pop(k, None)
for old, new in dep["renamed"].items():
    if old in lang:
        lang[new] = lang.pop(old)
CALL = re.compile(r'\b(translatable|translatableEscape|translatableWithFallback)\(\s*"([a-z0-9_.\-]+)"')
for p in sorted((root / "src/net/minecraft").rglob("*.java")):
    for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
        for fn, key in CALL.findall(line):
            if key not in lang and not key.endswith("."):
                mark = " (has fallback)" if fn == "translatableWithFallback" else ""
                print(f"{p.relative_to(root / 'src/net/minecraft')}:{n}  {key}{mark}")
