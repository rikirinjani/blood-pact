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

## 2026-12-28 — v0.2.1 small-fix round (local)

Code-run review faults on v0.2.0, each reproduced on synthetic
data before fixing, all taken:

- Same file, two spellings, "different": `--include a.txt` vs
  `--include ./a.txt` produced manifests differing only in the
  recorded path, comparing missing=1 new=1. Entry paths are now
  recorded in canonical spelling (empty and `.` components drop:
  `./a.txt`, `././a.txt`, `sub//b`, `sub/./b`, `a.txt/` all record
  the plain path), `--only` accepts the same spellings (two
  spellings of one entry are a duplicate), `--include .` refuses,
  and a manifest carrying a non-canonical entry path refuses as
  not snapshot-shaped. `..` still refuses as an escape.
- Verify called a file missing when it could not look: with the
  entry's folder unreadable (mode 000, run as an unprivileged
  user) verify reported `missing sub/b` exit 1 for a present,
  unchanged file, because every lstat error was treated as
  "doesn't exist". Only NotFound/NotDir mean missing now; any
  other error refuses exit 2 with the path. Canonicalization
  propagates the same errors instead of resolving lexically.
- Numbers nobody counted: `compare` always printed `skipped=0`
  though it walks nothing, and `verify` printed `new=0
  skipped=0` though it never walks the folder (an extra file
  still showed `new=0`). Verdict lines now carry only counted
  fields: compare `exact/changed/missing/new`, verify
  `exact/changed/missing`, compare-dir all five. The `--report`
  JSON shape is unchanged.
- A filename could write its own verdict line: a file named
  `z\nverdict: exact ...` put a second line starting
  `verdict: exact` into compare output, and escape bytes in a
  name reached the terminal raw. Paths containing control
  characters now print as a JSON string on stdout and stderr
  (report lines, refusal reasons, OS error paths, snapshot
  destination); ordinary paths print unchanged.
- Empty-manifest verify was `exact` exit 0 against any folder.
  It now refuses exit 2 ("nothing to check, manifest has no
  entries") — an empty proof is an operator error. Comparing
  two empty manifests stays exact exit 0 ("same?" has a truthful
  answer), and snapshotting an empty folder still succeeds.

Compatibility: the pipeline consumer invokes only `snapshot`
(no `--include`, fixed staging filenames) and parses the
manifest JSON, strictly requiring exactly the two evidence
entries; it does not parse verdict-line fields and never calls
`verify`, so the field removals and the empty-manifest refusal
cannot affect it. Manifest format is unchanged (walk paths were
already canonical).

Numbers: unit tests 6/6 -> 8/8, gate 48/48 -> 67/67.

Untested: pipeline gate rerun against the v0.2.1 binary (to be
done at integration; the consumer tree was being edited
concurrently), Windows/macOS, network drives, power loss.
