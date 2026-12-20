#!/usr/bin/env python3
"""pillar-cap-placed-without-pillar: single_block_pillar places its cap one block behind an unreplaceable origin.

Exit 0 = bug reproduced, 1 = behaves correctly, 2 = setup error.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

GLASS, GOLD = "minecraft:glass", "minecraft:gold_block"
PILLAR = {
    "type": "minecraft:single_block_pillar",
    "block": {"id": GLASS},
    "can_replace": {"type": "minecraft:matching_blocks", "blocks": "minecraft:air"},
    "direction": "down",
    "cap_feature": {"feature": {"type": "minecraft:simple_block", "to_place": {"id": GOLD}}, "placement": []},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server")
    ap.add_argument("--port", type=int, default=25622)
    a = ap.parse_args()
    pack = {"t": {"data/t/worldgen/feature/pillar.json": PILLAR}}
    try:
        s = Server(port=a.port, datapacks=pack, cache=a.server).start()
    except Exception as e:
        print("setup error:", e); return 2
    try:
        s.cmd("forceload add 190 190 260 260")
        Y = 100

        def cnt(ox, oz, y1, y2, blk, r=4):
            return s.count_blocks(ox-r, y1, oz-r, ox+r, y2, oz+r, blk)

        results = []
        for (ox, oz) in [(200, 200), (215, 205), (230, 220), (245, 235), (250, 250)]:
            # clear
            s.cmd(f"fill {ox-6} {Y-4} {oz-6} {ox+6} {Y+14} {oz+6} air")
            # BUG case: solid floor y<=Y (netherrack), origin = the solid block at Y, air above.
            s.cmd(f"fill {ox-6} {Y-4} {oz-6} {ox+6} {Y} {oz+6} netherrack")
            out = " ".join(s.cmd(f"place feature t:pillar {ox} {Y} {oz}"))
            ok = "fail" not in out.lower() and "could not" not in out.lower()
            gold = [(dy, s.is_block(ox, Y + dy, oz, GOLD)) for dy in range(-2, 4)]
            gold_y = [Y + dy for dy, g in gold if g]
            glass_n = cnt(ox, oz, Y-4, Y+14, GLASS)
            gold_n = cnt(ox, oz, Y-4, Y+14, GOLD)
            # CONTROL: air origin at Y+5 under a netherrack ceiling at Y+6, floor at Y
            s.cmd(f"fill {ox-6} {Y+1} {oz-6} {ox+6} {Y+14} {oz+6} air")
            s.cmd(f"fill {ox-6} {Y+6} {oz-6} {ox+6} {Y+8} {oz+6} netherrack")
            outc = " ".join(s.cmd(f"place feature t:pillar {ox} {Y+5} {oz}"))
            c_glass = [Y + dy for dy in range(1, 7) if s.is_block(ox, Y + dy, oz, GLASS)]
            c_gold = [Y + dy for dy in range(0, 8) if s.is_block(ox, Y + dy, oz, GOLD)]
            r = dict(origin=(ox, Y, oz), bug_feedback=out.strip(), bug_gold_y=gold_y, bug_gold_total=gold_n,
                     bug_glass_total=glass_n, ctrl_feedback=outc.strip(), ctrl_glass_y=c_glass, ctrl_gold_y=c_gold)
            print(r)
            results.append(r)
        # vanilla basalt_pillar at a solid origin vs control (informational)
        ox, oz = 215, 215
        s.cmd(f"fill {ox-8} {Y-4} {oz-8} {ox+8} {Y+14} {oz+8} air")
        s.cmd(f"fill {ox-8} {Y-4} {oz-8} {ox+8} {Y} {oz+8} netherrack")
        vout = " ".join(s.cmd(f"place feature minecraft:basalt_pillar {ox} {Y} {oz}"))
        v_cnt = s.count_blocks(ox-8, Y-4, oz-8, ox+8, Y+14, oz+8, "minecraft:basalt")
        s.cmd(f"fill {ox-8} {Y+1} {oz-8} {ox+8} {Y+14} {oz+8} air")
        s.cmd(f"fill {ox-8} {Y+8} {oz-8} {ox+8} {Y+10} {oz+8} netherrack")
        vc_out = " ".join(s.cmd(f"place feature minecraft:basalt_pillar {ox} {Y+7} {oz}"))
        vc_cnt = s.count_blocks(ox-8, Y+1, oz-8, ox+8, Y+14, oz+8, "minecraft:basalt")
        print("vanilla basalt_pillar at solid origin:", vout.strip(), "| basalt blocks:", v_cnt)
        print("vanilla basalt_pillar in air under ceiling:", vc_out.strip(), "| basalt blocks:", vc_cnt)
        bug = all(r["bug_glass_total"] == 0 and r["bug_gold_total"] == 1 and r["bug_gold_y"] == [r["origin"][1] + 1]
                  and r["ctrl_glass_y"] and r["ctrl_gold_y"] for r in results)
        print("positions:", len(results), "| BUG REPRODUCED" if bug else "| behaviour correct / inconclusive")
        return 0 if bug else 1
    finally:
        s.stop()


if __name__ == "__main__":
    sys.exit(main())
