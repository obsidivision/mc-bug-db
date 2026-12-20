#!/usr/bin/env python3
"""goal-targets: a goal-based mob (zombie, HurtByTargetGoal) adopts and chases a last attacker that is in the Nether.
Exit 0 = bug reproduced (zombie targets/walks toward an attacker in another dimension), 1 = correct, 2 = setup error.
Stand-in for the player: a NoAI pig whose UUID is written to the zombie's last_hurt_by_mob NBT."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25725)
ap.add_argument("--reps", type=int, default=4); ap.add_argument("--ticks", type=int, default=100)
a = ap.parse_args()
LIM = "x=0,y=0,z=0,distance=..500"   # @e is global across dimensions unless position-limited
NETHER = "execute in minecraft:the_nether run "
Y = 100
# zombie: follow_range 5 so that a 12-block-away attacker is out of range (far control)
ZOMBIE = ('{PersistenceRequired:1b,Silent:1b,Tags:["z"],attributes:[{id:"minecraft:follow_range",base:5.0d}]}')
PIG = ('{NoAI:1b,NoGravity:1b,Silent:1b,PersistenceRequired:1b,Tags:["p"],Health:1000f,'
       'attributes:[{id:"minecraft:max_health",base:1000.0d},{id:"minecraft:knockback_resistance",base:1.0d}]}')

def num(s, sel, path, rx):
    out = " ".join(s.cmd(f"data get entity {sel} {path}"))
    m = re.search(rx, out)
    return m

def pos(s, sel):
    m = num(s, sel, "Pos", r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]")
    return tuple(float(x) for x in m.groups()) if m else None

def step(s, n):
    s.cmd(f"tick step {n}"); time.sleep(n / 20 * 0.2 + 1.2)

def in_dim(s, dim, tag):
    return "Test passed" in " ".join(s.cmd(f"execute in minecraft:{dim} if entity @e[tag={tag},{LIM}]"))

def trial(s, mode):
    s.cmd("kill @e[tag=z]"); s.cmd("kill @e[tag=p]"); step(s, 2)
    px = 12.5 if mode == "nether_far" else 1.5
    s.cmd(f"summon minecraft:zombie -2.5 {Y+1} 0.5 {ZOMBIE}")
    s.cmd(f"summon minecraft:pig {px} {Y+1} 0.5 {PIG}")
    u = " ".join(s.cmd("data get entity @e[tag=p,limit=1] UUID"))
    m = re.search(r"\[I; (-?\d+), (-?\d+), (-?\d+), (-?\d+)\]", u)
    if not m: raise RuntimeError("no pig UUID")
    uuid = "[I;" + ",".join(m.groups()) + "]"
    if mode != "ow_near":
        s.cmd(f"execute as @e[tag=p] in minecraft:the_nether run tp @s {px} {Y+1} 0.5")
        step(s, 3)
        if in_dim(s, "overworld", "p") or not in_dim(s, "the_nether", "p"): raise RuntimeError("pig not solely in the Nether")
    else:
        step(s, 3)
    # make the pig the zombie's most recent attacker (UUID reference; found in any dimension)
    if mode != "no_attacker":
        s.cmd(f"data modify entity @e[tag=z,limit=1] last_hurt_by_mob set value {uuid}")
        s.cmd("data modify entity @e[tag=z,limit=1] ticks_since_last_hurt_by_mob set value 0")
    z0 = pos(s, "@e[tag=z,limit=1]"); h0 = num(s, "@e[tag=p,limit=1]", "Health", r"data: ([\d.]+)f")
    step(s, a.ticks)
    z1 = pos(s, "@e[tag=z,limit=1]"); h1 = num(s, "@e[tag=p,limit=1]", "Health", r"data: ([\d.]+)f")
    if None in (z0, z1) or h0 is None or h1 is None: raise RuntimeError("zombie or pig missing")
    return z1[0] - z0[0], float(h0.group(1)) - float(h1.group(1)), z1

try:
    with Server(port=a.port, cache=a.server, props={"pause-when-empty-seconds": "-1"}) as s:
        s.cmd("forceload add -16 -16 16 16"); s.cmd(NETHER + "forceload add -16 -16 16 16"); time.sleep(6)
        s.cmd("difficulty normal"); s.cmd("tick freeze")
        # enclosed stone room in the overworld (roof stops daylight burning), open air room in the Nether
        s.cmd(f"fill -4 {Y} -4 4 {Y+5} 4 minecraft:stone")
        s.cmd(f"fill -3 {Y+1} -3 3 {Y+4} 3 minecraft:air")
        s.cmd(NETHER + f"fill -6 {Y} -6 16 {Y+6} 6 minecraft:air")
        step(s, 5)
        res = {"ow_near": [], "nether_near": [], "nether_far": [], "no_attacker": []}
        for i in range(a.reps):
            for m in res:
                dx, dh, z1 = trial(s, m); res[m].append((dx, dh))
                print(f"rep {i} {m:12}: zombie moved dx={dx:+.2f} toward +x (pig side); pig health lost={dh}; zombie end pos={tuple(round(c,2) for c in z1)}")
except Exception as e:
    print("setup error:", e); sys.exit(2)
reach = lambda m: sum(1 for r in res[m] if r[0] >= 2.5)      # zombie arrived beside the pig's x coordinate
hits = lambda m: sum(1 for r in res[m] if r[1] > 0)
n = a.reps
for m in res: print(f"{m:12} reps where zombie reached the pig's coordinates={reach(m)}/{n}; reps where pig lost health={hits(m)}/{n}")
ctrl_ok = reach("ow_near") == n and hits("ow_near") == n and reach("nether_far") <= n // 2 and reach("no_attacker") <= n // 2 \
    and hits("nether_far") == 0 and hits("no_attacker") == 0
chase = reach("nether_near") == n
hurt = hits("nether_near") > 0
print(f"control ok={ctrl_ok}; zombie walks to a Nether attacker's coordinates={chase}; zombie damages the Nether attacker={hurt}")
sys.exit(2 if not ctrl_ok else (0 if chase else 1))
