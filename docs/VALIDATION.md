# Reuse release validation

Validated on 1 December 2026 with Python 3.12 and requirements-rehearsal.txt.
All databases and identities used here are synthetic, in new ignored local paths.

| Command | Result |
|---|---|
| `python verify_simplified_journey.py` | 54 checks passed |
| `python verify_account_switching.py` | 28 checks passed |
| `python verify_current_release.py` | 27 checks passed |
| `python -m django test reviews --settings=config.settings` | 41 tests passed |
| `python -m unittest tools.test_reuse -v` | 17 tests passed |

The maintenance suite covers new-course preview/validation, three external
assignments, separate random credentials, preserving an existing password hash,
closed default event, production-prefix login/CSRF and student-to-Staff switching,
empty-course export, read-only enforcement, test/other-event/withdrawn exclusions,
late flags and comments/history, formula-like comments as text, refusal of a
fourth active task or mismatched history, WAL backup of committed transactions,
restore with every table compared, export equivalence after restore, checksum
tampering and existing-path overwrite refusal.

The follow-up audit also covers invalid login identifiers/corrupt password hashes
being rejected before DB creation, resuming a saved synthetic database through a
real loopback HTTP server, student login and static assets with schedule checks
active, unchanged assignments/scores/votes/dates after restart, and refusing
missing/outside/unmigrated databases. The CI matrix runs on Python 3.11 and 3.12.

The application journeys cover the existing 2.5D/list routes, project details,
Review/Vote/Staff behavior, login roles, versioned edits and legacy W5 regression.
See their assertions for exact scope; HTTP integration clients are not real
Safari/Firefox/video playback tests. The Linux CI runs the same commands on each
push/PR; its current result is visible in GitHub Actions.

Deployment files are templates reviewed against the application paths. Installing
the service, real TLS/Nginx validation, production restore, browser video access
and production concurrency testing remain environment-specific steps. No school
server or real course record was changed for this release.

Pre-publication checks scanned the changed files for real roster identifiers,
names, known production credentials, private keys and local machine paths; no
matches. Generated private artifacts are excluded from the repository. The
source manifest remains the original inspected online-source baseline, not a
claim that offline tools or later adaptations have been deployed.
