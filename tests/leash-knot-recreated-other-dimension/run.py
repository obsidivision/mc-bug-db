#!/usr/bin/env python3
"""leash-knot-recreated-other-dimension: a mob leashed to a fence that changes dimension makes a new leash knot at
the fence's coordinates in the new dimension, where there is no fence.

Near case: overworld fence at 0 98 0, pig leashed to it, pig moved to the Nether at the same spot (air there). A knot
appears in the Nether at 0 98 0 and the pig stays leashed to it until the knot's survival check removes it.
Far case: fence at 400 98 0, pig moved to the Nether at 50 97 0 (portal-style 1/8 scale). Then the Nether chunk at
400 0 is force-loaded and searched for a stray knot.
Moves use /tp across dimensions, which runs the same Entity.teleport path as portals.
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
"""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25718)
a = ap.parse_args()

def cnt(s, dim, x, sel, r=6):
    out = " ".join(s.cmd(f"execute in minecraft:{dim} positioned {x} 98 0 if entity @e[distance=..{r},{sel}]"))
    m = re.search(r"count: (\d+)", out, re.I)
    return int(m.group(1)) if m else 0

def block(s, dim, x):
    out = " ".join(s.cmd(f"execute in minecraft:{dim} if block {x} 98 0 #minecraft:fences"))
    return "passed" in out.lower()

def pig_leash(s):
    out = " ".join(s.cmd("execute in minecraft:the_nether positioned 2 97 0 run data get entity @e[distance=..3,type=minecraft:pig,limit=1] leash"))
    return "entity data" in out and "found no" not in out.lower()

def rig(s, x, nx):
    for d, y in (("overworld", 97), ("the_nether", 96)):
        s.cmd(f"execute in minecraft:{d} run fill {x-3} {y} -3 {x+3} 104 3 minecraft:air")
        s.cmd(f"execute in minecraft:{d} run fill {nx-3} {y} -3 {nx+3} 104 3 minecraft:air")
        s.cmd(f"execute in minecraft:{d} run fill {nx-3} 96 -3 {nx+3} 96 3 minecraft:netherrack")
    s.cmd(f"fill {x-3} 97 -3 {x+3} 97 3 minecraft:stone")
    s.cmd(f"setblock {x} 98 0 minecraft:oak_fence")
    s.cmd(f"summon minecraft:pig {x+2}.5 98 0.5 {{leash:[I;{x},98,0],PersistenceRequired:1b,Tags:[\"p{x}\"]}}")
    time.sleep(2)
    if cnt(s, "overworld", x, "type=minecraft:leash_knot") != 1:
        raise RuntimeError("knot never formed in the overworld")
    s.cmd(f"execute as @e[tag=p{x}] in minecraft:the_nether run tp @s {nx+2}.5 97 0.5")
    time.sleep(0.5)

try:
    with Server(port=a.port, cache=a.server, props={"pause-when-empty-seconds": "-1"}) as s:
        s.forceload(0, 0); s.cmd("forceload add 400 0")
        s.cmd("execute in minecraft:the_nether run forceload add 0 0"); s.cmd("execute in minecraft:the_nether run forceload add 50 0")
        time.sleep(3)
        rig(s, 0, 0)
        near = dict(nether_knot=cnt(s, "the_nether", 0, "type=minecraft:leash_knot"), fence_in_nether=block(s, "the_nether", 0),
                    pig_leashed=pig_leash(s))
        time.sleep(8)
        near["nether_knot_after_8s"] = cnt(s, "the_nether", 0, "type=minecraft:leash_knot")
        near["lead_items_after_8s"] = cnt(s, "the_nether", 0, 'type=minecraft:item,nbt={Item:{id:"minecraft:lead"}}')
        print("near:", near)
        rig(s, 400, 50)
        time.sleep(2)
        s.cmd("execute in minecraft:the_nether run forceload add 400 0"); time.sleep(3)
        far = dict(stray_knot_at_overworld_coords=cnt(s, "the_nether", 400, "type=minecraft:leash_knot"),
                   lead_items_near_pig=cnt(s, "the_nether", 52, 'type=minecraft:item,nbt={Item:{id:"minecraft:lead"}}'))
        print("far:", far)
except Exception as e:
    print("setup error:", e); sys.exit(2)
bug = near["nether_knot"] == 1 and not near["fence_in_nether"]
print(f"knot made in the Nether with no fence there={bug}")
print("BUG REPRODUCED" if bug else "behaviour correct / inconclusive")
sys.exit(0 if bug else 1)
