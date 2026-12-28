# blood-pact

Status: v0.2.0 built and gated locally on synthetic fixtures.

Tiny local artifact-regression auditor in Blood (0.0.22). Byte-exact
evidence: did two builds produce exactly the same output? SHA-256 here
is regression evidence, not cryptographic attestation (Blood crypto is
pre-alpha/unaudited). Experimental.

This is the evidence stage of the Mask/Delta/Forge/Relay pipeline:
Relay snapshots a staging directory holding the masked export and the
Delta report, and strictly validates the manifest's schema, tool name
and entries before committing the pair.

## Usage

    bloodpact snapshot --root DIR --out baseline.json [--include REL]...
    bloodpact compare baseline.json candidate.json [--report result.json]
    bloodpact compare-dir A B [--report result.json]
    bloodpact verify MANIFEST.json --root DIR [--only REL]...

Exit codes: 0 exact, 1 different, 2 error/usage/refusal.

Manifest (schema 1, tool `bloodpact`): deterministic sorted relative
paths, byte lengths, streamed SHA-256 (64 KiB buffer, bounded memory).
Symlinks, non-regular files and empty folders are skipped in walks
and counted as `skipped=N` on the snapshot/verdict line; a directory
containing a non-UTF-8 name refuses the whole walk (exit 2) rather
than silently omitting that entry. A file whose length or timestamps
change while it is being hashed refuses. `--include` paths must stay
inside the root after canonical resolution (a symlinked folder
component cannot escape it), must name a regular file, and duplicate
includes under any spelling (`a`, `./a`, `sub/../a`) are refused.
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
proves the remaining file.

## Build / test

    export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH
    blood check . && blood test . && blood build . -o bloodpact
    python3 gate.py

## Verified

- Unit tests pass (6/6); gate.py (48/48) covers snapshot determinism,
  digest parity with hashlib, symlink/loop skipping with skipped
  counts, exact/changed/missing/new classification with first-diff
  offset, and refusal of escaping or duplicate includes (including
  symlinked-folder escape, named pipe, `./a` spelling), self-output
  (absolute, relative, `..` and symlinked spellings; relative output
  outside the root still works), `--report` overwriting an input or
  landing in a compared tree, non-UTF-8 names in walks, unknown
  manifest members, duplicate-entry / bad-digest / truncated
  manifests, a file mutated mid-hash, and `verify` on a delivered
  pair with the sibling deleted.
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
