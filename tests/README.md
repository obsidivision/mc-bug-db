# Automated tests

An entry can only have `risk: critical` (it may crash or break a server, or duplicate items) when a machine has
reproduced it. Put the test here and record the run in the entry:

```yaml
automated_test:
  script: tests/<entry-id>/run.py        # committed in this folder
  command: python3 tests/<entry-id>/run.py --server ../server-26.4.1
  result: pass                           # pass = the bug reproduced; fail = it did not
  date: 2026-12-19
  shows: 16 of 300 cross-dimension pearls spawned the endermite in the wrong dimension
```

`python3 scripts/dbtool.py check` rejects `critical` unless `result` is `pass` and `script` exists under `tests/`.

## What a test should do

- Run without a person: a headless 26.4.1 dedicated server on 127.0.0.1 in offline mode, or the game's own test
  framework, set up by the script.
- Set up the situation in `how_to_check`, repeat it enough times to rule out chance, and exit 0 only when the bug
  reproduces. Print the counts it measured.
- Download the server jar from Mojang's own manifest at run time. Never commit game files or decompiled code here.
- A test that could crash or overload a server stays out of this repo: record `script: private` with only `result`,
  `date` and `shows` (no `command`), keep the script private, and report the issue to Mojang privately. Such an entry
  cannot be `critical` here until the script can be committed.

## Shared harness

`tests/harness.py` starts a throwaway dedicated server: it downloads the 26.4.1 jar from Mojang's manifest (sha1
checked, cached in `--server DIR`, default `../server-26.4.1`), writes a superflat offline world on 127.0.0.1 with
optional data packs, runs console commands and returns what the server printed, then deletes the folder.

```python
from harness import Server
with Server(port=25611, datapacks={"t": {"data/t/worldgen/feature/x.json": {...}}}) as s:
    s.forceload(0, 0)
    lines = s.cmd("scoreboard players set @e[type=armor_stand,limit=1] t 0")   # "System chat: ..." lines
    s.is_block(0, -61, 0, "minecraft:grass_block")
```

It needs Java 25 (set `JAVA`, or it uses `../mc-workbench/tools/jdk-25`). Starting a server means accepting the
Minecraft EULA (https://aka.ms/MinecraftEULA); the harness writes `eula=true` in its throwaway folder. Give each test
run its own port when running several at once. Command feedback to the console is printed as `System chat: ...`.
