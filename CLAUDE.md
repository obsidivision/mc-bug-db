# Working on this database with Claude Code

Goal: grow a large, trustworthy list of likely bugs in Minecraft Java 26.4.1, every claim backed by a `file:line`.

Other agents work on this repo too. Follow AGENTS.md for coordination: claim an area first, work on
`agent/claude/<topic>`, name batches `batches/YYYY-MM-DD-claude-<letter>.yaml`, and open a pull request.

## Setup
Clone [mc-workbench](https://github.com/obsidivision/mc-workbench) next to this repo and run `scripts/setup.sh 26.4.1`
(about 5 minutes). Use its `mc` CLI and follow its CLAUDE.md rules: cite, don't recall; narrow first, then read; use the
call graph for relationships. Never paste Mojang code into this repo: describe behaviour and cite lines.

## Adding a batch
1. Pick an area not yet covered (`grep -r "symbol:" bugs/` or read INDEX.md). Good sources: classes new since 1.21.11,
   the scans in `tools/scans/`, callers of risky APIs, and the `how_to_check` of existing audit entries.
2. Read the code with `mc ctx` / `mc def` / `mc show`. Only write `kind: bug` when the gap is visible in the code;
   otherwise `kind: audit`. Set `confidence: low` when it might be intended.
3. Write the entries as a YAML list in `batches/YYYY-MM-DD-x.yaml` (fields: see README; short keys allowed), then
   `python3 scripts/dbtool.py add batches/<file> --source claude-YYYY-MM-DD` and `python3 scripts/dbtool.py build`.
4. Commit the batch file, the new `bugs/` files, `INDEX.md` and `dist/` together.

## Rules
- Ids are short kebab-case and unique; the file lives in `bugs/<system-folder>/<id>.yaml`.
- Every evidence line has a path relative to `versions/26.4.1/src/net/minecraft/` (or `jar_res/...` for data) and lines.
- Check for an existing entry on the same symbol first; extend it rather than duplicating.
- `risk: critical` (may crash or break a server, or duplicate items) needs a passing automated test committed under
  `tests/` and recorded in `automated_test`; see tests/README.md. The build rejects it otherwise.
- Anything that lets a client crash or overload a server: describe the area only, no payloads, and mark it for
  private reporting to Mojang.
