#!/usr/bin/env python3
"""Exit 0 = bug reproduced (set to 0 on ONE target says "for 0 entities"), 1 = correct, 2 = setup error."""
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
        s.cmd("scoreboard objectives add t dummy")
        s.cmd('summon minecraft:armor_stand 0 -60 0 {CustomName:"Tgt",Tags:["tgt"]}')
        sel = "@e[type=armor_stand,tag=tgt,limit=1]"
        res = {}
        for v in (1, 0, 0, 1, 0):  # repeat; control (1) interleaved
            out = [l for l in s.cmd(f"scoreboard players set {sel} t {v}") if l.startswith("System chat:")]
            print(f"value {v}: {out}")
            res.setdefault(v, []).append(" ".join(out))
except Exception as e:
    print("setup error:", e); sys.exit(2)
ctrl_ok = all("for 0 entities" not in m and "Set [t] for Tgt to 1" in m for m in res[1])
bug = all("for 0 entities to 0" in m for m in res[0])
print(f"control(1) normal={ctrl_ok}; value-0 shows 'for 0 entities'={bug}")
sys.exit(0 if (bug and ctrl_ok) else (2 if not res[1][0] else 1))
