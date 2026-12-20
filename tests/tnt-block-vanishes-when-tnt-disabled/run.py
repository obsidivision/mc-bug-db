#!/usr/bin/env python3
"""tnt-block-vanishes-when-tnt-disabled: with tnt_explodes off, TNT blocks caught in another blast vanish without a drop.

An end crystal is blown up next to a 3x3 patch of TNT blocks. With the rule on, the TNT is primed (the control).
With it off, the TNT should stay inert or drop as an item; the code predicts it disappears with neither.
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
"""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server


def count(s, selector):
    s.cmd(f"execute store result score #n t if entity {selector}")
    m = re.search(r"#n has (\d+)", " ".join(s.cmd("scoreboard players get #n t")))
    return int(m.group(1)) if m else -1


def trial(s, x, rule):
    s.cmd(f"gamerule tnt_explodes {str(rule).lower()}")
    s.cmd("kill @e[type=!player]")
    s.cmd(f"fill {x-1} -60 -1 {x+1} -60 1 minecraft:tnt")
    s.cmd(f"summon minecraft:end_crystal {x} -59 3 {{ShowBottom:0b}}")
    time.sleep(1)
    s.cmd(f"damage @e[type=end_crystal,limit=1,sort=nearest,x={x},y=-59,z=3] 1")
    time.sleep(0.5)  # the blast is immediate; primed TNT fuses are 10-30 ticks, so count before they go off
    tnt_blocks = s.count_blocks(x-1, -60, -1, x+1, -60, 1, "minecraft:tnt")
    primed = count(s, f"@e[type=tnt,x={x},y=-60,z=0,distance=..6]")
    items = count(s, f"@e[type=item,x={x},y=-60,z=0,distance=..8,nbt={{Item:{{id:\"minecraft:tnt\"}}}}]")
    return tnt_blocks, primed, items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--port", type=int, default=25744)
    a = ap.parse_args()
    try:
        s = Server(port=a.port, cache=a.server).start()
    except Exception as e:
        print("setup error:", e); return 2
    try:
        s.cmd("forceload add -16 -16 120 16"); time.sleep(2)
        s.cmd("scoreboard objectives add t dummy")
        off = [trial(s, 10 + 24 * i, False) for i in range(3)]
        on = trial(s, 90, True)
        for r in off:
            print(f"tnt_explodes false: TNT blocks left {r[0]}/9, primed TNT {r[1]}, TNT items {r[2]}")
        print(f"tnt_explodes true (control): TNT blocks left {on[0]}/9, primed TNT {on[1]}, TNT items {on[2]}")
        if on[1] <= 0:
            print("setup error: the blast did not reach the TNT in the control"); return 2
        lost = [9 - b for b, p, i in off]
        bug = all(l > 0 and p == 0 and i == 0 for l, (b, p, i) in zip(lost, off))
        print(f"TNT blocks destroyed with no primed TNT and no item: {lost}")
        print("BUG REPRODUCED" if bug else "behaviour correct / inconclusive")
        return 0 if bug else 1
    finally:
        s.stop()


if __name__ == "__main__":
    sys.exit(main())
