# blood-pact

Status: v0.2.1 (Blood package `bloodpact` 0.2.1, entry
`bloodpact.main`) gated on synthetic fixtures. Project name is
blood-pact; the package, the built binary and the manifest
`tool` field are all spelled `bloodpact` (no hyphen) -- that
spelling is part of the manifest format, so consumers should
match it exactly.

Tiny standalone artifact-regression auditor in Blood (0.0.22).
Byte-exact evidence: did two builds produce exactly the same
output? SHA-256 here is regression evidence, not cryptographic
attestation (Blood crypto is pre-alpha/unaudited). Experimental.

Standalone: use it on its own, or as the evidence step in a
pipeline -- snapshot a directory holding the outputs that are
delivered together, then `verify`/`compare` the manifest later
to prove the delivered files are still exactly those bytes. It
does not know or care what produced the files.

## Quickstart (synthetic example)

Requires the Blood 0.0.22 toolchain on `PATH`
(`export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH` if that is
where it is installed).

    blood check . && blood test .
    blood build . -o bloodpact
    mkdir -p demo/sub
    printf 'hello\n' > demo/a.txt
    printf 'world\n' > demo/sub/b.txt
    ./bloodpact snapshot --root demo --out baseline.json
    ./bloodpact verify baseline.json --root demo
    # verdict: exact exact=2 changed=0 missing=0   (exit 0)
    printf 'changed\n' > demo/a.txt
    ./bloodpact verify baseline.json --root demo
    # verdict: different ... changed a.txt ...     (exit 1)

The manifest is written outside the tree it describes
(`--out` inside `--root` refuses, so a snapshot can never hash
itself). No timestamps are recorded, so re-snapshotting an
unchanged tree produces a byte-identical manifest.

## Usage

(`bloodpact` below is `./bloodpact` if built as above.)

    bloodpact snapshot --root DIR --out baseline.json [--include REL]...
    bloodpact compare baseline.json candidate.json [--report result.json]
    bloodpact compare-dir A B [--report result.json]
    bloodpact verify MANIFEST.json --root DIR [--only REL]...

Exit codes: 0 exact, 1 different, 2 error/usage/refusal.

Manifest (schema 1, tool `bloodpact`): deterministic sorted relative
paths, byte lengths, streamed SHA-256 (64 KiB buffer, bounded memory).
Symlinks, non-regular files and empty folders are skipped in walks
and counted as `skipped=N` where a walk happened (snapshot and
`compare-dir` verdict lines); `compare` walks nothing and prints no
`skipped=` field, and `verify` prints neither `new=` nor `skipped=`
— a verdict line only carries counts that were actually counted.
A directory
containing a non-UTF-8 name refuses the whole walk (exit 2) rather
than silently omitting that entry. A file whose length or timestamps
change while it is being hashed refuses. `--include` paths must stay
inside the root after canonical resolution (a symlinked folder
component cannot escape it), must name a regular file, and duplicate
includes under any spelling (`a`, `./a`, `sub/../a`) are refused.
Entry paths are recorded in canonical spelling: `--include ./a.txt`,
`sub//b`, `sub/./b` and `a.txt/` all record `a.txt` / `sub/b`, so
snapshotting the same file under two spellings yields identical
manifests; `--only` accepts the same spellings, and a manifest
carrying a non-canonical entry path (`./a`) is refused as not
snapshot-shaped. Paths printed to stdout/stderr that contain
control characters (newline, escape, ...) print as a JSON string,
so a crafted filename cannot forge a second `verdict:` line or
send escape bytes to the terminal.
Files are opened no-follow, and writing the manifest inside
the tree it describes is refused — root and destination parent are
canonicalized (cwd, `.`/`..`, symlinked directory components) before
the containment check, so `--root . --out manifest.json` refuses on
the first run and every rerun instead of hashing its own previous
manifest. `compare` classifies
exact/changed/missing/new and refuses (exit 2) any manifest that is
not exactly the shape `snapshot` emits — wrong schema/tool, unsorted
or duplicate paths, escaping paths, or a digest that is not 64 hex —
so a hostile or truncated manifest cannot certify a false "exact";
unknown or duplicate JSON members also refuse. `--report` refuses
(exit 2, nothing written) when it would overwrite an input manifest
or land inside a compared tree. Every exit-2 path prints a one-line
reason and path to stderr. `compare-dir` also reports the first
differing byte offset per changed file. No timestamps in manifests
or reports.

`verify` checks selected manifest entries (all, or only `--only`
ones) against the files under `--root`, without walking the tree:
exit 0 exact, 1 different (missing/changed entries named), 2
refusal (bad manifest, `--only` naming an entry not in the
manifest, entry path escaping the root, symlinked entry). This
covers a delivered pair whose sibling file was deleted after the
run: `verify evidence.json --root DIR --only export.sql` still
proves the remaining file. An entry that cannot be looked at
(unreadable parent folder, I/O error) refuses with exit 2 and the
path — only a genuinely absent entry (not found, or a parent
component that is a file) counts as `missing`. Verifying an
empty manifest refuses with exit 2 ("nothing to check"): it
would prove nothing about any folder, so an exact verdict would
certify a snapshot of the wrong tree. Comparing two empty
manifests stays exact (exit 0); snapshotting an empty folder
still succeeds.

## Build / test

    export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH
    blood check . && blood test . && blood build . -o bloodpact
    python3 gate.py   # synthetic fixtures; expects ./bloodpact built

## Verified

- Unit tests pass (8/8); gate.py (67/67) covers snapshot determinism,
  digest parity with hashlib, symlink/loop skipping with skipped
  counts, exact/changed/missing/new classification with first-diff
  offset, and refusal of escaping or duplicate includes (including
  symlinked-folder escape, named pipe, `./a` spelling), self-output
  (absolute, relative, `..` and symlinked spellings; relative output
  outside the root still works), `--report` overwriting an input or
  landing in a compared tree, non-UTF-8 names in walks, unknown
  manifest members, duplicate-entry / bad-digest / truncated
  manifests, a file mutated mid-hash, and `verify` on a delivered
  pair with the sibling deleted. v0.2.1 adds: canonical
  entry spelling (`./a.txt` vs `a.txt` identical manifests, compare
  exact; `--only` spellings; non-canonical manifest refused),
  verdict lines carrying only counted fields (exact field sets for
  compare / compare-dir / verify), verify on an unreadable folder
  refusing exit 2 instead of reporting the file missing (run as an
  unprivileged user; parent-is-a-file still counts as missing),
  control-character filenames escaped on stdout and stderr with no
  forged verdict line, and empty-manifest verify refusing while
  empty-vs-empty compare stays exact.
- Earlier scale checks (2026-12-27): hash matches `sha256sum` (small
  binary with NULs, empty file, 1 GiB sparse); 2.2 GiB sparse pair,
  1-byte diff at offset 2,200,000,000 found exactly (6.9s); 1 GiB
  snapshot peak RSS 11.4 MiB.

## Limits

- "Exact" means equal length + SHA-256 digest per file (digest match),
  not a byte-by-byte re-read in `compare`; `compare-dir` does compare
  bytes to find the first difference.
- Mid-hash change detection compares length and mtime/ctime before
  and after hashing; a mutation preserving all three within the
  timestamp granularity would not be caught.
- Windows/macOS, network drives and power loss are untested.
- Not in scope yet: FFmpeg frame / PDF adapters, timing-receipt import.

## License

MIT — see LICENSE.
