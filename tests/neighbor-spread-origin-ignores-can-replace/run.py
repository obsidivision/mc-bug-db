#!/usr/bin/env python3
"""neighbor-spread-origin-ignores-can-replace: glowstone_extra overwrites a solid origin block and reports success.

Exit 0 = bug reproduced, 1 = correct, 2 = setup error. Uses the vanilla minecraft:glowstone_extra feature.
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

POS = [(200, 200), (232, 200), (264, 200), (200, 232), (232, 232)]
Y = 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--port", type=int, default=25742)
    a = ap.parse_args()
    try:
        s = Server(port=a.port, cache=a.server).start()
    except Exception as e:
        print("setup error:", e); return 2
    try:
        s.cmd("forceload add 180 180 280 250"); time.sleep(2)
        bug_cases, ctrl_cases = [], []
        for x, z in POS:
            # Bug case: a solid netherrack cube, origin in its middle.
            s.cmd(f"fill {x-3} {Y-3} {z-3} {x+3} {Y+3} {z+3} minecraft:netherrack")
            out = " ".join(l for l in s.cmd(f"place feature minecraft:glowstone_extra {x} {Y} {z}") if l.startswith("System chat:"))
            origin_glow = s.is_block(x, Y, z, "minecraft:glowstone")
            total = s.count_blocks(x-3, Y-3, z-3, x+3, Y+3, z+3, "minecraft:glowstone")
            bug_cases.append((out, origin_glow, total))
            # Control: air pocket under a netherrack ceiling, as the vanilla placement filter would pick.
            s.cmd(f"fill {x-8} {Y+10} {z-8} {x+8} {Y+24} {z+8} minecraft:air")
            s.cmd(f"fill {x-8} {Y+22} {z-8} {x+8} {Y+24} {z+8} minecraft:netherrack")
            outc = " ".join(l for l in s.cmd(f"place feature minecraft:glowstone_extra {x} {Y+21} {z}") if l.startswith("System chat:"))
            ctrl = s.count_blocks(x-8, Y+10, z-8, x+8, Y+21, z+8, "minecraft:glowstone")
            ctrl_cases.append((outc, ctrl))
        for b, c in zip(bug_cases, ctrl_cases):
            print(f"solid origin: {b[0]!r} origin_is_glowstone={b[1]} glowstone_in_cube={b[2]} | air control: {c[0]!r} glowstone={c[1]}")
        if not all(c[1] > 1 for c in ctrl_cases):
            print("setup error: the control did not grow a cluster"); return 2
        bug = all("Placed" in o and g and t == 1 for o, g, t in bug_cases)
        print("BUG REPRODUCED" if bug else "behaviour correct / inconclusive")
        return 0 if bug else 1
    finally:
        s.stop()


if __name__ == "__main__":
    sys.exit(main())
