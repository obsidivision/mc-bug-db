#!/usr/bin/env python3
"""squid-flees-other-dimension: a squid keeps fleeing from an attacker that is in the Nether when the
coordinates are within 10 blocks. Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
Stand-in for the player: a NoAI/NoGravity/Invulnerable pig used as the damage source (/damage ... by pig)."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25723)
ap.add_argument("--reps", type=int, default=6); ap.add_argument("--ticks", type=int, default=50)
ap.add_argument("--debug", action="store_true")
a = ap.parse_args()
LIM = "x=0,y=0,z=0,distance=..500"   # @e is global across dimensions unless position-limited
PIG = '{NoAI:1b,NoGravity:1b,Invulnerable:1b,Silent:1b,Tags:["atk"]}'
Y = 100  # water tank y 98..104 (overworld flat world is empty up there)

def pos(s, sel):
    out = " ".join(s.cmd(f"data get entity {sel} Pos"))
    m = re.search(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", out)
    return tuple(float(x) for x in m.groups()) if m else None

def count(s, dim, sel):
    out = " ".join(s.cmd(f"execute in minecraft:{dim} if entity {sel}"))
    return 1 if "Test passed" in out else 0

def trial(s, mode, ax):
    """mode: ow_near (attacker in overworld 4 blocks +x), nether_near (Nether, same coords), nether_far (Nether, 13 blocks)"""
    s.cmd("kill @e[type=squid]"); s.cmd("kill @e[tag=atk]")
    s.cmd(f'summon minecraft:squid 0.5 {Y+3} 0.5 {{Tags:["sq"],PersistenceRequired:1b,attributes:[{{id:"minecraft:knockback_resistance",base:1.0d}}]}}')
    s.cmd(f'summon minecraft:pig {ax} {Y+3} 0.5 {PIG}')
    if mode.startswith("nether"):
        s.cmd(f"execute as @e[tag=atk] in minecraft:the_nether run tp @s {ax} {Y+3} 0.5")
        s.cmd("tick step 5"); time.sleep(1.2)
        if not (count(s, "the_nether", f"@e[tag=atk,{LIM}]") == 1 and count(s, "overworld", f"@e[tag=atk,{LIM}]") == 0):
            raise RuntimeError("attacker not solely in the Nether")
    if count(s, "overworld", f"@e[tag=sq,{LIM}]") != 1: raise RuntimeError("squid not in overworld")
    out = " ".join(s.cmd("damage @e[tag=sq,limit=1] 0.5 minecraft:mob_attack by @e[tag=atk,limit=1]"))
    hb = " ".join(s.cmd("data get entity @e[tag=sq,limit=1] last_hurt_by_mob"))
    p0 = pos(s, "@e[tag=sq,limit=1]")
    if a.debug:
        for _ in range(a.ticks // 10):
            s.cmd("tick step 10"); time.sleep(1.2)
            print("   ", pos(s, "@e[tag=sq,limit=1]"), " ".join(s.cmd("data get entity @e[tag=sq,limit=1] Motion"))[-50:])
    else:
        s.cmd(f"tick step {a.ticks}"); time.sleep(a.ticks / 20 * 0.25 + 1.5)
    p1 = pos(s, "@e[tag=sq,limit=1]")
    return p0, p1, hb[-60:]

try:
    with Server(port=a.port, cache=a.server, props={"pause-when-empty-seconds": "-1"}) as s:
        s.cmd("forceload add -16 -16 16 16"); s.cmd("execute in minecraft:the_nether run forceload add -16 -16 16 16"); time.sleep(4)
        s.cmd("difficulty normal"); s.cmd("tick freeze")
        # sealed glass tank full of water so the squid stays put
        s.cmd(f"fill -12 {Y} -12 12 {Y+8} 12 minecraft:glass")
        s.cmd(f"fill -11 {Y+1} -11 11 {Y+7} 11 minecraft:water")
        s.cmd("tick step 3"); time.sleep(1)
        res = {"ow_near": [], "nether_near": [], "nether_far": []}
        for i in range(a.reps):
            for m, ax in (("ow_near", 4.5), ("nether_near", 4.5), ("nether_far", 13.5)):
                for _try in range(3):   # a squid that never ticked (displacement exactly 0) is a setup glitch: redo
                    p0, p1, hb = trial(s, m, ax)
                    if p0 != p1: break
                    print("  (squid did not tick, retrying)")
                if p0 is None or p1 is None: raise RuntimeError("squid missing")
                d = tuple(round(b - c, 2) for b, c in zip(p1, p0)); res[m].append(d)
                print(f"rep {i} {m:12} attacker x={ax}: squid displacement over {a.ticks} ticks = {d}   [{hb}]")
except Exception as e:
    print("setup error:", e); sys.exit(2)
mean = lambda m: sum(d[0] for d in res[m]) / len(res[m])
for m in res: print(f"{m:12} mean dx (attacker at +x, fleeing => negative) = {mean(m):+.2f}")
ctrl_ok = mean("ow_near") < -2 and mean("nether_far") > mean("ow_near") + 2
bug = mean("nether_near") < -2 and mean("nether_near") < mean("nether_far") - 2
print(f"control (same-dimension attacker flees, far attacker differs)={ctrl_ok}; squid flees Nether attacker={bug}")
sys.exit(2 if not ctrl_ok else (0 if bug else 1))
