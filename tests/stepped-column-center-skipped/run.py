#!/usr/bin/env python3
"""stepped-column-center-skipped: the centre stack of a stepped_column_cluster column is never placed.

Exit 0 = bug reproduced, 1 = behaves correctly, 2 = setup error.
Own data pack: cluster_reach 0 + column_count 1 puts the single column centre exactly on the origin.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

H = 4
GOLD = "minecraft:gold_block"


def feature(column_reach, cluster_reach=0):
    return {
        "type": "minecraft:stepped_column_cluster",
        "block": {"id": GOLD},
        "can_replace": {"type": "minecraft:matching_blocks", "blocks": "minecraft:air"},
        "continue_through": {"type": "minecraft:matching_blocks", "blocks": GOLD},
        "cannot_place_on": ["minecraft:bedrock"],
        "cluster_reach": cluster_reach, "column_count": 1, "column_reach": column_reach, "height": H,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--port", type=int, default=25621)
    a = ap.parse_args()
    pack = {"t": {f"data/t/worldgen/feature/r{r}.json": feature(r) for r in (0, 1, 2)}}
    try:
        s = Server(port=a.port, datapacks=pack, cache=a.server).start()
    except Exception as e:
        print("setup error:", e); return 2
    try:
        s.cmd("forceload add 190 190 260 260")
        s.cmd("gamerule random_tick_speed 0")
        Y = 100  # netherrack floor; origin one above

        def area(ox, oz):
            s.cmd(f"fill {ox-6} {Y-3} {oz-6} {ox+6} {Y+14} {oz+6} air")
            s.cmd(f"fill {ox-6} {Y-3} {oz-6} {ox+6} {Y} {oz+6} netherrack")

        def col(x, z):
            return s.count_blocks(x, Y + 1, z, x, Y + 14, z, GOLD)

        def place(f, x, z):
            out = " ".join(s.cmd(f"place feature t:{f} {x} {Y+1} {z}"))
            return "Placed" in out or "placed" in out.lower() and "fail" not in out.lower(), out

        res = {}
        origins = [(200, 200), (215, 205), (230, 220), (245, 235), (250, 250)]
        for (ox, oz) in origins:
            # A: reach 0
            area(ox, oz)
            ok0, out0 = place("r0", ox, oz)
            tot0 = s.count_blocks(ox-6, Y+1, oz-6, ox+6, Y+14, oz+6, GOLD)
            # B: reach 1 -> 3x3 grid of column heights
            area(ox, oz)
            ok1, out1 = place("r1", ox, oz)
            grid = [[col(ox+dx, oz+dz) for dx in (-1, 0, 1)] for dz in (-1, 0, 1)]
            centre1 = grid[1][1]
            ring1 = [grid[i][j] for i in range(3) for j in range(3) if (i, j) != (1, 1)]
            # C: reach 2 centre also missing, ring at distance 1 and 2 placed
            area(ox, oz)
            ok2, _ = place("r2", ox, oz)
            centre2 = col(ox, oz)
            ring2 = sum(col(ox+dx, oz+dz) > 0 for dx in range(-2, 3) for dz in range(-2, 3) if (dx, dz) != (0, 0))
            # D control: r1 at origin, then r2 at origin+2 whose reach-2 ring covers the first centre -> centre filled
            area(ox, oz)
            place("r1", ox, oz); place("r2", ox + 2, oz)
            centre_ctrl = col(ox, oz)
            res[(ox, oz)] = dict(r0_feedback=out0.strip(), r0_total=tot0, r1_feedback=out1.strip(), r1_grid=grid,
                                 r1_centre=centre1, r1_ring=ring1, r2_centre=centre2, r2_ring_cols=ring2,
                                 ctrl_overlap_centre=centre_ctrl)
            print((ox, oz), res[(ox, oz)])
        bug = all(r["r0_total"] == 0 and r["r1_centre"] == 0 and all(v > 0 for v in r["r1_ring"])
                  and r["r2_centre"] == 0 and r["ctrl_overlap_centre"] > 0 for r in res.values())
        print("positions:", len(res), "| BUG REPRODUCED" if bug else "| behaviour correct / inconclusive")
        return 0 if bug else 1
    finally:
        s.stop()


if __name__ == "__main__":
    sys.exit(main())
