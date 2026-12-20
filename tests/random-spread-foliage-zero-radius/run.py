#!/usr/bin/env python3
"""random-spread-foliage-zero-radius: a tree whose random-spread canopy has radius 0 throws when placed.

Exit 0 = bug reproduced (radius 0 fails with an error while radius 1 places), 1 = correct, 2 = setup error.
The feature is a small hand-written tree: straight oak trunk, random_spread_foliage_placer, no decorators.
"""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server


def tree(radius):
    return {
        "type": "minecraft:tree",
        "trunk_provider": {"id": "minecraft:oak_log", "properties": {"axis": "y"}},
        "trunk_placer": {"type": "minecraft:straight_trunk_placer", "base_height": 4, "height_rand_a": 0, "height_rand_b": 0},
        "foliage_provider": {"id": "minecraft:oak_leaves"},
        "foliage_placer": {"type": "minecraft:random_spread_foliage_placer", "radius": radius, "offset": 0,
                           "foliage_height": 2, "leaf_placement_attempts": 40},
        "minimum_size": {"type": "minecraft:two_layers_feature_size"},
        "decorators": [],
        "below_trunk_provider": {"id": "minecraft:dirt"},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--port", type=int, default=25741)
    a = ap.parse_args()
    pack = {"t": {"data/t/worldgen/feature/r0.json": tree(0), "data/t/worldgen/feature/r1.json": tree(1)}}
    try:
        s = Server(port=a.port, datapacks=pack, cache=a.server).start()
    except Exception as e:
        print("setup error:", e); return 2
    try:
        s.cmd("forceload add 0 0 160 0"); time.sleep(2)
        r0, r1 = [], []
        for i in range(5):
            x = 8 + i * 32  # flat grass at y -61; trees stand on it
            r0.append(" ".join(l for l in s.cmd(f"place feature t:r0 {x} -60 0") if l.startswith("System chat:")))
            r1.append(" ".join(l for l in s.cmd(f"place feature t:r1 {x} -60 16") if l.startswith("System chat:")))
        logs = sum(s.count_blocks(8 + i * 32, -60, 16, 8 + i * 32, -50, 16, "minecraft:oak_log") > 0 for i in range(5))
        print("radius 0:", r0)
        print("radius 1:", r1)
        print("radius-1 trees with a trunk:", logs, "of 5")
        if not all("Placed" in m for m in r1):
            print("setup error: the control tree did not place"); return 2
        bug = all("unexpected error" in m for m in r0)
        print("BUG REPRODUCED" if bug else "behaviour correct / inconclusive")
        return 0 if bug else 1
    finally:
        s.stop()


if __name__ == "__main__":
    sys.exit(main())
