# Continuing development and resolving setup issues

Use Python 3.12 for the documented environment. Local setup is tested on macOS
and Linux CI. Native Windows setup is not validated; use a Linux environment
such as WSL if appropriate to your machine. OS/TLS/browser-specific checks still
belong to the deployment rehearsal.

## Start from a fixed release and keep your work on a branch

```sh
git clone --branch v2026.12.01-reuse.1 https://github.com/JiaWei22/ailt9019-gallery.git
cd ailt9019-gallery
git switch -c next-course-work
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-rehearsal.txt
python run_demo.py
```

Cloning a tag initially gives a detached checkout. Create your own branch before
committing new work. Keep the original tag unchanged; tag future verified fixes
separately. The default `main` clone remains suitable for the latest source.

## Keep the previous local test data

`run_demo.py` intentionally creates a fresh database every time. Save the database
path printed on startup. To resume that same synthetic course later:

```sh
python resume_demo.py --database local_data/qa-demo-REPLACE-WITH-PRINTED-ID.sqlite3
```

Replace the filename above with the actual path; it is not a real checked-in DB.
You can also preview the synthetic NEW_COURSE example with:

```sh
python resume_demo.py --database local_data/new-term.sqlite3
```

Resume only accepts an existing `.sqlite3` file inside this checkout's
`local_data/`. It binds to 127.0.0.1, keeps accounts/assignments/records/dates,
checks schema compatibility, and never seeds or migrates. It enforces the saved
date windows; a closed/expired course stays closed. Do not use production data
with this local preview, which uses demo security settings.

The new-course example has generated student passwords in the private credentials
CSV and no Staff account. To create a local Staff account interactively:

```sh
GALLERY_LOCAL_DB="$PWD/local_data/new-term.sqlite3" python -m django create_w13_staff local-admin --settings=resume_settings
```

The command refuses an existing username. Use its prompted password at the local
Staff page. Open/confirm only the synthetic event you intend to test. Missing
protected PDFs are not restored by either preview command.

## Common symptoms

| Symptom | Check/action |
|---|---|
| Import/module error | Confirm `python` is from `.venv`, then install the pinned requirements. |
| Port already in use | Add `--port 8086` to either preview command; do not stop another service. |
| Previous local reviews disappeared | Locate the previous printed DB path and use `resume_demo.py`; the fresh demo uses a different DB. |
| New-course Reviewer ID cannot be imported | Use uppercase `R-...`; the application routes `R-` logins as reviewer codes. Student UIDs must not use that prefix. |
| Imported password hash rejected | Re-export the intact private Django PBKDF2 hash. Do not guess a password or strip its salt/digest. Structural validation cannot prove knowledge of the original password. |
| Student entrance shows a holding page | Production template needs `GALLERY_STUDENT_ACCESS=1`; inspect the intended instance's environment. |
| POST/login returns 503 | `GALLERY_WRITES_ENABLED=0` blocks POSTs including login. Coordinate any production change with the operator. |
| Review/Vote stays closed | Check event opened/confirmed, separate date windows and saved timezone. Resume keeps these rules active. |
| CSRF failure | Use the right host/prefix and HTTPS configuration; do not disable CSRF to bypass a proxy/cookie problem. |
| CSS/JS/font 404 | Check `collectstatic`, Nginx static alias, directory permissions and preservation of `/gallery-2026/`. |
| YouTube iframe cannot play | Check the external YouTube link and its sharing/embedding policy in the target browser. A thumbnail alone proves nothing. |
| Migration 0015 asserts | It belongs to the historical 2026 upgrade. Review REUSE.md and rehearse on a copy; never remove the assertion blindly. |
| Final export stops | Check explicit official roster, three external assignments, timestamps/history and independent Vote deadline; see EXPORTS.md. |
| Backup/restore path already exists | Choose a new output filename. Never overwrite or delete a live DB as a shortcut. |

Retain the command, source commit, error and a synthetic reproduction when seeking
help. Do not paste real credentials, rosters or review text into public issues.
