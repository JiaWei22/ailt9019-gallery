# AILT9019 Gallery

Reproducible snapshot updated from the production application on **1 December 2026**. Includes the course website, 2.5D exhibition, rubric v4, five-project ballots, late-review timestamps and history, and Staff project results with Excel export. Local fixtures use 50 fictional projects (A01–E50), public sample videos, and three external review assignments per demo student.

## Run from a clean clone

Use Python 3.12 with the pinned dependencies. CI also checks Python 3.11.

```sh
git clone https://github.com/JiaWei22/ailt9019-gallery.git
cd ailt9019-gallery
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-rehearsal.txt
python run_demo.py
```

Open the [course homepage](http://127.0.0.1:8084/review-system/w13/course/). Use port 8086 instead with `python run_demo.py --port 8086` if 8084 is already in use.

| Role | Sign-in page | Demo account | Demo password |
| --- | --- | --- | --- |
| Student | [/review-system/w13/login/](http://127.0.0.1:8084/review-system/w13/login/) | 123456 | 123456 |
| Staff | [/review-system/w13/manage/](http://127.0.0.1:8084/review-system/w13/manage/) | 654321 | Demo-Staff-2026 |

Each run creates a separate SQLite database in `local_data/` and applies all migrations. `python run_demo.py --seed-only` prepares a database without starting the server. The sample data is generated from `demo/projects.json`. YouTube playback and thumbnails require internet access and depend on YouTube availability.

To keep working with the same synthetic records, save the printed database path
and use `python resume_demo.py --database PATH_FROM_PREVIOUS_RUN`. Resume keeps
existing accounts, assignments, reviews, ballots and dates, enforces schedule
checks, and never seeds or migrates. The path must be inside `local_data/`.
See [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for examples and common setup issues.

To check the student and Staff workflows on independent fixtures:

```sh
mkdir -p local_data
python verify_simplified_journey.py
python verify_account_switching.py
python verify_current_release.py
python -m django test reviews --settings=config.settings
python -m unittest tools.test_reuse -v
```

These credentials are local demo accounts only. The default demo binds to loopback and ignores schedule limits. Run `python run_demo.py --late-window` to enforce a simulated original and extended Review deadline and test late submissions. Static assets are served locally with `DEBUG=False`.

Staff project results: [/review-system/w13/manage/review-results/?event=1&view=projects](http://127.0.0.1:8084/review-system/w13/manage/review-results/?event=1&view=projects). The page exports scores, comments and history to Excel. Project peer scores remain separate from the reviewer's participation grade.

See [REUSE.md](docs/REUSE.md) for the source map, production configuration, migration preconditions and continuation workflow. The old W5 application remains in `reviews/`, with synthetic regression fixtures. No real student roster, course submission, review, vote, database, credential or session is included. Production data must be restored separately from an authorized private backup.

## Reuse and handoff toolkit

Start with [HANDOFF.md](docs/HANDOFF.md) and [AGENTS.md](AGENTS.md). For the next
course or operator, the repository also includes:

- [New course setup](docs/NEW_COURSE.md): validate a manifest, generate private
  credentials and initialize a fresh, closed course with three external tasks.
- [Deployment](docs/DEPLOYMENT.md): Nginx, systemd and environment examples;
  deployment requires a separately authorized server operation.
- [Backup and restore](docs/BACKUP_RESTORE.md): consistent SQLite snapshots,
  manifests and verification, restoring only to a new path.
- [Results/export](docs/EXPORTS.md): explicitly roster-scoped, read-only JSON,
  Excel with both comments/history, and vote-distribution charts.

All commands run locally and refuse to overwrite previous outputs. Real course
manifests, passwords, databases and exports belong in private storage, never this
public repository. [CHANGELOG.md](CHANGELOG.md) and `VERSION` identify this release.

The latest fixed reuse release is tagged **`v2026.12.01-reuse.1`**. To start from that
version, use `git clone --branch v2026.12.01-reuse.1 https://github.com/JiaWei22/ailt9019-gallery.git`,
then `git switch -c next-course-work` before making new commits. The original
`v2026.12.01-reuse` tag remains unchanged.
See [VALIDATION.md](docs/VALIDATION.md) for completed checks and their limits.
