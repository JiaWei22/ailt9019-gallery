# Changelog

## 2026.12.01-reuse

- Added project handoff, agent instructions, new-course initialization and
  deployment/recovery/export guides; documented hardcoded IDs/prefixes/policies.
- Added offline, exclusively-new SQLite backup/restore with integrity, table
  counts, migration and SHA-256 verification; no destructive cleanup.
- Added preview-first new-course manifest validation and fresh DB initialization,
  explicit participants, private credentials and exactly three external reviews.
- Added read-only official-roster export to JSON/Excel/SVG, preserving two comments,
  rubric versions, on-time/late provenance, history and independent vote cutoff.
- Added synthetic maintenance regression checks and CI coverage.
- Made the new deployment template's student-access gate explicit; removed the
  obsolete hardcoded holding-page deadline, preserving legacy marker fallback.
- No production database, private course material or live server configuration
  is included. These additions do not deploy or alter the running school site.

## 2026.12.01 source snapshot

Source commit `bddf0ffa95d0337afee6080a3cf2603bb4010fa0`: current production source,
sanitized local fixtures, fresh-clone instructions, rubric v4, five-choice ballots,
late Review history and 150 synthetic application checks.
