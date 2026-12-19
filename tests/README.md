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
- A test that could crash or overload a server stays out of this repo: record only `result`, `date` and
  `shows`, keep the script private, and report the issue to Mojang privately. Such an entry cannot be `critical` here
  until the script can be committed.
