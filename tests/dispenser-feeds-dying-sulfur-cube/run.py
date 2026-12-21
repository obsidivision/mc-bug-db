#!/usr/bin/env python3
"""Exit 0 = bug reproduced (dispenser equips a block into a DYING sulfur cube: planks consumed, block lost),
1 = correct (dying cube skipped), 2 = setup error."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25713)
ap.add_argument("--trials", type=int, default=3)
a = ap.parse_args()

def count(s, sel):
    out = " ".join(s.cmd(f"execute if entity {sel}"))
    m = re.search(r"count: (\d+)", out, re.I)
    return int(m.group(1)) if m else (0 if "failed" in out else 1)

def items_of(s, item):
    """number of item ENTITIES of this id near the rig"""
    return count(s, f"@e[type=minecraft:item,nbt={{Item:{{id:\"{item}\"}}}},x=0,y=-60,z=0,distance=..6]")

def disp_planks(s):
    out = " ".join(s.cmd("data get block 0 -60 0 Items[{id:\"minecraft:oak_planks\"}].count"))
    m = re.search(r"data: (\d+)", out)
    return int(m.group(1)) if m else 0

def fire(s, done):
    """Pulse the dispenser until done() says it fired (the scheduled tick is occasionally missed while stepping)."""
    for _ in range(4):
        s.cmd("setblock 0 -60 1 minecraft:redstone_block")
        s.cmd("tick step 6"); time.sleep(1.5)
        s.cmd("setblock 0 -60 1 minecraft:air")
        s.cmd("tick step 6"); time.sleep(1.5)            # let TRIGGERED reset
        if done():
            return
    raise RuntimeError("dispenser never fired: " + " | ".join(s.cmd("data get block 0 -60 0")) + " | " + " | ".join(s.cmd("execute if block 0 -60 0 minecraft:dispenser[triggered=true]")) + " | ".join(s.cmd("execute if block 0 -60 1 minecraft:redstone_block")) + " | ".join(s.cmd("data get block 0 -60 0 Items")) + str(s.cmd("tick query")))

def trial(s, dying):
    s.cmd("kill @e[type=minecraft:sulfur_cube]"); s.cmd("tick step 25"); time.sleep(2.5); s.cmd("kill @e[type=minecraft:item]")
    s.cmd("fill -3 -60 -3 4 -57 3 minecraft:air")
    s.cmd('setblock 0 -60 0 minecraft:dispenser[facing=east]{Items:[{Slot:0b,id:"minecraft:dirt",count:1}]}')
    s.cmd('summon minecraft:sulfur_cube 1.5 -60 0.5 {NoAI:1b,Tags:["t"]}')
    s.cmd("tick step 3"); time.sleep(1)
    sel = "@e[type=minecraft:sulfur_cube,tag=t,limit=1]"
    if count(s, "@e[type=minecraft:sulfur_cube,tag=t]") != 1:
        raise RuntimeError("cube not spawned")
    fire(s, lambda: "dirt" not in " ".join(s.cmd("data get block 0 -60 0 Items")))  # feed dirt by dispenser: equipItem marks it as a guaranteed drop, like a player feeding it
    body = " ".join(s.cmd(f"data get entity {sel} equipment.body"))
    if "dirt" not in body:
        raise RuntimeError("cube did not swallow dirt: " + body)
    s.cmd('item replace block 0 -60 0 container.0 with minecraft:oak_planks 5')
    if disp_planks(s) != 5:
        raise RuntimeError("dispenser not refilled")
    dirt_loot = 0
    if dying:
        s.cmd(f"kill {sel}"); s.cmd("tick step 2"); time.sleep(1)
        dirt_loot = items_of(s, "minecraft:dirt")   # death loot already on the ground
        if count(s, "@e[type=minecraft:sulfur_cube,tag=t]") != 0:
            raise RuntimeError("cube not dying")
    fire(s, lambda: disp_planks(s) < 5)
    r = dict(dying=dying, planks_left_in_dispenser=disp_planks(s), dirt_items_before_second_fire=dirt_loot)
    r["body_slot_while_alive"] = re.sub(r"System chat: .*data: ", "", " ".join(s.cmd(f"data get entity {sel} equipment.body")))[:60] if not dying else "n/a (dying, invisible to @e)"
    s.cmd("tick step 40"); time.sleep(3)   # past the 20-tick death animation
    r["cube_exists_at_end"] = count(s, "@e[type=minecraft:sulfur_cube,tag=t]")
    r["plank_item_entities"] = items_of(s, "minecraft:oak_planks")
    r["dirt_item_entities"] = items_of(s, "minecraft:dirt")
    return r

try:
    ctrl, test = [], []
    for _ in range(a.trials):
        # a fresh server per repetition: after two dispenser cycles in one world the third never fired (harness quirk)
        with Server(port=a.port, cache=a.server) as s:
            s.forceload(0, 0); time.sleep(3); s.cmd("tick freeze")
            ctrl.append(trial(s, False)); print("control (alive cube):", ctrl[-1])
            test.append(trial(s, True)); print("dying cube          :", test[-1])
except Exception as e:
    print("setup error:", e); sys.exit(2)
# control: planks consumed (4 left), old dirt dropped, cube alive holding planks
ctrl_ok = all(r["planks_left_in_dispenser"] == 4 and r["cube_exists_at_end"] == 1 and r["plank_item_entities"] == 0 and r["dirt_item_entities"] == 1 for r in ctrl)
# bug: dying cube accepted a plank (4 left), no plank item was dropped by the fallback, nothing is left afterwards;
# if the dying cube were skipped, drop_item would put a plank on the ground instead (plank_item_entities == 1)
bug = all(r["planks_left_in_dispenser"] == 4 and r["cube_exists_at_end"] == 0 and r["plank_item_entities"] == 0 and r["dirt_items_before_second_fire"] == 1 for r in test)
print(f"control equips alive cube={ctrl_ok}; dying cube swallows plank and it is lost={bug}")
sys.exit(0 if (bug and ctrl_ok) else 1)
