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
