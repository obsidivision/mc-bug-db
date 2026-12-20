#!/usr/bin/env python3
"""Exit 0 = bug reproduced (raw key test_instance_block.invalid_test shown), 1 = correct, 2 = setup error."""
import argparse, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness import Server

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25611)
a = ap.parse_args()
RAW = "test_instance_block.invalid_test"
try:
    with Server(port=a.port, cache=a.server) as s:
        s.forceload(0, 0); time.sleep(3)
        s.cmd("setblock 0 -60 0 minecraft:test_instance_block")
        data = " ".join(s.cmd("data get block 0 -60 0"))
        if "test_instance_block" not in data:
            print("setup error: block entity missing:", data); sys.exit(2)
        print("block data has no 'test' field:", "test:" not in data.replace("status", ""))
        outs = []
        for sub in ("runclosest", "resetclosest", "runthese", "resetthese"):
            lines = [l for l in s.cmd(f"execute positioned 0 -60 0 run test {sub}", settle=2) if l.startswith("System chat:")]
            print(f"test {sub}: {lines}")
            outs.append(" ".join(lines))
except Exception as e:
    print("setup error:", e); sys.exit(2)
seen = [RAW in o for o in outs]
print(f"raw key '{RAW}' shown in {sum(seen)}/{len(seen)} runs; expected text would be '[invalid]' (lang key test_instance_block.invalid)")
if not all("could not be found" in o for o in outs):
    print("setup error: missing-test error not produced"); sys.exit(2)
sys.exit(0 if all(seen) else 1)
