# Minecraft 26.4.1 bug database

A growing, citation-backed list of places in Minecraft Java Edition **26.4.1** where bugs are likely or already
suspected. Every entry was found by reading the unobfuscated, decompiled game code with the
[mc-workbench](https://github.com/obsidivision/mc-workbench) toolkit, and every claim points at a `file:line` in that
decompiled tree. No Mojang code is stored here: entries cite locations and describe behaviour in prose.

- **[INDEX.md](INDEX.md)**: every entry in one table per game system, sorted by risk.
- **`bugs/<system>/<id>.yaml`**: one file per entry, the source of truth.
- **`dist/bugs.json`, `dist/bugs.csv`**: the whole database in one file, for scripts and spreadsheets.

It started as the 32 areas on the *Minecraft 26.4.1 bug-risk tracker* page (`source: tracker-v1`, with their original
ranking in `rank`) and is being expanded in batches (`source: claude-YYYY-MM-DD`).

## What an entry means

| field | meaning |
|---|---|
| `kind` | `bug`: a concrete code gap was found and the faulty behaviour is described. `audit`: a new, rewritten or fragile area worth testing; **not** a known fault. |
| `risk` | how bad it would be if real: `critical`, `high` (item duplication or loss, world damage, security, crashes), `medium`, `low`. **`critical`** means it may crash or break a server, or duplicate items, **and** an automated test has reproduced it (see `automated_test`); the build rejects `critical` without one. |
| `confidence` | how sure the code reading is: `high` (the gap is plain in the code), `medium`, `low` (may be intended, or depends on things the code alone can't show). |
| `status` | `none` → `investigating` → `reproduced` → `reported` (on Mojira) → `fixed`, or `notbug`. |
| `symbol`, `location` | class and method, and the path under `versions/26.4.1/src/net/minecraft/` in mc-workbench with line numbers. |
| `evidence` | supporting `file:line` citations. |
| `recent_change` | whether the code is new or changed since 26.4 / 1.21.11. |
| `mojira` | what a search of the public tracker found, or `Not checked yet.` |
| `how_to_check` | a concrete in-game test. |
| `automated_test` | optional, required for `critical`: `script` (a file under `tests/`), `command` to run it, `result` (`pass` = the bug reproduced), `date`, and what the run `shows`. See [tests/README.md](tests/README.md). |

Line numbers are for the Vineflower decompile that mc-workbench produces; they are stable for a given game version.
A `bug` entry is a hypothesis from reading code until its `status` is `reproduced`.

## Adding entries

```bash
pip install pyyaml
# write new entries as a YAML list (same fields; short keys sys/conf/loc/at/ev/change/next are accepted)
python3 scripts/dbtool.py add batch.yaml          # splits into bugs/<system>/<id>.yaml, refuses duplicate ids
python3 scripts/dbtool.py build                   # validates and regenerates INDEX.md and dist/
```

To verify an entry, clone mc-workbench, run `scripts/setup.sh 26.4.1`, then `mc show <location>` or
`mc ctx Class#method`. Security-sensitive findings (anything that lets a client crash or overload a server) do not
belong on public Mojira; report those to Mojang privately.

CI (`.github/workflows/check.yml`) rejects malformed entries and an out-of-date `INDEX.md` or `dist/`.

## Several agents at once
Any agent can contribute: [AGENTS.md](AGENTS.md) covers naming, claiming an area (`dbtool.py claim` / `claims` /
`release`), duplicate checks (`dbtool.py overlap`), branches and pull requests, and how to resolve conflicts in the
generated files. `INDEX.md` lists how many entries each source contributed.

## Tracker page
`site/index.html` is a single-file tracker page: charts by system, risk, kind and status (each split by risk), filters,
search and the full entry list with citations. `dbtool.py build` regenerates it from `site/template.html` and the
entries, so it never needs editing by hand. It contains descriptions and file:line citations only, no game code.
`.github/workflows/pages.yml` deploys it to GitHub Pages on every push to `main` once Pages is turned on
(Settings > Pages > Source: GitHub Actions). The Pages site is public to anyone with the link.

The page also draws a web of how entries connect. The links live in the `HUBS` and `LINKS` arrays near the top of
`site/template.html`: each link joins two entry ids (or a shared-code hub) and is a `call` (a call path read in the
code), `shared` (both entries cite the same class or method) or `inferred` (reasoning, drawn dashed), with a reason and
a citation. A link to an id that no longer exists is skipped. When the page runs as a Claude page, its owner can also
change statuses and keep private notes, and copy the status changes as YAML for the entry files; everywhere else,
including GitHub Pages, it is read-only.

A critical entry's details (why, evidence, how to check and its automated test) are how to reproduce it, so no
generated file holds them: `INDEX.md`, `dist/` and `site/index.html` carry a locked note instead, and `dbtool.py build`
and `check` fail if any of that text shows up in them. The GitHub Pages deploy runs `dbtool.py seal-site`, which
encrypts each critical entry's details with the `CRITICAL_KEY` Actions secret (AES-256-GCM, key from PBKDF2-SHA256
with 600,000 iterations and a random salt per entry); the page asks for the code and decrypts in the browser, keeping
the code only in memory. Without the secret the details are left out. The plain text stays in `bugs/` in this private
repository, so anyone with access to the repository can read it, and the public ciphertext can be attacked offline,
so the code should be long.
