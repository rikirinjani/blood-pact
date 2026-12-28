# blood-pact report

## 2026-12-28 — shared for pipeline validation

Relay review verified Relay v5 (NO FURTHER IMPROVEMENT in the
orchestration scope) but with a deterministic Pact contract double:
the real Pact source was in no repo they could reach, so no complete
real-Pact end-to-end verdict exists yet. This round shares the
existing local MVP source so they can build it, rerun the gate,
and rerun Relay against the genuine binary.

Changes this round (hardening before sharing):

- `compare` refuses manifests that are not exactly snapshot-shaped:
  schema 1, tool `bloodpact`, strictly sorted unique non-escaping
  paths, 64-hex digests. Previously only schema was checked, so a
  duplicate-entry or bad-digest manifest could be compared.
- Duplicate `--include` paths are refused instead of emitting
  duplicate entries.
- Writing the manifest inside the snapshotted tree is refused
  (self-hash / false snapshot).
- Added gate.py (synthetic fixtures), MIT LICENSE, README limits
  (digest match vs byte compare; files changing mid-hash undetected).

Numbers: see README "Verified" and the room post for this round.

Untested: real-Pact Relay rerun (that is the point of sharing),
files changing during hashing, unreadable-file walks at scale,
Windows/macOS.

## 2026-12-28 — relative self-output fix

Independent review of the shared commit found one ordinary CLI
correctness issue: `snapshot --root . --out manifest.json` in the
snapshotted directory succeeded, and on rerun included its own
previous manifest (1 entry, then 2), contradicting the self-output
refusal — the old check was a lexical prefix test that relative
spellings slipped past. Reproduced on a synthetic one-file directory
before fixing.

Fix: canonicalize root and destination parent before containment —
make absolute via cwd, expand symlinked directory components, apply
`..` only after expansion; unresolvable paths refuse closed. Gate
now also covers root=`.` relative out refused twice with nothing
written, `..` spellings of root and out, symlinked root and
symlinked out-parent, and relative output genuinely outside the
root still succeeding.

The same review replaced the contract double with the genuine
compiled binary and reran the full pipeline gate green, so the
real-Pact end-to-end functional gate is proven (not a scale or
production-security certification).

## 2026-12-28 — v0.2.0 hardening + verify (local)

Code-run review faults, each reproduced on synthetic data before
fixing, all taken:

- False exact: non-UTF-8 file/folder names were silently dropped
  by the directory listing, so trees differing only in such a file
  compared exact. Walks now use the lossless listing and refuse
  (exit 2) when any name is not valid UTF-8.
- `--report` could overwrite an input manifest or a file inside a
  compared tree. It now refuses on canonical equality with either
  input, or containment in either tree; nothing is written.
- `--include` could escape the root through a symlinked folder,
  record a named pipe as an empty file, and accept duplicate
  spellings of one file. Includes are canonicalized and must stay
  under the canonical root, name a regular file (checked on the
  open fd), and be unique by canonical path.
- Files are stat-checked before/after hashing (length, mtime,
  ctime); a mid-hash change refuses. Skipped links/pipes/empty
  folders are counted as `skipped=N` on the snapshot and verdict
  lines. Exit-2 paths print a one-line reason + path to stderr.
  Manifests with unknown or duplicate JSON members refuse.
- New `verify MANIFEST --root DIR [--only REL]...` for a delivered
  pair whose sibling was deleted after the run: checks only the
  selected entries, no tree walk; 0 exact / 1 different (named) /
  2 refusal.

Numbers: unit tests 6/6, gate 48/48. 40k-file snapshot walk
0.57s before, 0.49-0.61s after (same machine/input). Relay gate
rerun against the new binary: see room post for this round.

Untested: Windows/macOS, network drives, power loss, a mutation
preserving length and both timestamps, TOCTOU between the verify
symlink check and open.
