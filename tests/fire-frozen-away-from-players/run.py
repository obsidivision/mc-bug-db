#!/usr/bin/env python3
"""fire-frozen-away-from-players: with no player within fire_spread_radius_around_player, fire never burns out.

Fire of age 5 standing on stone has nothing to burn, so its next tick should remove it. The server has no players,
so with the default radius (128) every fire is "away from players". Control: radius -1 (everywhere).
Exit 0 = bug reproduced, 1 = correct, 2 = setup error.
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

SPOTS = [(8 + 4 * i, -59, 8) for i in range(6)]


def run_case(s, radius, z):
    s.cmd(f"gamerule fire_spread_radius_around_player {radius}")
    for x, y, _ in SPOTS:
        s.cmd(f"fill {x-1} {y-1} {z-1} {x+1} {y-1} {z+1} minecraft:stone")
        s.cmd(f"setblock {x} {y} {z} minecraft:fire[age=5]")
    time.sleep(8)  # fire ticks every 30-40 game ticks; 8 s is about 4 ticks of each fire
    return sum(s.is_block(x, y, z, "minecraft:fire") for x, y, _ in SPOTS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--port", type=int, default=25743)
    a = ap.parse_args()
    try:
        s = Server(port=a.port, cache=a.server).start()
    except Exception as e:
        print("setup error:", e); return 2
    try:
        s.cmd("forceload add 0 0 40 40"); time.sleep(2)
        s.cmd("weather clear")
        left_default = run_case(s, 128, 8)
        left_everywhere = run_case(s, -1, 24)
        print(f"fires still burning after 8 s: radius 128, no player near = {left_default} of {len(SPOTS)}; "
              f"radius -1 = {left_everywhere} of {len(SPOTS)}")
        bug = left_default == len(SPOTS) and left_everywhere == 0
        print("BUG REPRODUCED" if bug else "behaviour correct / inconclusive")
        return 0 if bug else 1
    finally:
        s.stop()


if __name__ == "__main__":
    sys.exit(main())
