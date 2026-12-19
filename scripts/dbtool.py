#!/usr/bin/env python3
"""Bug database tool.

  scripts/dbtool.py import-seed seed/tracker-v1.yaml   # split a compact seed list into bugs/<system>/<id>.yaml
  scripts/dbtool.py add FILE.yaml [--source NAME]     # same, for a batch of new entries (refuses duplicate ids)
  scripts/dbtool.py check                             # validate every entry, exit 1 on errors
  scripts/dbtool.py build                             # check, then write dist/, INDEX.md, site/index.html
"""
import csv, datetime, json, re, sys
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
LEVELS = ["high", "medium", "low"]
STATUSES = ["none", "investigating", "reproduced", "reported", "fixed", "notbug"]
REQUIRED = ["id", "title", "system", "kind", "risk", "confidence", "status", "symbol", "location",
            "why", "evidence", "recent_change", "mojira", "how_to_check", "source", "added"]
ORDER = REQUIRED + ["tags", "rank"]
SHORT = {"sys": "system", "conf": "confidence", "loc": "symbol", "at": "location", "ev": "evidence",
         "change": "recent_change", "next": "how_to_check"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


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
        for k in ("risk", "confidence"):
            if e.get(k) not in LEVELS:
                errs.append(f"{where}: {k} must be one of {LEVELS}")
        if e.get("status") not in STATUSES:
            errs.append(f"{where}: status must be one of {STATUSES}")
        if not isinstance(e.get("evidence"), list):
            errs.append(f"{where}: evidence must be a list")
        if "_path" in e and Path(e["_path"]).stem != i:
            errs.append(f"{where}: file name must be the id")
    return errs


def cmd_import(path, source):
    items = yaml.safe_load(Path(path).read_text())
    rank_seed = source == "tracker-v1"
    existing = {e["id"] for e in load_all()}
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
        print("wrote", write_entry(e).relative_to(ROOT))


def sort_key(e):
    return (LEVELS.index(e["risk"]), e["kind"] != "bug", LEVELS.index(e["confidence"]), e.get("rank", 999), e["id"])


def cmd_build():
    entries = load_all()
    errs = validate(entries)
    if errs:
        sys.exit("\n".join(errs))
    entries.sort(key=sort_key)
    DIST.mkdir(exist_ok=True)
    clean = [{k: v for k, v in e.items() if k != "_path"} | {"file": e["_path"]} for e in entries]
    (DIST / "bugs.json").write_text(json.dumps({"game_version": GAME_VERSION, "count": len(clean), "entries": clean},
                                               indent=1, ensure_ascii=False) + "\n")
    cols = ["id", "title", "system", "kind", "risk", "confidence", "status", "symbol", "location", "why",
            "evidence", "recent_change", "mojira", "how_to_check", "tags", "source", "added", "file"]
    with open(DIST / "bugs.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for e in clean:
            w.writerow(["; ".join(e.get(c, [])) if c in ("evidence", "tags") else e.get(c, "") for c in cols])
    write_index(entries)
    write_site(clean)
    print(f"{len(entries)} entries OK -> dist/bugs.json, dist/bugs.csv, INDEX.md, site/index.html")


def write_site(clean):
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
    (ROOT / "site" / "index.html").write_text(html.replace("/*BUGS_JSON*/null", data))


def write_index(entries):
    tally = lambda key: {v: sum(1 for e in entries if e[key] == v) for v in dict.fromkeys(e[key] for e in entries)}
    L = [f"# Bug index: Minecraft Java {GAME_VERSION}", "",
         "Generated by `scripts/dbtool.py build` from the files in `bugs/`. Do not edit by hand.", "",
         f"**{len(entries)} entries.** "
         + " · ".join(f"{k}: {v}" for k, v in tally("kind").items()) + " · risk "
         + ", ".join(f"{k} {tally('risk').get(k, 0)}" for k in LEVELS) + " · status "
         + ", ".join(f"{k} {v}" for k, v in tally("status").items()), "",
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
        cmd_import(a[1], src)
    elif a[0] == "check":
        errs = validate(load_all())
        print("\n".join(errs) or f"{len(load_all())} entries OK")
        sys.exit(1 if errs else 0)
    elif a[0] == "build":
        cmd_build()
    else:
        sys.exit(__doc__)
