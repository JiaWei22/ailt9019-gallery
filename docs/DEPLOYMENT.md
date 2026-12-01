# Deployment template and verification order

These files are reviewed examples, not an auto-installer. This update does not
change the school server. Installing/reloading a shared service requires the
owner's authorization. Keep existing W5 and other sites/routes intact.

Example layout (replace consistently if needed):

```text
/srv/gallery/app/          checked-out pinned source
/srv/gallery/venv/         environment installed from requirements-rehearsal.txt
/srv/gallery/state/        private SQLite database and sidecars; service writable
/srv/gallery/materials/    private reports/submissions/media; never public alias
/srv/gallery/static/       collectstatic output; Nginx readable
/srv/gallery/secret        unique secret, service readable, mode 0600
/etc/gallery/gallery.env   private environment; example in deploy/
```

1. Pin a tested commit/tag. Run all README checks locally with synthetic data.
2. Arrange a dedicated non-login service user `gallery` and unused loopback port
   with the server owner. Prepare the directories above. Application code and
   dependencies should be operator-owned; only state/materials need app writes.
   The service uses UMask 0077. Give the web server read/traverse access to
   collected static assets only, never state or private materials.
3. Prepare/validate a NEW course database using NEW_COURSE.md, or restore the same
   course's verified private archive to an isolated path using BACKUP_RESTORE.md.
   Keep the source private database untouched during rehearsal.
4. Supply reviewed `gallery.env` and a new random secret. The default writes-off
   setting also blocks login POSTs. The separate `GALLERY_STUDENT_ACCESS=0` gate
   shows a holding page to students. On the isolated rehearsal service, enable
   both flags to test logins; keep the course event closed until approved to open.
   In older deployments without this new setting, `ROOT/students-open` remains
   the access marker. The example explicitly uses environment flags instead.
5. In the new instance's environment, run these in order:

```sh
cd /srv/gallery/app
set -a
. /etc/gallery/gallery.env
set +a
/srv/gallery/venv/bin/python -m django check --settings=school_settings
/srv/gallery/venv/bin/python -m django check --deploy --settings=school_settings
/srv/gallery/venv/bin/python -m django migrate --plan --settings=school_settings
/srv/gallery/venv/bin/python -m django migrate --settings=school_settings
/srv/gallery/venv/bin/python -m django collectstatic --noinput --settings=school_settings
/srv/gallery/venv/bin/python -m django create_w13_staff new-staff --settings=school_settings
```

Create Staff only on a new instance; that command refuses an existing username.
It prompts for the password without echoing it. Review `check --deploy` findings
with the proxy owner: HTTPS redirection/TLS may be handled upstream; HSTS affects
the shared host and must not be enabled blindly for all school services.

6. Adapt `deploy/gallery.service.example`, preserving an unused service name and
   correct writable paths. Install it only after approval. Validate with
   `systemd-analyze verify /etc/systemd/system/gallery.service` on Linux.
7. Integrate the Nginx location snippet into the authorized HTTPS server block.
   `proxy_pass` intentionally has no URI suffix. Test `nginx -t` before an
   authorized graceful reload. Never replace the full shared Nginx configuration.
8. Validate the real prefix: homepage, CSS, JS, font and images; then student/Staff
   role switching, videos, PDF access if used, 3 Review tasks, saved comments,
   history and five-choice ballot on authorized test records. Check unauthorized
   report access and ensure no raw database/material directory can be downloaded.
9. Match Staff exports against the database and the explicit formal roster.
   Verify backups/restore. Only then enable writes/open the intended event and
   announce its verified URLs and separate deadlines. In the new example, student
   use requires `GALLERY_STUDENT_ACCESS=1`, `GALLERY_WRITES_ENABLED=1`, and an opened,
   confirmed event with an active window. Course home/Staff remain reachable while
   student access is disabled.

For updates to a running course: fresh backup -> isolated migration rehearsal ->
approved maintenance/write pause -> final backup -> migration/static collection
-> approved application reload -> smoke checks -> resume. Never regenerate its
assignments. Code rollback after new writes must retain the new database/history.

`ExecReload` sends HUP to this service's Gunicorn master only. It is provided as
a template, not executed by any repository tool. No timer is installed. Protect
the loopback backend: Django trusts the HTTPS header set by your own proxy.

References: [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/),
[forwarded HTTPS settings](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header),
[Nginx proxy URI behavior](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass).
