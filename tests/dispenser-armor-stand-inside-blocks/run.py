#!/usr/bin/env python3
"""dispenser-armor-stand-inside-blocks: a dispenser facing a solid block still places an armor stand inside it.

Control: air in front, one stand placed and one item used. Bug case: stone and obsidian in front; the armor stand
item would refuse (it checks for room), but the dispenser spawns the stand inside the block and uses the item.
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
"""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25714)
a = ap.parse_args()

def count(s, sel):
    out = " ".join(s.cmd(f"execute if entity {sel}"))
    m = re.search(r"count: (\d+)", out, re.I)
    return int(m.group(1)) if m else (0 if "failed" in out else 1)

def stands(s):
    return count(s, "@e[type=minecraft:armor_stand,x=0,y=-60,z=0,distance=..5]")

def left(s):
    out = " ".join(s.cmd('data get block 0 -60 0 Items[{id:"minecraft:armor_stand"}].count'))
    m = re.search(r"data: (\d+)", out)
    return int(m.group(1)) if m else 0

def fire(s, n_before):
    for _ in range(4):
        s.cmd("setblock 0 -60 1 minecraft:redstone_block"); s.cmd("tick step 6"); time.sleep(1.5)
        s.cmd("setblock 0 -60 1 minecraft:air"); s.cmd("tick step 6"); time.sleep(1.5)
        if left(s) < n_before:
            return
    raise RuntimeError("dispenser never fired")

def run(s, front_block):
    s.cmd("kill @e[type=minecraft:armor_stand]"); s.cmd("tick step 2"); time.sleep(1)
    s.cmd("fill -3 -60 -3 4 -57 3 minecraft:air")
    s.cmd('setblock 0 -60 0 minecraft:dispenser[facing=east]{Items:[{Slot:0b,id:"minecraft:armor_stand",count:3}]}')
    if front_block:
        s.cmd(f"setblock 1 -60 0 {front_block}")
    if left(s) != 3:
        raise RuntimeError("rig")
    fire(s, 3)
    inside = count(s, "@e[type=minecraft:armor_stand,x=1.5,y=-60,z=0.5,distance=..0.6]")
    return dict(front=front_block or "air", stands_total=stands(s), stands_in_front_cell=inside, items_left=left(s))

try:
    with Server(port=a.port, cache=a.server) as s:
        s.forceload(0, 0); time.sleep(3); s.cmd("tick freeze")
        ctrl = run(s, None); print("control (air in front):", ctrl)
        blocked = [run(s, "minecraft:stone"), run(s, "minecraft:obsidian")]
        for b in blocked: print("blocked:", b)
except Exception as e:
    print("setup error:", e); sys.exit(2)
ctrl_ok = ctrl["stands_in_front_cell"] == 1 and ctrl["items_left"] == 2
inside = all(b["stands_in_front_cell"] == 1 and b["items_left"] == 2 for b in blocked)
print(f"control places a stand={ctrl_ok}; stand placed inside the solid block and item used={inside}")
if not ctrl_ok:
    sys.exit(2)
print("BUG REPRODUCED" if inside else "behaviour correct / inconclusive")
sys.exit(0 if inside else 1)
