#!/usr/bin/env python3
"""conduit: an active conduit keeps (and damages) a target that was moved to the Nether near the same coordinates.
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
Stand-in for the player: a NoAI/NoGravity drowned (Enemy in water) with 1000 max health; no player needed."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25724)
ap.add_argument("--reps", type=int, default=3); ap.add_argument("--ticks", type=int, default=200)
a = ap.parse_args()
LIM = "x=0,y=0,z=0,distance=..500"   # @e is global across dimensions unless position-limited
NETHER = "execute in minecraft:the_nether run "
Y = 100
MOB = ('{NoAI:1b,NoGravity:1b,Silent:1b,PersistenceRequired:1b,Tags:["tgt"],Health:1000f,'
       'attributes:[{id:"minecraft:max_health",base:1000.0d}]}')

def health(s):
    out = " ".join(s.cmd("data get entity @e[tag=tgt,limit=1] Health"))
    m = re.search(r"data: ([\d.]+)f", out)
    return float(m.group(1)) if m else None

def has_target(s):
    out = " ".join(s.cmd(f"data get block 0 {Y} 0 Target"))
    return "data:" in out

def step(s, n):
    s.cmd(f"tick step {n}"); time.sleep(n / 20 * 0.2 + 1.2)

def trial(s, mode):
    s.cmd("kill @e[tag=tgt]"); step(s, 2)
    s.cmd(f"summon minecraft:drowned 4.5 {Y} 0.5 {MOB}")
    got = False
    for _ in range(4):
        step(s, 41)
        if has_target(s): got = True; break
    if not got: raise RuntimeError("conduit never acquired the drowned (conduit not active?)")
    h0 = health(s)
    x = 4.5 if mode != "nether_far" else 14.5       # 14.5 is >8 blocks from the conduit
    if mode != "ow":
        s.cmd(f"execute as @e[tag=tgt] in minecraft:the_nether run tp @s {x} {Y} 0.5")
        step(s, 5)
        ow = "Test passed" in " ".join(s.cmd(f"execute in minecraft:overworld if entity @e[tag=tgt,{LIM}]"))
        ne = "Test passed" in " ".join(s.cmd(f"execute in minecraft:the_nether if entity @e[tag=tgt,{LIM}]"))
        if ow or not ne: raise RuntimeError(f"target dimension wrong: overworld={ow} nether={ne}")
    h1 = health(s)
    step(s, a.ticks)
    h2 = health(s)
    return h0, h1, h2, has_target(s)

try:
    with Server(port=a.port, cache=a.server, props={"pause-when-empty-seconds": "-1"}) as s:
        s.cmd("forceload add -16 -16 16 16"); s.cmd(NETHER + "forceload add -16 -16 16 16"); time.sleep(6)
        s.cmd("difficulty normal"); s.cmd("tick freeze")
        s.cmd(f"fill -8 {Y-4} -8 8 {Y+4} 8 minecraft:glass")
        s.cmd(f"fill -7 {Y-3} -7 7 {Y+3} 7 minecraft:water")
        s.cmd(f"fill -2 {Y-2} -2 2 {Y+2} 2 minecraft:prismarine")
        s.cmd(f"fill -1 {Y-1} -1 1 {Y+1} 1 minecraft:water")
        s.cmd(f"setblock 0 {Y} 0 minecraft:conduit")
        s.cmd(NETHER + f"fill 2 {Y-3} -4 18 {Y+3} 4 minecraft:air")   # open room in the Nether so the mob is not stuck in rock
        step(s, 5)
        res = {"ow": [], "nether_near": [], "nether_far": []}
        for i in range(a.reps):
            for m in res:
                h0, h1, h2, t = trial(s, m)
                res[m].append((h0, h1, h2, t))
                print(f"rep {i} {m:12}: health before move={h0} right after move={h1} after {a.ticks} ticks={h2} "
                      f"(lost {None if h2 is None else h1 - h2}); conduit still has Target={t}")
except Exception as e:
    print("setup error:", e); sys.exit(2)
lost = lambda m: [r[1] - r[2] for r in res[m] if r[2] is not None]
ctrl_ok = all(l >= 4 for l in lost("ow")) and len(lost("ow")) == a.reps
far_ok = all(l == 0 for l in lost("nether_far")) and len(lost("nether_far")) == a.reps
bug = len(lost("nether_near")) == a.reps and all(l >= 4 for l in lost("nether_near"))
print(f"control overworld target damaged={ctrl_ok}; control far-away Nether target undamaged={far_ok}; "
      f"conduit damages target in the Nether at same coords={bug}")
sys.exit(2 if not ctrl_ok else (0 if bug else 1))
