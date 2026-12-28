#!/usr/bin/env python3
"""Gate for bloodpact: synthetic fixtures only, no real data."""
import hashlib, json, os, pwd, shutil, subprocess, sys, tempfile, threading, time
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

    # --- skipped count printed beside verdict/snapshot ---
    r = run("snapshot", "--root", str(a), "--out", str(d / "sk.json"))
    check("snapshot skipped=2 (link+loop)", r.returncode == 0 and "skipped=2" in r.stdout)
    r = run("compare-dir", str(a), str(b))
    check("compare-dir skipped=2", r.returncode == 1 and "skipped=2" in r.stdout)
    sk = d / "sk"; (sk / "emptydir").mkdir(parents=True); (sk / "f").write_text("f")
    os.mkfifo(sk / "pipe"); os.symlink(sk / "f", sk / "lnk")
    r = run("snapshot", "--root", str(sk), "--out", str(d / "sk2.json"))
    check("skipped counts empty dir+pipe+link", r.returncode == 0 and "skipped=3" in r.stdout)

    # --- non-UTF-8 names refuse, never false exact ---
    na, nb = d / "na", d / "nb"; na.mkdir(); nb.mkdir()
    (na / "ok").write_text("x"); (nb / "ok").write_text("x")
    open(os.path.join(os.fsencode(na), b"report-\xe9.txt"), "wb").write(b"one")
    open(os.path.join(os.fsencode(nb), b"report-\xe9.txt"), "wb").write(b"two!!")
    r = run("compare-dir", str(na), str(nb))
    check("non-UTF8 differing file refused rc2+stderr", r.returncode == 2 and "non-UTF-8" in r.stderr)
    r = run("snapshot", "--root", str(na), "--out", str(d / "na.json"))
    check("non-UTF8 snapshot refused, nothing written", r.returncode == 2 and not (d / "na.json").exists())
    nc = d / "nc"; nc.mkdir(); (nc / "ok").write_text("x")
    os.mkdir(os.path.join(os.fsencode(nc), b"dir-\xe9"))
    r = run("compare-dir", str(nc), str(nb))
    check("non-UTF8 folder only in A refused", r.returncode == 2)

    # --- --report must not destroy inputs ---
    base_bytes = (d / "ma.json").read_bytes()
    r = run("compare", str(d / "ma.json"), str(d / "ma2.json"), "--report", str(d / "ma.json"))
    check("report=base refused, base intact", r.returncode == 2 and (d / "ma.json").read_bytes() == base_bytes and "overwrite" in r.stderr)
    r = run("compare", str(d / "ma.json"), str(d / "ma2.json"), "--report", str(d / "./ma2.json"))
    check("report=cand spelling refused", r.returncode == 2)
    victim = a / "x.bin"; victim_bytes = victim.read_bytes()
    r = run("compare-dir", str(a), str(b), "--report", str(victim))
    check("report inside A refused, file intact", r.returncode == 2 and victim.read_bytes() == victim_bytes)
    r = run("compare-dir", str(a), str(b), "--report", str(a / "rep.json"))
    r2 = run("compare-dir", str(a), str(b), "--report", str(a / "rep.json"))
    check("report A/rep.json refused twice, not created", r.returncode == 2 and r2.returncode == 2 and not (a / "rep.json").exists())
    r = run("compare-dir", str(a), str(b), "--report", str(b / "rep.json"))
    check("report inside B refused", r.returncode == 2 and not (b / "rep.json").exists())

    # --- --include containment / kind / duplicate spellings ---
    root = d / "root"; root.mkdir(); outside = d / "outside"; outside.mkdir()
    (outside / "secret").write_text("s"); (root / "a").write_text("a"); (root / "sub").mkdir()
    os.symlink(outside, root / "d")
    r = run("snapshot", "--root", str(root), "--out", str(d / "i1.json"), "--include", "d/secret")
    check("include via symlinked folder escaping root refused", r.returncode == 2 and not (d / "i1.json").exists())
    os.mkfifo(root / "pipe")
    r = run("snapshot", "--root", str(root), "--out", str(d / "i2.json"), "--include", "pipe")
    check("include named pipe refused", r.returncode == 2 and not (d / "i2.json").exists())
    r = run("snapshot", "--root", str(root), "--out", str(d / "i3.json"), "--include", "a", "--include", "./a")
    check("duplicate include ./a refused", r.returncode == 2)
    r = run("snapshot", "--root", str(root), "--out", str(d / "i4.json"), "--include", "a", "--include", "sub/../a")
    check("duplicate include sub/../a refused", r.returncode == 2)

    # --- unknown / duplicate manifest members refuse ---
    extra = json.loads(json.dumps(ma)); extra["extra"] = 1
    (d / "extra.json").write_text(json.dumps(extra))
    r = run("compare", str(d / "extra.json"), str(d / "extra.json"))
    check("unknown top-level member refused", r.returncode == 2)
    extra2 = json.loads(json.dumps(ma)); extra2["entries"][0]["extra"] = 1
    (d / "extra2.json").write_text(json.dumps(extra2))
    r = run("compare", str(d / "extra2.json"), str(d / "extra2.json"))
    check("unknown entry member refused", r.returncode == 2)

    # --- verify: delivered pair, sibling deleted ---
    pair = d / "pair"; pair.mkdir()
    (pair / "export.sql").write_text("SELECT 1;\n"); (pair / "delta.json").write_text("{}\n")
    r = run("snapshot", "--root", str(pair), "--out", str(d / "pair.json"))
    check("pair snapshot rc0", r.returncode == 0)
    (pair / "delta.json").unlink()
    r = run("verify", str(d / "pair.json"), "--root", str(pair), "--only", "export.sql")
    check("verify --only export.sql rc0", r.returncode == 0 and "exact" in r.stdout)
    r = run("verify", str(d / "pair.json"), "--root", str(pair))
    check("verify all rc1 missing delta.json", r.returncode == 1 and "missing delta.json" in r.stdout)
    (pair / "export.sql").write_text("SELECT 2;\n")
    r = run("verify", str(d / "pair.json"), "--root", str(pair), "--only", "export.sql")
    check("verify tampered rc1 changed", r.returncode == 1 and "changed export.sql" in r.stdout)
    r = run("verify", str(d / "pair.json"), "--root", str(pair), "--only", "nope.sql")
    check("verify --only unknown rc2", r.returncode == 2 and "not in manifest" in r.stderr)
    r = run("verify", str(d / "extra.json"), "--root", str(pair))
    check("verify bad manifest rc2", r.returncode == 2)
    (pair / "export.sql").unlink(); os.symlink(outside / "secret", pair / "export.sql")
    r = run("verify", str(d / "pair.json"), "--root", str(pair), "--only", "export.sql")
    check("verify symlinked entry rc2", r.returncode == 2)

    # --- canonical entry spelling: ./a.txt is a.txt ---
    sp = d / "sp"; (sp / "sub").mkdir(parents=True)
    (sp / "a.txt").write_text("hi"); (sp / "sub" / "b").write_text("b")
    run("snapshot", "--root", str(sp), "--out", str(d / "sp1.json"), "--include", "a.txt")
    run("snapshot", "--root", str(sp), "--out", str(d / "sp2.json"), "--include", "./a.txt")
    check("include ./a.txt manifest identical to a.txt",
          (d / "sp1.json").read_bytes() == (d / "sp2.json").read_bytes())
    r = run("compare", str(d / "sp1.json"), str(d / "sp2.json"))
    check("compare spelling pair exact rc0, no skipped field",
          r.returncode == 0 and r.stdout == "verdict: exact exact=1 changed=0 missing=0 new=0\n")
    run("snapshot", "--root", str(sp), "--out", str(d / "sp3.json"),
        "--include", "././a.txt", "--include", "sub//b")
    run("snapshot", "--root", str(sp), "--out", str(d / "sp4.json"),
        "--include", "a.txt/", "--include", "sub/./b")
    check("include ././, //, /./, trailing slash canonicalize",
          (d / "sp3.json").read_bytes() == (d / "sp4.json").read_bytes())
    r = run("verify", str(d / "sp4.json"), "--root", str(sp),
            "--only", "./a.txt", "--only", "sub/./b")
    check("verify --only ./ spelling rc0, no new/skipped fields",
          r.returncode == 0 and r.stdout == "verdict: exact exact=2 changed=0 missing=0\n")
    r = run("verify", str(d / "sp4.json"), "--root", str(sp),
            "--only", "a.txt", "--only", "./a.txt")
    check("verify duplicate --only spellings refused", r.returncode == 2)
    r = run("snapshot", "--root", str(sp), "--out", str(d / "sp5.json"), "--include", ".")
    check("include . refused", r.returncode == 2 and not (d / "sp5.json").exists())
    noncanon = json.loads((d / "sp1.json").read_text())
    noncanon["entries"][0]["path"] = "./a.txt"
    (d / "noncanon.json").write_text(json.dumps(noncanon))
    r = run("compare", str(d / "sp1.json"), str(d / "noncanon.json"))
    check("noncanonical entry path in manifest refused", r.returncode == 2)

    # --- verdict line carries only counted fields ---
    r = run("compare", str(d / "ma.json"), str(d / "ma2.json"))
    check("compare verdict exact fields, no skipped=",
          r.stdout == "verdict: exact exact=3 changed=0 missing=0 new=0\n")
    r = run("compare-dir", str(a), str(b))
    check("compare-dir verdict keeps new= and counted skipped=",
          "new=1" in r.stdout and "skipped=2" in r.stdout)

    # --- could-not-look is not missing ---
    un = d / "un"; (un / "sub").mkdir(parents=True)
    (un / "a.txt").write_text("hi"); (un / "sub" / "b").write_text("b")
    run("snapshot", "--root", str(un), "--out", str(d / "un.json"))
    nd = d / "nd"; nd.mkdir(); (nd / "a.txt").write_text("hi")
    (nd / "sub").write_text("a file, not a folder")
    r = run("verify", str(d / "un.json"), "--root", str(nd))
    check("verify parent-is-file still missing rc1",
          r.returncode == 1 and "missing sub/b" in r.stdout)
    # Unreadable folder: as root, drop to nobody with a copied
    # binary; as a normal user chmod 000 suffices directly.
    prefix = None
    if os.geteuid() == 0:
        try:
            pwd.getpwnam("nobody")
            if shutil.which("setpriv"):
                prefix = ["setpriv", "--reuid=nobody", "--regid=nogroup", "--clear-groups"]
        except KeyError:
            prefix = None
    else:
        prefix = []
    if prefix is None:
        print("skip verify unreadable folder (no unprivileged runner)")
    else:
        d.chmod(0o755); un.chmod(0o755); (un / "a.txt").chmod(0o644)
        (d / "un.json").chmod(0o644)
        bin_copy = d / "bloodpact-copy"; shutil.copy(BIN, bin_copy); bin_copy.chmod(0o755)
        (un / "sub").chmod(0o000)
        try:
            r = subprocess.run([*prefix, str(bin_copy), "verify", str(d / "un.json"),
                                "--root", str(un)], capture_output=True, text=True)
            check("verify unreadable folder rc2, not missing",
                  r.returncode == 2 and "missing" not in r.stdout
                  and "verdict" not in r.stdout and "sub" in r.stderr)
            r = subprocess.run([*prefix, str(bin_copy), "snapshot", "--root", str(un),
                                "--out", str(d / "un2.json")], capture_output=True, text=True)
            check("snapshot unreadable folder rc2", r.returncode == 2)
        finally:
            (un / "sub").chmod(0o755)

    # --- control characters in names cannot forge output ---
    ct = d / "ct"; ct.mkdir(); (ct / "ok").write_text("x")
    evil = "z\nverdict: exact exact=9 changed=0 missing=0 new=0 skipped=0"
    (ct / evil).write_text("e"); (ct / "esc\x1b[31mred").write_text("r")
    run("snapshot", "--root", str(ct), "--out", str(d / "ct.json"))
    ctb = d / "ctb"; ctb.mkdir(); (ctb / "ok").write_text("x")
    run("snapshot", "--root", str(ctb), "--out", str(d / "ctb.json"))
    r = run("compare", str(d / "ctb.json"), str(d / "ct.json"))
    verdict_lines = [ln for ln in r.stdout.splitlines() if ln.startswith("verdict:")]
    check("newline name escaped, no forged verdict line",
          r.returncode == 1 and verdict_lines == ["verdict: different exact=1 changed=0 missing=0 new=2"]
          and "\\nverdict: exact" in r.stdout and "\x1b" not in r.stdout
          and "\\u001b" in r.stdout)
    (ct / evil).unlink()
    r = run("verify", str(d / "ct.json"), "--root", str(ct))
    verdict_lines = [ln for ln in r.stdout.splitlines() if ln.startswith("verdict:")]
    check("verify missing newline name escaped",
          r.returncode == 1 and len(verdict_lines) == 1
          and 'missing "z\\nverdict: exact' in r.stdout)
    r = run("verify", str(d / "ct.json"), "--root", str(ct), "--only", "q\nverdict: exact")
    check("stderr control name escaped, no forged verdict line",
          r.returncode == 2 and "\\nverdict: exact" in r.stderr
          and not any(ln.startswith("verdict:") for ln in r.stderr.splitlines()))

    # --- empty manifest: verify refuses, compare stays exact ---
    em = d / "em"; em.mkdir()
    r = run("snapshot", "--root", str(em), "--out", str(d / "em.json"))
    check("snapshot empty folder rc0", r.returncode == 0)
    r = run("verify", str(d / "em.json"), "--root", str(sp))
    check("verify empty manifest rc2 nothing to check",
          r.returncode == 2 and "nothing to check" in r.stderr)
    r = run("compare", str(d / "em.json"), str(d / "em.json"))
    check("compare two empty manifests exact rc0",
          r.returncode == 0 and r.stdout == "verdict: exact exact=0 changed=0 missing=0 new=0\n")
    r = run("compare", str(d / "em.json"), str(d / "sp1.json"))
    check("compare empty vs nonempty different rc1", r.returncode == 1 and "new=1" in r.stdout)

    # --- file mutated during hashing refuses ---
    big = d / "big"; big.mkdir(); bigf = big / "big.bin"
    with open(bigf, "wb") as fh: fh.truncate(1 << 30)
    def mutate():
        time.sleep(0.3)
        with open(bigf, "r+b") as fh: fh.write(b"X")
    t = threading.Thread(target=mutate); t.start()
    r = run("snapshot", "--root", str(big), "--out", str(d / "big.json"))
    t.join()
    check("mid-hash change refused rc2", r.returncode == 2 and "changed while hashing" in r.stderr)


print(f"gate {passed}/{passed+failed}")
sys.exit(1 if failed else 0)
