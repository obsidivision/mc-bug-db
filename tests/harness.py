#!/usr/bin/env python3
"""Shared harness for reproduction tests: a throwaway headless 26.4.1 dedicated server.

    from harness import Server
    with Server(port=25601, datapacks={"t": {"data/t/worldgen/feature/x.json": "{...}"}}) as s:
        out = s.cmd("scoreboard objectives add t dummy")      # lines the server printed in reply
        print(s.block(0, -60, 0))                               # block id at a position, or None

The server jar comes from Mojang's own manifest (sha1-checked) and is cached in --server / MC_SERVER_DIR
(default ../server-26.4.1 next to this repo). Nothing from the game is committed here. Each Server runs in a fresh
temporary folder: offline mode, 127.0.0.1 only, a superflat world, no structures.

Running a dedicated server means accepting the Minecraft EULA (https://aka.ms/MinecraftEULA); the harness writes
eula=true into its throwaway folder, so only run it if you accept those terms.
"""
import hashlib, json, os, queue, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

VERSION = "26.4.1"
DATA_PACK_FORMAT = 129
MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
HERE = Path(__file__).resolve().parent


def _get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except Exception:
            if i == 3:
                raise
            time.sleep(2 ** i)


def server_jar(cache=None):
    """Path to a sha1-verified server.jar for VERSION, downloading it once."""
    cache = Path(cache or os.environ.get("MC_SERVER_DIR") or HERE.parent.parent / f"server-{VERSION}").resolve()
    cache.mkdir(parents=True, exist_ok=True)
    jar, meta = cache / "server.jar", cache / "server.sha1"
    manifest = json.loads(_get(MANIFEST))
    entry = next(v for v in manifest["versions"] if v["id"] == VERSION)
    d = json.loads(_get(entry["url"]))["downloads"]["server"]
    if not (jar.exists() and hashlib.sha1(jar.read_bytes()).hexdigest() == d["sha1"]):
        data = _get(d["url"])
        if hashlib.sha1(data).hexdigest() != d["sha1"]:
            raise RuntimeError("server.jar sha1 mismatch")
        jar.write_bytes(data)
    meta.write_text(d["sha1"])
    return jar


def java():
    # The 26.x server needs Java 25 (class file 69); a system java is often older, so prefer the workbench JDK.
    for c in (os.environ.get("JAVA"), str(HERE.parent.parent / "mc-workbench/tools/jdk-25/bin/java"), shutil.which("java")):
        if c and Path(c).exists():
            return c
    sys.exit("no java 25 found: set JAVA")


class Server:
    def __init__(self, port=25601, datapacks=None, props=None, memory="2G", cache=None, keep=False):
        self.port, self.datapacks, self.memory, self.keep = port, datapacks or {}, memory, keep
        self.props = {"online-mode": "false", "server-ip": "127.0.0.1", "server-port": str(port),
                      "level-type": "minecraft\\:flat", "generate-structures": "false", "spawn-protection": "0",
                      "view-distance": "4", "simulation-distance": "4", "enable-command-block": "true",
                      "sync-chunk-writes": "false", "max-players": "2", "level-seed": "1",
                      "spawn-monsters": "false", "spawn-animals": "false", **(props or {})}
        self.jar = server_jar(cache)
        self.lines, self.q, self.proc, self.dir = [], queue.Queue(), None, None

    # -- lifecycle --------------------------------------------------------------------------
    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    def start(self, timeout=300):
        self.dir = Path(tempfile.mkdtemp(prefix=f"mcsrv-{self.port}-"))
        (self.dir / "eula.txt").write_text("eula=true\n")
        (self.dir / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in self.props.items()))
        for name, files in self.datapacks.items():
            root = self.dir / "world" / "datapacks" / name
            (root).mkdir(parents=True, exist_ok=True)
            (root / "pack.mcmeta").write_text(json.dumps({"pack": {"description": name,
                                                                  "min_format": DATA_PACK_FORMAT, "max_format": DATA_PACK_FORMAT}}))
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text if isinstance(text, str) else json.dumps(text))
        self.proc = subprocess.Popen([java(), f"-Xmx{self.memory}", "-jar", str(self.jar), "nogui"], cwd=self.dir,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, bufsize=1)
        threading.Thread(target=self._pump, daemon=True).start()
        try:
            self.wait_for(r"Done \(", timeout)
        except BaseException:
            self.stop()  # kill a server that failed to boot and remove its folder
            raise
        return self

    def _pump(self):
        for line in self.proc.stdout:
            line = line.rstrip("\n")
            self.lines.append(line)
            self.q.put(line)
        self.q.put(None)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.send("stop")
                self.proc.wait(60)
            except Exception:
                self.proc.kill()
                self.proc.wait(10)
        if self.dir and not self.keep:
            shutil.rmtree(self.dir, ignore_errors=True)

    @property
    def crashed(self):
        return self.proc.poll() is not None or any("This crash report has been saved" in l or "Crash report" in l
                                                   for l in self.lines)

    # -- I/O --------------------------------------------------------------------------------
    def send(self, command):
        self.proc.stdin.write(command.lstrip("/") + "\n")
        self.proc.stdin.flush()

    def wait_for(self, pattern, timeout=30):
        """Wait for a server line matching pattern; return the match or raise TimeoutError."""
        rx, end = re.compile(pattern), time.time() + timeout
        while time.time() < end:
            try:
                line = self.q.get(timeout=max(0.05, end - time.time()))
            except queue.Empty:
                break
            if line is None:
                raise RuntimeError("server exited:\n" + "\n".join(self.lines[-40:]))
            m = rx.search(line)
            if m:
                return m
        raise TimeoutError(f"no line matching {pattern!r} within {timeout}s")

    def cmd(self, command, settle=0.6):
        """Run a console command and return the server lines printed while it ran (minus the log prefix)."""
        while not self.q.empty():
            self.q.get_nowait()
        marker = f"harness-mark-{time.time_ns()}"
        self.send(command)
        self.send(f"say {marker}")
        out, end = [], time.time() + 30 + settle
        while time.time() < end:
            try:
                line = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                break
            if marker in line:
                break
            out.append(re.sub(r"^\[[^\]]*\] \[[^\]]*\]: ", "", line))
        return out

    def forceload(self, x, z):
        self.cmd(f"forceload add {x} {z}")

    def is_block(self, x, y, z, block_id):
        """True when the block at x y z matches block_id (a block or #tag). Load the chunk first (forceload)."""
        out = " ".join(self.cmd(f"execute if block {x} {y} {z} {block_id}"))
        return "Test passed" in out

    def count_blocks(self, x1, y1, z1, x2, y2, z2, block_id, marker="minecraft:structure_void"):
        """Number of blocks matching block_id in a box. Destructive: they are replaced by marker while counting."""
        out = " ".join(self.cmd(f"fill {x1} {y1} {z1} {x2} {y2} {z2} {marker} replace {block_id}"))
        m = re.search(r"[Ss]uccessfully filled (\d+)", out)
        return int(m.group(1)) if m else 0


if __name__ == "__main__":
    # Smoke test: boot, run one command, stop.
    with Server(port=int(sys.argv[1]) if len(sys.argv) > 1 else 25601) as s:
        print("\n".join(s.cmd("seed")))
        s.forceload(0, 0)
        print("is grass at 0 -61 0:", s.is_block(0, -61, 0, "minecraft:grass_block"))
        print("grass in 4x1x4:", s.count_blocks(0, -61, 0, 3, -61, 3, "minecraft:grass_block"))
