#!/usr/bin/env python3
"""Exit 0 = bug reproduced (primed TNT sulfur cube vanishes silently when tnt_explodes is turned off mid-fuse),
1 = correct, 2 = setup error."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25712)
ap.add_argument("--trials", type=int, default=3)
a = ap.parse_args()

def n_entities(s, sel):
    out = " ".join(s.cmd(f"execute if entity {sel}"))
    return 0 if "Test failed" in out else int(re.search(r"Test passed, count: (\d+)", out).group(1)) if "count" in out else 1

def trial(s, x, rule_off):
    """Cube at (x,-60,0) with TNT; dirt witnesses 2 blocks away; returns observations."""
    tag = f"c{x}"
    s.cmd("kill @e[type=minecraft:item]"); s.cmd("kill @e[type=minecraft:sulfur_cube]")
    s.cmd(f"fill {x-8} -61 -8 {x+8} -61 8 minecraft:grass_block")
    s.cmd(f"fill {x-8} -60 -8 {x+8} -50 8 minecraft:air")
    s.cmd(f'summon minecraft:sulfur_cube {x} -60 0 {{Tags:["{tag}"],NoAI:1b,equipment:{{body:{{id:"minecraft:tnt",count:1}}}}}}')
    for dx in (-2, 2):
        s.cmd(f"setblock {x+dx} -60 0 minecraft:dirt")
    pre = sum(s.is_block(x + dx, -60, 0, "minecraft:dirt") for dx in (-2, 2))
    if pre != 2:
        raise RuntimeError("witness dirt not placed")
    sel = f"@e[type=minecraft:sulfur_cube,tag={tag}]"
    if n_entities(s, sel) != 1:
        raise RuntimeError("cube did not spawn")
    s.cmd(f"setblock {x} -61 0 minecraft:redstone_block")  # powered position primes it
    primed_fuse = None
    for _ in range(20):   # real time, 20 ticks/s: wait until the cube reports a fuse
        time.sleep(0.25)
        m = re.search(r"entity data: (-?\d+)", " ".join(s.cmd(f"data get entity @e[type=minecraft:sulfur_cube,tag={tag},limit=1] fuse")))
        if m and int(m.group(1)) >= 0:
            primed_fuse = int(m.group(1)); break
    if primed_fuse is None:
        raise RuntimeError("cube not primed")
    time.sleep(1.5)       # fuse is 120 ticks = 6 s; turn the rule off while it is still burning (~4 s left)
    if rule_off:
        s.cmd("gamerule tnt_explodes false")
    for _ in range(40):   # wait up to 10 s for the cube to disappear
        time.sleep(0.25)
        if n_entities(s, sel) == 0:
            break
    time.sleep(1)
    s.cmd("gamerule tnt_explodes true")
    alive = n_entities(s, sel)
    items = n_entities(s, f"@e[type=minecraft:item,x={x},y=-60,z=0,distance=..8]")
    dirt = sum(s.is_block(x + dx, -60, 0, "minecraft:dirt") for dx in (-2, 2))
    return dict(fuse_after_5=primed_fuse, cube_alive=alive, item_entities=items, dirt_left_of_2=dirt)

try:
    with Server(port=a.port, cache=a.server) as s:
        [s.forceload(16 * i, 0) for i in range(5)]; time.sleep(3)
        ctrl, test = [], []
        for i in range(a.trials):
            ctrl.append(trial(s, 8, False)); print("control (rule on) :", ctrl[-1])
            test.append(trial(s, 8, True)); print("rule turned off  :", test[-1])
except Exception as e:
    print("setup error:", e); sys.exit(2)
ctrl_ok = all(r["cube_alive"] == 0 and r["dirt_left_of_2"] < 2 for r in ctrl)  # explosion happened, cube gone
bug = all(r["cube_alive"] == 0 and r["dirt_left_of_2"] == 2 and r["item_entities"] == 0 for r in test)
print(f"control explodes (dirt destroyed, cube gone)={ctrl_ok}; rule-off: cube gone, no explosion, no drop={bug}")
sys.exit(0 if (bug and ctrl_ok) else 1)
