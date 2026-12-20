#!/usr/bin/env python3
"""dispenser-wolf-armor-never-equips: a dispenser cannot put wolf armor on a tamed adult wolf.

Control: the same dispenser puts iron horse armor on a tamed horse. Bug case: wolf armor aimed at a tamed adult wolf
is dropped as an item instead of equipped. Extra probe: an untamed baby wolf given CanPickUpLoot does get the armor,
which shows the gate is the loot flag, not ownership.
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
"""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25716)
a = ap.parse_args()

def left(s, item):
    out = " ".join(s.cmd(f'data get block 0 -60 0 Items[{{id:"{item}"}}].count'))
    m = re.search(r"data: (\d+)", out)
    return int(m.group(1)) if m else 0

def body(s, mob):
    out = " ".join(s.cmd(f"data get entity @e[type={mob},limit=1] equipment.body.id"))
    m = re.search(r'data: "([^"]+)"', out)
    return m.group(1) if m else None

def dropped(s, item):
    out = " ".join(s.cmd(f'execute if entity @e[type=minecraft:item,nbt={{Item:{{id:"{item}"}}}}]'))
    return "count" in out or "passed" in out.lower()

def run(s, mob, nbt, item):
    s.cmd("kill @e[type=!minecraft:player]"); s.cmd("tick step 2"); time.sleep(1); s.cmd("kill @e[type=minecraft:item]")
    s.cmd("fill -3 -61 -3 4 -61 3 minecraft:stone"); s.cmd("fill -3 -60 -3 4 -57 3 minecraft:air")
    s.cmd(f'setblock 0 -60 0 minecraft:dispenser[facing=east]{{Items:[{{Slot:0b,id:"{item}",count:1}}]}}')
    s.cmd(f"summon {mob} 1.5 -60 0.5 {nbt}")
    if left(s, item) != 1:
        raise RuntimeError("rig")
    for _ in range(4):
        s.cmd("setblock 0 -60 1 minecraft:redstone_block"); s.cmd("tick step 6"); time.sleep(1.5)
        s.cmd("setblock 0 -60 1 minecraft:air"); s.cmd("tick step 6"); time.sleep(1.5)
        if left(s, item) == 0:
            break
    else:
        raise RuntimeError("dispenser never fired")
    return dict(mob=mob, item=item, body=body(s, mob), dropped_as_item=dropped(s, item))

OWNER = "[I;11,22,33,44]"
try:
    with Server(port=a.port, cache=a.server) as s:
        s.forceload(0, 0); time.sleep(3); s.cmd("tick freeze")
        horse = run(s, "minecraft:horse", "{NoAI:1b,Tame:1b,Age:0}", "minecraft:iron_horse_armor"); print("control:", horse)
        wolf = run(s, "minecraft:wolf", "{NoAI:1b,Owner:%s,Age:0}" % OWNER, "minecraft:wolf_armor"); print("tamed adult wolf:", wolf)
        loot = run(s, "minecraft:wolf", "{NoAI:1b,Age:-24000,CanPickUpLoot:1b}", "minecraft:wolf_armor"); print("untamed baby wolf with CanPickUpLoot:", loot)
except Exception as e:
    print("setup error:", e); sys.exit(2)
ctrl_ok = horse["body"] == "minecraft:iron_horse_armor"
bug = wolf["body"] is None and wolf["dropped_as_item"]
print(f"control equips horse={ctrl_ok}; tamed wolf refused and armor dropped={bug}; loot-flag wolf equipped={loot['body'] == 'minecraft:wolf_armor'}")
if not ctrl_ok:
    sys.exit(2)
print("BUG REPRODUCED" if bug else "behaviour correct / inconclusive")
sys.exit(0 if bug else 1)
