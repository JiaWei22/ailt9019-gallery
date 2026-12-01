# Start here next time

As of 1 December 2026, the source snapshot reproduces the course home, 2.5D
Gallery, project list/details, student Review/Vote, Staff results/export, legacy
W5 app and login. All checked-in identities/projects are fictional. See
CHANGELOG.md for the maintenance toolkit added after the production snapshot.

## Choose the task

| Goal | Start with |
|---|---|
| Continue UI/application work | README quick start, then docs/REUSE.md source map |
| Run a new course/term | docs/NEW_COURSE.md; use a new database and service |
| Deploy a verified version | docs/DEPLOYMENT.md and deploy/ examples |
| Back up or rehearse recovery | docs/BACKUP_RESTORE.md |
| Produce final statistics/Excel | docs/EXPORTS.md |
| Resume the same local test database / fix setup issues | docs/TROUBLESHOOTING.md |

## Known limits to account for

- The source is a snapshot, not the live database. Cloning GitHub does not restore
  real students, projects, assignments, reviews, ballots or protected PDFs.
- The standard demo creates a new synthetic database on every run. It deliberately
  ignores schedule limits unless `--late-window` is selected. It is not production.
  Use `resume_demo.py --database ...` to retain an existing synthetic database;
  that command always enforces its saved schedule and never seeds or migrates.
- The deployment URL prefix is `/gallery-2026/`; the demo prefix is
  `/review-system/w13/`. Changing the production prefix requires a code/config
  review of URLConf, cookies, report links and proxy routes, not just an env edit.
- The site branding and course text are still AILT9019. A new course needs a text,
  dates, asset-source/permission and links review. Logo and photo provenance is in
  `showcase/static/showcase/course/sources.json`; inclusion is not a new license.
- The ballot maximum (5) and assignment target (3) are application constants,
  not configurable EventConfig fields. Change server validation, templates,
  exhibition JS, docs and tests together if the policy changes.
- Staff project summary currently admits event IDs 1–3. Acceptance and TA adapters
  reserve IDs 2 and 3. Prefer a new instance/database for a new term; supporting
  arbitrary event IDs needs a deliberate application change and tests.
- The environment example closes the student entrance with
  `GALLERY_STUDENT_ACCESS=0`. Older settings without this variable use the
  historical `students-open` marker. Review/Vote opening also requires their own
  event configuration. A closed Review/Vote window alone does not hide published
  projects from logged-in students.
- Migration 0015 backfills only the historical 2026 event 1 cutoff. Empty DBs
  migrate before seeding. Do not apply it blindly to another pre-0015 course.
- YouTube playback depends on provider permissions/browser/network. A valid URL
  or HTTP response is not proof that a student can play both videos.
- Reports are retained behind permission checks even though current student
  review instructions focus on two videos. Do not expose materials as public
  Nginx static files.
- SQLite is suitable for the current deployment but load limits depend on disk,
  process count and request rate. The tests are not a concurrency guarantee.
- Review versions are retained. Ballot rows store the latest saved choice set;
  there is no full ballot edit-history model.

## Useful next-agent request

> Clone JiaWei22/ailt9019-gallery at the recorded release tag. Read AGENTS.md,
> README.md and docs/HANDOFF.md. Run the synthetic setup and checks, then implement
> [specific change]. Preserve assignment identities, history and W5 behavior.
> Do not deploy or use private student data without task-specific authorization.

No background monitoring or deployment is installed by the maintenance tools.
Each export/backup is an explicit command. Keep real restore packages and keys in
approved private storage, with a separate inventory identifying the matching
source commit and tested recovery procedure.

Use [PRIVATE_RECOVERY.example.json](PRIVATE_RECOVERY.example.json) as the empty
inventory for that private package. Fill it outside GitHub. It is a checklist,
not evidence that a real backup has been captured or restored.
