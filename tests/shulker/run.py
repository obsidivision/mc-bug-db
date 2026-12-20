#!/usr/bin/env python3
"""shulker: a shulker bullet keeps homing on a target that was moved to the Nether.
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
Stand-in for the player: an invulnerable NoAI/NoGravity pig, referenced by UUID in the bullet's Target NBT."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25721)
ap.add_argument("--reps", type=int, default=5); ap.add_argument("--ticks", type=int, default=80)
a = ap.parse_args()
LIM = "x=0,y=0,z=0,distance=..500"   # @e is global across dimensions unless position-limited
NETHER = "execute in minecraft:the_nether run "
PIG = "{NoAI:1b,NoGravity:1b,Invulnerable:1b,Silent:1b,Tags:[\"%s\"]}"

def uuid_of(s, tag):
    out = " ".join(s.cmd(f"data get entity @e[tag={tag},limit=1] UUID"))
    m = re.search(r"\[I; (-?\d+), (-?\d+), (-?\d+), (-?\d+)\]", out)
    if not m: raise RuntimeError(f"no UUID for {tag}: {out}")
    return "[I;" + ",".join(m.groups()) + "]"

def pos_of(s, sel, dim=""):
    out = " ".join(s.cmd(f"{dim}data get entity {sel} Pos"))
    m = re.search(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", out)
    return tuple(float(x) for x in m.groups()) if m else None

def trial(s, i, mode):
    """mode: none (no target), same (target in overworld), nether (target moved to Nether at same coords)."""
    tag, btag = f"t{mode}{i}", f"b{mode}{i}"
    s.cmd(f"summon minecraft:pig 20.5 70 0.5 {PIG % tag}")      # overworld first, so the UUID is stable
    tgt = ""
    if mode != "none":
        tgt = f",Target:{uuid_of(s, tag)}"
    if mode == "nether":
        s.cmd(f"execute as @e[tag={tag}] in minecraft:the_nether run tp @s 20.5 70 0.5")
        s.cmd("tick step 5"); time.sleep(1.5)     # let the old overworld copy be removed while ticking
        here = "".join(s.cmd(f"execute in minecraft:overworld if entity @e[tag={tag},x=0,y=0,z=0,distance=..500]"))
        there = "".join(s.cmd(f"execute in minecraft:the_nether if entity @e[tag={tag},x=0,y=0,z=0,distance=..500]"))
        ok = "Count: 1" in there and "Test failed" in here
        print(f"  pig dimension check: overworld='{here[-40:]}' nether='{there[-40:]}' -> ok={ok}")
        if not ok: raise RuntimeError("pig is not solely in the Nether")
    if mode == "none":
        s.cmd(f"kill @e[tag={tag}]")
    s.cmd(f"summon minecraft:shulker_bullet 0.5 70 0.5 {{Tags:[\"{btag}\"],Steps:1{tgt}}}")
    s.cmd(f"tick step {a.ticks}"); time.sleep(a.ticks / 20 * 0.2 + 1.5)
    p = pos_of(s, f"@e[tag={btag},limit=1]")
    s.cmd(f"kill @e[tag={tag}]"); s.cmd(f"{NETHER}kill @e[tag={tag}]"); s.cmd(f"kill @e[tag={btag}]")
    return p

try:
    with Server(port=a.port, cache=a.server, props={"pause-when-empty-seconds": "-1"}) as s:
        s.forceload(0, 0); s.cmd(NETHER + "forceload add 0 0"); time.sleep(3)
        s.cmd("difficulty normal"); s.cmd("tick freeze")
        res = {m: [] for m in ("none", "same", "nether")}
        for i in range(a.reps):
            for m in res:
                p = trial(s, i, m); res[m].append(p)
                print(f"rep {i} {m:6}: bullet end pos after {a.ticks} ticks = {p}")
except Exception as e:
    print("setup error:", e); sys.exit(2)
if any(p is None for v in res.values() for p in v):
    print("setup error: bullet missing (despawned/hit?)"); sys.exit(2)
avg = lambda m, k: sum(p[k] for p in res[m]) / len(res[m])
for m in res: print(f"{m:6} mean dx={avg(m,0)-0.5:+.2f} dy={avg(m,1)-70:+.2f} dz={avg(m,2)-0.5:+.2f}")
ctrl_ok = avg("same", 0) - 0.5 > 3 and abs(avg("none", 0) - 0.5) < 0.5   # same-dim homes toward +x; no target does not
bug = avg("nether", 0) - 0.5 > 3                                       # homes toward +x despite target in the Nether
print(f"control ok={ctrl_ok}; bullet homes toward Nether target={bug}")
sys.exit(2 if not ctrl_ok else (0 if bug else 1))
