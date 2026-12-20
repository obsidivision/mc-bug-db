#!/usr/bin/env python3
"""Bug database tool.

  scripts/dbtool.py import-seed seed/tracker-v1.yaml   # split a compact seed list into bugs/<system>/<id>.yaml
  scripts/dbtool.py add FILE.yaml [--source NAME] [--dry-run]
                                                      # same, for a batch of new entries (refuses duplicate ids,
                                                      # warns when a symbol already has an entry)
  scripts/dbtool.py check                             # validate every entry, exit 1 on errors
  scripts/dbtool.py build                             # check, then write dist/, INDEX.md, site/index.html
  scripts/dbtool.py seal-site OUT.html                # the GitHub Pages copy of the page: each critical entry's
                                                      # locked details encrypted with $CRITICAL_KEY (left out if unset)

Coordination between agents (see AGENTS.md):
  scripts/dbtool.py claim SLUG --agent NAME --area "TEXT" [--symbols A,B] [--days N]
                                                      # write claims/SLUG.yaml so other agents skip the area
  scripts/dbtool.py claims                            # list claims, marking expired ones
  scripts/dbtool.py release SLUG                      # delete claims/SLUG.yaml when the batch is merged
  scripts/dbtool.py overlap SYMBOL_OR_TEXT            # show existing entries and claims that mention it
"""
import base64, csv, datetime, json, os, re, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
BUGS = ROOT / "bugs"
DIST = ROOT / "dist"
GAME_VERSION = "26.4.1"

