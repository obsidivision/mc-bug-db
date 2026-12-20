#!/usr/bin/env python3
"""Exit 0 = bug reproduced (fuel with brewing_fuel uses=0 loses one item per tick), 1 = correct, 2 = setup error."""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25711)
a = ap.parse_args()

def stand(x, uses, brewable):
    fuel = '{Slot:4b,id:"minecraft:stick",count:64,components:{"minecraft:brewing_fuel":{uses:%d,speed_multiplier:1.0f}}}' % uses
    items = [fuel]
    if brewable:  # water bottle in slot 0 + nether wart ingredient -> awkward potion
        items += ['{Slot:0b,id:"minecraft:potion",count:1,components:{"minecraft:potion_contents":{potion:"minecraft:water"}}}',
                  '{Slot:3b,id:"minecraft:nether_wart",count:64}']
    return f'setblock {x} -60 0 minecraft:brewing_stand{{Items:[{",".join(items)}]}}'

def fuel_count(s, x):
    out = " ".join(s.cmd(f"data get block {x} -60 0 Items[{{Slot:4b}}].count"))
    m = re.search(r"has the following block data: (\d+)", out)
    return int(m.group(1)) if m else 0 if "Found no elements" in out else None

try:
    with Server(port=a.port, cache=a.server) as s:
        s.forceload(0, 0); time.sleep(3)
        s.cmd("tick freeze")
        cases = {"control uses=20, brewable": (20, True), "uses=0, brewable": (0, True),
                 "uses=0, nothing to brew": (0, False), "uses=-5, brewable": (-5, True)}
        res = {}
        for i, (name, (uses, brew)) in enumerate(cases.items()):
            x = i * 2
            out = s.cmd(stand(x, uses, brew))
            if fuel_count(s, x) != 64:
                print("setup error:", out); sys.exit(2)
            series = [64]
            for _ in range(6):
                s.cmd("tick step 1"); time.sleep(0.4)
                series.append(fuel_count(s, x))
            res[name] = series
            print(f"{name}: fuel count per tick {series}")
except Exception as e:
    print("setup error:", e); sys.exit(2)
ctrl = res["control uses=20, brewable"]
ctrl_ok = ctrl[-1] == 63
bug = all(res[k][-1] is not None and res[k][-1] < 64 - 3 for k in ("uses=0, brewable", "uses=0, nothing to brew", "uses=-5, brewable"))
print(f"control consumes exactly one={ctrl_ok}; zero/negative-uses fuel drains >3 items in 6 ticks={bug}")
sys.exit(0 if (bug and ctrl_ok) else 1)
