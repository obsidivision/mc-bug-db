#!/usr/bin/env python3
"""Exit 0 = bug reproduced (/tag <1 untagged entity> list says "no tags on the 0 entities"), 1 = correct, 2 = setup error."""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25611)
a = ap.parse_args()
try:
    with Server(port=a.port, cache=a.server) as s:
        s.forceload(0, 0); time.sleep(3)  # entities need a loaded chunk
        s.cmd('summon minecraft:armor_stand 0 -60 0 {CustomName:"Plain",Tags:["plain"]}')
        s.cmd('tag @e[type=armor_stand,tag=plain,limit=1] remove plain')
        s.cmd('summon minecraft:armor_stand 4 -60 0 {CustomName:"Tagged",Tags:["foo"]}')
        empty, tagged = [], []
        for _ in range(3):
            empty.append(" ".join(l for l in s.cmd("tag @e[type=armor_stand,name=Plain,limit=1] list") if l.startswith("System chat:")))
            tagged.append(" ".join(l for l in s.cmd("tag @e[type=armor_stand,name=Tagged,limit=1] list") if l.startswith("System chat:")))
except Exception as e:
    print("setup error:", e); sys.exit(2)
print("untagged single entity:", empty)
print("tagged single entity (control):", tagged)
ctrl_ok = all("Tagged has 1 tag(s): foo" in t for t in tagged)
bug = all("There are no tags on the 0 entities" in t for t in empty)
fixed = all("Plain has no tags" in t for t in empty)
print(f"control ok={ctrl_ok}; bug (0 entities msg)={bug}; expected single msg ('Plain has no tags')={fixed}")
sys.exit(0 if (bug and ctrl_ok) else (2 if not ctrl_ok else 1))
