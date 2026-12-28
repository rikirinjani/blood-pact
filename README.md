# blood-pact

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

Exit codes: 0 exact, 1 different, 2 error/usage/refusal.

Manifest (schema 1, tool `bloodpact`): deterministic sorted relative
paths, byte lengths, streamed SHA-256 (64 KiB buffer, bounded memory).
Symlinks and non-regular files are skipped in walks; `--include` paths
escaping the root (`..`, absolute) are rejected, duplicate includes are
refused, files are opened no-follow, and writing the manifest inside
the tree it describes is refused — root and destination parent are
canonicalized (cwd, `.`/`..`, symlinked directory components) before
the containment check, so `--root . --out manifest.json` refuses on
the first run and every rerun instead of hashing its own previous
manifest. `compare` classifies
exact/changed/missing/new and refuses (exit 2) any manifest that is
not exactly the shape `snapshot` emits — wrong schema/tool, unsorted
or duplicate paths, escaping paths, or a digest that is not 64 hex —
so a hostile or truncated manifest cannot certify a false "exact".
`compare-dir` also reports the first differing byte offset per changed
file. No timestamps in manifests or reports.

## Build / test

    export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH
    blood check . && blood test . && blood build . -o bloodpact
    python3 gate.py

## Verified

- Unit tests pass; gate.py covers snapshot determinism, digest parity
  with hashlib, symlink/loop skipping, exact/changed/missing/new
  classification with first-diff offset, and refusal of escaping or
  duplicate includes, self-output (absolute, relative, `..` and
  symlinked spellings; relative output outside the root still works),
  and duplicate-entry / bad-digest / truncated manifests.
- Earlier scale checks (2026-12-27): hash matches `sha256sum` (small
  binary with NULs, empty file, 1 GiB sparse); 2.2 GiB sparse pair,
  1-byte diff at offset 2,200,000,000 found exactly (6.9s); 1 GiB
  snapshot peak RSS 11.4 MiB.

## Limits

- "Exact" means equal length + SHA-256 digest per file (digest match),
  not a byte-by-byte re-read in `compare`; `compare-dir` does compare
  bytes to find the first difference.
- Files changing while being hashed are not detected.
- Not in scope yet: FFmpeg frame / PDF adapters, timing-receipt import.

## License

MIT — see LICENSE.
