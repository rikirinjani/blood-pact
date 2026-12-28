#!/usr/bin/env python3
"""Gate for bloodpact: synthetic fixtures only, no real data."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "bloodpact"
passed = failed = 0

def check(name, cond):
    global passed, failed
    if cond: passed += 1; print(f"ok {name}")
    else: failed += 1; print(f"FAIL {name}")

def run(*args, cwd=None):
    return subprocess.run([str(BIN), *args], capture_output=True, text=True, cwd=cwd)

with tempfile.TemporaryDirectory() as td:
    d = Path(td)
    a, b = d / "a", d / "b"
    (a / "sub").mkdir(parents=True); (b / "sub").mkdir(parents=True)
    (a / "x.bin").write_bytes(b"hello\x00world")
    (a / "sub" / "y ü.txt").write_text("abc")
    (a / "empty").write_bytes(b"")
    (b / "x.bin").write_bytes(b"hello\x00worle")  # last byte differs
    (b / "sub" / "y ü.txt").write_text("abc")
    (b / "new.txt").write_text("n")
    os.symlink(a / "x.bin", a / "link")
    os.symlink(a, a / "loop")

    r = run("snapshot", "--root", str(a), "--out", str(d / "ma.json"))
    check("snapshot rc0", r.returncode == 0)
    ma = json.loads((d / "ma.json").read_text())
    check("schema/tool", ma["schema"] == 1 and ma["tool"] == "bloodpact")
    paths = [e["path"] for e in ma["entries"]]
    check("sorted, symlinks skipped", paths == sorted(paths) and "link" not in paths and not any(p.startswith("loop") for p in paths))
    x = next(e for e in ma["entries"] if e["path"] == "x.bin")
    check("sha256 matches hashlib", x["sha256"] == hashlib.sha256(b"hello\x00world").hexdigest() and x["len"] == 11)
    e0 = next(e for e in ma["entries"] if e["path"] == "empty")
    check("empty file hash", e0["sha256"] == hashlib.sha256(b"").hexdigest())

    r = run("snapshot", "--root", str(a), "--out", str(d / "ma2.json"))
    check("deterministic rerun", (d / "ma.json").read_bytes() == (d / "ma2.json").read_bytes())

    r = run("compare", str(d / "ma.json"), str(d / "ma2.json"))
    check("compare exact rc0", r.returncode == 0 and "exact" in r.stdout)

    r = run("compare-dir", str(a), str(b), "--report", str(d / "rep.json"))
    rep = json.loads((d / "rep.json").read_text())
    check("compare-dir different rc1", r.returncode == 1 and rep["verdict"] == "different")
    check("changed first_diff=10", rep["changed"] == [{"path": "x.bin", "first_diff": 10}])
    check("missing/new classified", rep["missing"] == ["empty"] and rep["new"] == ["new.txt"])

    # Refusals: exit 2, no false exact
    r = run("snapshot", "--root", str(a), "--out", str(d / "esc.json"), "--include", "../etc/passwd")
    check("include escape refused", r.returncode == 2)
    r = run("snapshot", "--root", str(a), "--out", str(d / "dup.json"), "--include", "x.bin", "--include", "x.bin")
    check("duplicate include refused", r.returncode == 2)
    r = run("snapshot", "--root", str(a), "--out", str(a / "self.json"))
    check("manifest inside root refused", r.returncode == 2 and not (a / "self.json").exists())

    # Relative root/output spellings of the same self-output:
    # refused on first run and rerun, nothing written.
    rel = d / "rel"; rel.mkdir(); (rel / "one.txt").write_text("x")
    r1 = run("snapshot", "--root", ".", "--out", "manifest.json", cwd=rel)
    r2 = run("snapshot", "--root", ".", "--out", "manifest.json", cwd=rel)
    check("root=. relative out refused twice", r1.returncode == 2 and r2.returncode == 2 and not (rel / "manifest.json").exists())
    r = run("snapshot", "--root", "./rel/../rel", "--out", "rel/manifest.json", cwd=d)
    check("dotdot root spelling refused", r.returncode == 2 and not (rel / "manifest.json").exists())
    r = run("snapshot", "--root", "rel", "--out", "./rel/sub/../manifest.json", cwd=d)
    check("dotdot out spelling refused", r.returncode == 2 and not (rel / "manifest.json").exists())
    os.symlink(rel, d / "rellink")
    r = run("snapshot", "--root", "rellink", "--out", "rel/manifest.json", cwd=d)
    check("symlinked root refused", r.returncode == 2 and not (rel / "manifest.json").exists())
    r = run("snapshot", "--root", "rel", "--out", "rellink/manifest.json", cwd=d)
    check("symlinked out parent refused", r.returncode == 2 and not (rel / "manifest.json").exists())
    # Relative paths that genuinely leave the tree still work.
    r = run("snapshot", "--root", ".", "--out", "../rel-out.json", cwd=rel)
    check("relative out outside root ok", r.returncode == 0 and (d / "rel-out.json").exists())
    r = run("snapshot", "--root", "rel", "--out", "rel2.json", cwd=d)
    check("relative root, sibling out ok", r.returncode == 0 and (d / "rel2.json").exists())

    hostile = dict(ma); hostile["entries"] = ma["entries"] + ma["entries"][:1]
    (d / "hostile.json").write_text(json.dumps(hostile))
    r = run("compare", str(d / "ma.json"), str(d / "hostile.json"))
    check("duplicate-entry manifest refused", r.returncode == 2)
    bad = json.loads(json.dumps(ma)); bad["entries"][0]["sha256"] = "xyz"
    (d / "bad.json").write_text(json.dumps(bad))
    r = run("compare", str(d / "ma.json"), str(d / "bad.json"))
    check("bad digest manifest refused", r.returncode == 2)
    (d / "trunc.json").write_text((d / "ma.json").read_text()[:40])
    r = run("compare", str(d / "ma.json"), str(d / "trunc.json"))
    check("truncated manifest refused", r.returncode == 2)

print(f"gate {passed}/{passed+failed}")
sys.exit(1 if failed else 0)