SYSTEMS = {
    "Cross-dimension": "cross-dimension", "Entities": "entities", "Items & trading": "items",
    "Chunks & world": "world", "Blocks & redstone": "blocks", "Network": "network",
    "Combat & damage": "combat", "Commands & data": "commands", "Player & inventory": "player",
    "World generation": "worldgen",
}
KINDS = {"bug", "audit"}
LEVELS = ["high", "medium", "low"]                   # confidence
RISKS = ["critical", "high", "medium", "low"]         # risk; critical needs a passing automated test
# critical = may crash or break a server, or duplicate items. It is only accepted with an automated test that
# reproduces the bug: a script in tests/ that a machine runs (for example a headless dedicated server or a game test).
TEST_FIELDS = ["script", "command", "result", "date", "shows"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# A critical entry's details are how to reproduce it, so no generated or public file holds them in plain text.
LOCKED_NOTE = "Locked: the details of a critical entry are only on the GitHub Pages site, behind its unlock code."
PBKDF2_ITERATIONS = 600_000
STATUSES = ["none", "investigating", "reproduced", "reported", "fixed", "notbug"]
REQUIRED = ["id", "title", "system", "kind", "risk", "confidence", "status", "symbol", "location",
            "why", "evidence", "recent_change", "mojira", "how_to_check", "source", "added"]
ORDER = REQUIRED + ["tags", "rank", "automated_test"]
SHORT = {"sys": "system", "conf": "confidence", "loc": "symbol", "at": "location", "ev": "evidence",
         "change": "recent_change", "next": "how_to_check"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SOURCE_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")  # e.g. tracker-v1, claude-2026-12-19, <agent>-2027-01-04
CLAIMS = ROOT / "claims"
# Prose only: anything that looks like pasted Java is rejected (the repo must never hold Mojang code).
CODE_RE = re.compile(r"(```|;\s*$|\{\s*$|^\s*\}|\breturn\s+[\w.]+\s*;|\bif\s*\(.*\)\s*\{"
                     r"|\b(public|private|protected)\s+(static\s+)?[\w<>\[\]]+\s+\w+\s*\(|this\.\w+\s*=)", re.M)
TEXT_FIELDS = ["title", "symbol", "location", "why", "recent_change", "mojira", "how_to_check"]


def normalise(raw, source, rank=None):
    e = {SHORT.get(k, k): v for k, v in raw.items()}
    e.setdefault("status", "none")
    e.setdefault("source", source)
    e["added"] = str(e.get("added") or datetime.date.today().isoformat())
    e.setdefault("tags", [])
    if rank is not None:
        e.setdefault("rank", rank)
    return {k: e[k] for k in ORDER if k in e} | {k: v for k, v in e.items() if k not in ORDER}


def path_for(e):
    return BUGS / SYSTEMS[e["system"]] / f"{e['id']}.yaml"


def write_entry(e):
    p = path_for(e)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(e, sort_keys=False, allow_unicode=True, width=110))
    return p


def load_all():
    out = []
    for p in sorted(BUGS.rglob("*.yaml")):
        e = yaml.safe_load(p.read_text())
        e["added"] = str(e.get("added", ""))
        e["_path"] = p.relative_to(ROOT).as_posix()
        out.append(e)
    return out


def validate(entries):
    errs, seen = [], {}
    for e in entries:
        where = e.get("_path", e.get("id", "?"))
        for k in REQUIRED:
            if e.get(k) in (None, "", []):
                errs.append(f"{where}: missing {k}")
        i = e.get("id", "")
        if not ID_RE.match(str(i)):
            errs.append(f"{where}: bad id {i!r}")
        if i in seen:
            errs.append(f"{where}: duplicate id {i} (also {seen[i]})")
        seen[i] = where
        if e.get("system") not in SYSTEMS:
            errs.append(f"{where}: unknown system {e.get('system')!r}")
        elif "_path" in e and Path(e["_path"]).parent.name != SYSTEMS[e["system"]]:
            errs.append(f"{where}: file is not in bugs/{SYSTEMS[e['system']]}/")
        if e.get("kind") not in KINDS:
            errs.append(f"{where}: kind must be one of {sorted(KINDS)}")
        if e.get("risk") not in RISKS:
            errs.append(f"{where}: risk must be one of {RISKS}")
        if e.get("confidence") not in LEVELS:
            errs.append(f"{where}: confidence must be one of {LEVELS}")
        errs += check_test(e, where)
        if e.get("status") not in STATUSES:
            errs.append(f"{where}: status must be one of {STATUSES}")
        if not isinstance(e.get("evidence"), list):
            errs.append(f"{where}: evidence must be a list")
        if "_path" in e and Path(e["_path"]).stem != i:
            errs.append(f"{where}: file name must be the id")
        if e.get("source") and not SOURCE_RE.match(str(e["source"])):
            errs.append(f"{where}: source must be kebab-case, like <agent>-YYYY-MM-DD")
        texts = [(k, e.get(k)) for k in TEXT_FIELDS] + [("evidence", v) for v in (e.get("evidence") or [])]
        for k, v in texts:
            if isinstance(v, str) and CODE_RE.search(v):
                errs.append(f"{where}: {k} looks like pasted code; describe the behaviour and cite file:line instead")
    return errs


def check_test(e, where):
    """A critical entry must record a passing automated test whose script is in tests/."""
    t = e.get("automated_test")
    errs = []
    if t is None:
        if e.get("risk") == "critical":
            errs.append(f"{where}: risk critical needs automated_test (script, command, result: pass, date, shows); "
                        "see tests/README.md")
        return errs
    if not isinstance(t, dict):
        return [f"{where}: automated_test must be a mapping with {TEST_FIELDS}"]
    script = str(t.get("script", ""))
    private = script == "private"  # a test that could crash a server: only result, date and shows are recorded
    for k in TEST_FIELDS:
        if t.get(k) in (None, "") and not (private and k == "command"):
            errs.append(f"{where}: automated_test is missing {k}")
    if private and e.get("risk") == "critical":
        errs.append(f"{where}: risk critical needs a committed script, not script: private")
    elif script and not private and not (script.startswith("tests/") and (ROOT / script).is_file()):
        errs.append(f"{where}: automated_test.script must be a file under tests/ in this repo (or private), got {script!r}")
    if t.get("result") not in ("pass", "fail"):
        errs.append(f"{where}: automated_test.result must be pass (the bug reproduced) or fail")
    if t.get("date") and not DATE_RE.match(str(t["date"])):
        errs.append(f"{where}: automated_test.date must be YYYY-MM-DD")
    if e.get("risk") == "critical" and t.get("result") != "pass":
        errs.append(f"{where}: risk critical needs automated_test.result: pass")
    if isinstance(t.get("shows"), str) and CODE_RE.search(t["shows"]):
        errs.append(f"{where}: automated_test.shows looks like pasted code")
    return errs


def locked_payload(e):
    return {"why": e.get("why"), "evidence": e.get("evidence"), "how_to_check": e.get("how_to_check"),
            "automated_test": e.get("automated_test")}


def public_entry(e):
    """What generated files may hold for an entry: a critical entry's details are replaced by a note."""
    if e.get("risk") != "critical":
        return e
    t = e.get("automated_test") or {}
    return e | {"why": LOCKED_NOTE, "evidence": [], "how_to_check": "Locked.", "locked": True,
                "automated_test": {"result": t.get("result"), "date": t.get("date")}}


def secret_strings(entries):
    out = []
    for e in entries:
        if e.get("risk") != "critical":
            continue
        t = e.get("automated_test") or {}
        for v in [e.get("why"), e.get("how_to_check"), t.get("command"), t.get("shows"), t.get("script")] + list(e.get("evidence") or []):
            if not isinstance(v, str):
                continue
            # whole value and each sentence, so a copied fragment is caught too
            for part in [v] + re.split(r"(?<=[.;:])\s+", v):
                part = part.strip()
                public = " ".join(str(e.get(k, "")) for k in ("title", "symbol", "location"))
                if len(part) >= 24 and part not in public:
                    out.append((e["id"], part))
    return out


def check_leaks(entries, files=None):
    """Fail if any generated file holds a critical entry's details in plain text."""
    files = files or [DIST / "bugs.json", DIST / "bugs.csv", ROOT / "INDEX.md", ROOT / "site" / "index.html"]
    errs = []
    for f in files:
        if not Path(f).exists():
            continue
        text = Path(f).read_text()
        for i, v in secret_strings(entries):
            if v in text or json.dumps(v, ensure_ascii=False)[1:-1] in text:
                errs.append(f"{Path(f).name}: holds locked details of critical entry {i} in plain text")
    return errs


def seal(payload, key):
    """AES-256-GCM under a PBKDF2-SHA256 key, readable with the browser's Web Crypto (see site/template.html)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    salt, iv = os.urandom(16), os.urandom(12)
    k = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=PBKDF2_ITERATIONS).derive(key.encode())
    ct = AESGCM(k).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": PBKDF2_ITERATIONS, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def cmd_seal_site(out):
    entries = load_all()
    errs = validate(entries)
    if errs:
        sys.exit("\n".join(errs))
    entries.sort(key=sort_key)
    key = os.environ.get("CRITICAL_KEY", "")
    clean = []
    for e in entries:
        c = {k: v for k, v in public_entry(e).items() if k != "_path"} | {"file": e["_path"]}
        if e.get("risk") == "critical" and key:
            c["sealed"] = seal(locked_payload(e), key)
        clean.append(c)
    if not key and any(e.get("risk") == "critical" for e in entries):
        print("CRITICAL_KEY is not set: critical entries go out with their details left out.")
    write_site(clean, Path(out))
    errs = check_leaks(entries, [Path(out)])
    if errs:
        Path(out).unlink()
        sys.exit("\n".join(errs))
    print(f"{out}: {sum('sealed' in c for c in clean)} critical entries sealed")


def symbols_of(e):
    return {s.strip() for s in re.split(r"[,/]| and ", str(e.get("symbol", ""))) if "." in s}


def cmd_import(path, source, dry=False):
    items = yaml.safe_load(Path(path).read_text())
    rank_seed = source == "tracker-v1"
    old = load_all()
    existing = {e["id"] for e in old}
    new = []
    for n, raw in enumerate(items, 1):
        e = normalise(raw, source, n if rank_seed else None)
        if e["id"] in existing:
            sys.exit(f"duplicate id {e['id']}: already in the database")
        new.append(e)
    errs = validate(new)
    if errs:
        sys.exit("\n".join(errs))
    for e in new:
        same = [o["_path"] for o in old if symbols_of(e) & symbols_of(o)]
        if same:
            print(f"warning: {e['id']} shares a symbol with {', '.join(same)}; extend that entry if it is the same gap")
    for e in new:
        if dry:
            print("would write", path_for(e).relative_to(ROOT))
        else:
            print("wrote", write_entry(e).relative_to(ROOT))


def load_claims():
    out = []
    for p in sorted(CLAIMS.glob("*.yaml")) if CLAIMS.exists() else []:
        c = yaml.safe_load(p.read_text()) or {}
        c["_path"] = p.relative_to(ROOT).as_posix()
        out.append(c)
    return out


def validate_claims():
    errs = []
    for c in load_claims():
        for k in ("agent", "area", "claimed", "expires"):
            if not c.get(k):
                errs.append(f"{c['_path']}: missing {k}")
        if not ID_RE.match(Path(c["_path"]).stem):
            errs.append(f"{c['_path']}: file name must be a kebab-case slug")
    return errs


def cmd_claim(slug, agent, area, symbols, days):
    if not ID_RE.match(slug) or not SOURCE_RE.match(agent or ""):
        sys.exit("claim: slug and --agent must be kebab-case")
    p = CLAIMS / f"{slug}.yaml"
    if p.exists():
        c = yaml.safe_load(p.read_text())
        sys.exit(f"claim: {slug} is already claimed by {c.get('agent')} until {c.get('expires')}")
    today = datetime.date.today()
    CLAIMS.mkdir(exist_ok=True)
    p.write_text(yaml.safe_dump({"agent": agent, "area": area, "symbols": symbols, "claimed": today.isoformat(),
                                 "expires": (today + datetime.timedelta(days=days)).isoformat()},
                                sort_keys=False, allow_unicode=True))
    print("wrote", p.relative_to(ROOT), "- commit and push it before you start reading code")


def cmd_claims():
    today = datetime.date.today().isoformat()
    cs = load_claims()
    for c in cs:
        flag = " (expired: free to take)" if str(c.get("expires", "")) < today else ""
        print(f"{Path(c['_path']).stem}: {c.get('agent')} until {c.get('expires')}{flag}\n    {c.get('area')}"
              + (f"\n    symbols: {', '.join(c.get('symbols') or [])}" if c.get("symbols") else ""))
    print(f"{len(cs)} claim(s)")


def cmd_overlap(text):
    t = text.lower()
    hits = [e["_path"] + "  " + e["title"] for e in load_all()
            if t in " ".join(map(str, [e["id"], e["title"], e["symbol"], e["location"]] + e["evidence"])).lower()]
    hits += [c["_path"] + "  claimed by " + str(c.get("agent")) for c in load_claims()
             if t in " ".join(map(str, [c.get("area", "")] + (c.get("symbols") or []))).lower()]
    print("\n".join(hits) or "no entries or claims mention it")


def sort_key(e):
    return (RISKS.index(e["risk"]), e["kind"] != "bug", LEVELS.index(e["confidence"]), e.get("rank", 999), e["id"])


def cmd_build():
    entries = load_all()
    errs = validate(entries) + validate_claims()
    if errs:
        sys.exit("\n".join(errs))
    entries.sort(key=sort_key)
    DIST.mkdir(exist_ok=True)
    clean = [{k: v for k, v in public_entry(e).items() if k != "_path"} | {"file": e["_path"]} for e in entries]
    (DIST / "bugs.json").write_text(json.dumps({"game_version": GAME_VERSION, "count": len(clean), "entries": clean},
                                               indent=1, ensure_ascii=False) + "\n")
    cols = ["id", "title", "system", "kind", "risk", "confidence", "status", "symbol", "location", "why",
            "evidence", "recent_change", "mojira", "how_to_check", "tags", "source", "added", "file", "automated_test"]
    with open(DIST / "bugs.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for e in clean:
            t = e.get("automated_test") or {}
            row = {"automated_test": f"{t.get('result')} {t.get('date')} {t.get('script')}" if t else ""}
            w.writerow([row[c] if c in row else "; ".join(e.get(c, [])) if c in ("evidence", "tags") else e.get(c, "")
                        for c in cols])
    write_index(entries)
    write_site(clean)
    errs = check_leaks(entries)
    if errs:
        sys.exit("\n".join(errs))
    print(f"{len(entries)} entries OK -> dist/bugs.json, dist/bugs.csv, INDEX.md, site/index.html")


def write_site(clean, out=None):
    """Embed the entries into site/template.html so the tracker page is one self-contained file."""
    tpl = ROOT / "site" / "template.html"
    if not tpl.exists():
        return
    data = json.dumps({"game_version": GAME_VERSION, "count": len(clean), "entries": clean},
                      ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = tpl.read_text()
    if "/*BUGS_JSON*/null" not in html:
        sys.exit("site/template.html: data placeholder missing")
    (out or ROOT / "site" / "index.html").write_text(html.replace("/*BUGS_JSON*/null", data))


def write_index(entries):
    tally = lambda key: {v: sum(1 for e in entries if e[key] == v) for v in dict.fromkeys(e[key] for e in entries)}
    L = [f"# Bug index: Minecraft Java {GAME_VERSION}", "",
         "Generated by `scripts/dbtool.py build` from the files in `bugs/`. Do not edit by hand.", "",
         f"**{len(entries)} entries.** "
         + " · ".join(f"{k}: {v}" for k, v in tally("kind").items()) + " · risk "
         + ", ".join(f"{k} {tally('risk').get(k, 0)}" for k in RISKS) + " · status "
         + ", ".join(f"{k} {v}" for k, v in tally("status").items()), "",
         "Contributed by: " + ", ".join(f"{k} {v}" for k, v in sorted(tally("source").items())), "",
         "Sorted by risk, then suspected bugs before audit areas, then confidence. "
         "`bug` = a concrete code gap was found; `audit` = a risky area worth testing, not a known fault.", ""]
    for sysname, slug in SYSTEMS.items():
        group = [e for e in entries if e["system"] == sysname]
        if not group:
            continue
        L += [f"## {sysname} ({len(group)})", "", "| Risk | Kind | Conf. | Status | Entry | Where |", "|---|---|---|---|---|---|"]
        for e in group:
            title = e["title"].replace("|", "\\|")
            L.append(f"| {e['risk']} | {e['kind']} | {e['confidence']} | {e['status']} | "
                     f"[{title}]({e['_path']}) | `{e['symbol'].replace('|', '/')}` |")
        L.append("")
    (ROOT / "INDEX.md").write_text("\n".join(L))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "import-seed":
        cmd_import(a[1], "tracker-v1")
    elif a[0] == "add":
        src = a[a.index("--source") + 1] if "--source" in a else f"claude-{datetime.date.today().isoformat()}"
        cmd_import(a[1], src, "--dry-run" in a)
    elif a[0] == "claim":
        opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
        if len(a) < 2 or not opt("--agent") or not opt("--area"):
            sys.exit(__doc__)
        cmd_claim(a[1], opt("--agent"), opt("--area"),
                  [s.strip() for s in opt("--symbols", "").split(",") if s.strip()], int(opt("--days", "7")))
    elif a[0] == "claims":
        cmd_claims()
    elif a[0] == "release":
        p = CLAIMS / f"{a[1]}.yaml"
        if not p.exists():
            sys.exit(f"release: no claim {a[1]}")
        p.unlink()
        print("removed", p.relative_to(ROOT))
    elif a[0] == "overlap":
        cmd_overlap(" ".join(a[1:]))
    elif a[0] == "check":
        entries = load_all()
        errs = validate(entries) + validate_claims() + check_leaks(entries)
        print("\n".join(errs) or f"{len(entries)} entries OK")
        sys.exit(1 if errs else 0)
    elif a[0] == "build":
        cmd_build()
    elif a[0] == "seal-site":
        if len(a) < 2:
            sys.exit(__doc__)
        cmd_seal_site(a[1])
    else:
        sys.exit(__doc__)
