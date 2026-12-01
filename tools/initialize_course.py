"""Validate a private course manifest; optionally initialize a brand-new database."""
import argparse
import base64
import binascii
import csv
import hashlib
import json
import re
import secrets
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from tools.common import private_file, setup_django, write_json


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError('Every date needs an explicit UTC offset, e.g. +08:00')
    return dt


def video_id(value):
    if not value:
        return ''
    url = urlsplit(value)
    if url.scheme != 'https':
        raise ValueError('Video links must use HTTPS')
    if url.hostname in ('youtu.be',):
        candidate = url.path.strip('/')
    elif url.hostname in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
        candidate = parse_qs(url.query).get('v', [''])[0] if url.path == '/watch' else url.path.rstrip('/').split('/')[-1]
    else:
        raise ValueError('Video links must be YouTube URLs')
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', candidate):
        raise ValueError('Invalid YouTube video ID')
    return candidate


def validate(data):
    if data.get('format') != 1:
        raise ValueError('Expected manifest format 1')
    if type(data.get('assignment_seed', 2026)) is not int:
        raise ValueError('assignment_seed must be an integer')
    event = data['event']
    if not isinstance(event.get('title'), str) or not 1 <= len(event['title']) <= 120:
        raise ValueError('Event title must contain 1–120 characters')
    if not isinstance(event.get('contact', ''), str) or len(event.get('contact', '')) > 200:
        raise ValueError('Event contact must contain at most 200 characters')
    dates = {k: timestamp(event[k]) for k in ('review_start', 'review_original_end', 'review_end', 'vote_start', 'vote_end')}
    if not dates['review_start'] < dates['review_original_end'] <= dates['review_end'] or not dates['vote_start'] < dates['vote_end']:
        raise ValueError('Invalid Review/Vote date ordering')
    students, projects = data['students'], data['projects']
    if not students or not projects:
        raise ValueError('Students and projects are required')
    for key in ('student_id', 'reviewer_id', 'email'):
        values = [s[key].casefold() for s in students if s.get(key)]
        if len(values) != len(set(values)):
            raise ValueError('Duplicate ' + key)
    for s in students:
        for key, limit in [('student_id', 32), ('reviewer_id', 16), ('name', 128), ('group', 32)]:
            if not isinstance(s.get(key), str) or not s[key].strip() or len(s[key]) > limit or s[key] != s[key].strip():
                raise ValueError('Invalid student field: ' + key)
        if not re.fullmatch(r'R-[A-Z0-9]+(?:-[A-Z0-9]+)*', s['reviewer_id']):
            raise ValueError('Reviewer IDs must start with R- and use uppercase letters/digits (optional internal hyphens)')
        if s['student_id'].upper().startswith('R-'):
            raise ValueError('Student IDs must not use the reserved R- login prefix')
        if s.get('email'):
            from django.core.validators import validate_email
            validate_email(s['email'])
        if 'password' in s:
            raise ValueError('Use a private password_hash for existing W5 credentials, never plaintext in the manifest')
        if s.get('password_hash'):
            value = s['password_hash']
            if not isinstance(value, str) or len(value) > 128 or not re.fullmatch(r'pbkdf2_sha256\$[1-9][0-9]*\$[^$\s]+\$[A-Za-z0-9+/]+={0,2}', value):
                raise ValueError('Unsupported password hash; see docs/NEW_COURSE.md')
            try:
                encoded = value.rsplit('$', 1)[1]
                raw_digest = base64.b64decode(encoded, validate=True)
                if len(raw_digest) != 32 or base64.b64encode(raw_digest).decode('ascii') != encoded:
                    raise ValueError('Invalid PBKDF2 SHA-256 digest')
            except (binascii.Error, ValueError) as exc:
                raise ValueError('Malformed password hash; no database created') from exc
    # Login accepts both kinds of identifier; reject cross-student ambiguity.
    owners = {}
    for index, s in enumerate(students):
        for value in (s['student_id'], s['reviewer_id']):
            normalized = value.casefold()
            if normalized in owners and owners[normalized] != index:
                raise ValueError('A student ID collides with another reviewer ID')
            owners[normalized] = index
    groups = [p['group'] for p in projects]
    if len(groups) != len(set(groups)):
        raise ValueError('Only one project per group is supported')
    if set(s['group'] for s in students) - set(groups):
        raise ValueError('Every student group needs its own project in this initializer')
    warnings = []
    for p in projects:
        for key, limit in [('group', 32), ('title', 200), ('short_description', 500), ('description', 100000)]:
            if not isinstance(p.get(key), str) or not p[key].strip() or len(p[key]) > limit or (key == 'group' and p[key] != p[key].strip()):
                raise ValueError('Invalid project field: ' + key)
        if type(p.get('published')) is not bool:
            raise ValueError('Set published explicitly for each project')
        for key in ('presentation_url', 'demo_url'):
            video_id(p.get(key, ''))
            if not p.get(key): warnings.append(p['group'] + ': missing ' + key)
        for key in ('project_url', 'repository_url', 'report_url'):
            if p.get(key):
                u = urlsplit(p[key])
                limit = 2048 if key == 'report_url' else 200
                if u.scheme != 'https' or not u.hostname or u.username or u.password or len(p[key]) > limit:
                    raise ValueError('Invalid optional HTTPS link: ' + key)
    for s in students:
        if sum(p['published'] and p['group'] != s['group'] for p in projects) < 3:
            raise ValueError('Every participant needs at least three published external projects')
    return dates, warnings


def create(data, database, credentials, receipt):
    dates, warnings = validate(data)
    for p in (database, credentials, receipt):
        if Path(p).exists(): raise FileExistsError(p)
    if len({str(Path(p).resolve()) for p in (database, credentials, receipt)}) != 3:
        raise ValueError('Database, credentials and receipt need distinct paths')
    with private_file(database, 'wb'):
        pass
    setup_django(database, readonly=False)
    from django.core.management import call_command
    from django.contrib.auth.hashers import make_password, identify_hasher
    from django.db import transaction, connection
    from reviews.models import Team, Student, ReviewerIdentity
    from showcase.models import Event, EventConfig, Project, ProjectDetails, Assignment, Audit
    from showcase.assignment_plans import build
    call_command('migrate', verbosity=0)
    credentials_rows = []
    with transaction.atomic():
        e = Event.objects.create(title=data['event']['title'], deadline=dates['review_end'], opened=False)
        teams = {p['group']: Team.objects.create(name=p['group']) for p in data['projects']}
        for row in data['students']:
            raw = '' if row.get('password_hash') else secrets.token_urlsafe(18)
            hashed = row.get('password_hash') or make_password(raw, hasher='pbkdf2_sha256')
            identify_hasher(hashed)
            s = Student.objects.create(student_id=row['student_id'], name=row['name'], email=row.get('email') or None,
                                       team=teams[row['group']], password=hashed, issued_password='')
            ReviewerIdentity.objects.create(student=s, code=row['reviewer_id'])
            credentials_rows.append([row['student_id'], row['reviewer_id'], raw, 'existing hash retained' if not raw else 'new password'])
        EventConfig.objects.create(event=e, **dates, confirmed=False, participant_codes=[s['reviewer_id'] for s in data['students']],
                                   contact=data['event'].get('contact', ''), submissions_enabled=False)
        for row in data['projects']:
            p = Project.objects.create(event=e, team=teams[row['group']], title=row['title'], description=row['description'],
                                       short_description=row['short_description'], video=video_id(row.get('presentation_url', '')),
                                       demo_video=video_id(row.get('demo_url', '')), published=row['published'])
            ProjectDetails.objects.create(project=p, **{k: row.get(k, '') for k in ('project_url', 'repository_url', 'report_url')})
        plan = build(e, data.get('assignment_seed', 2026))
        if plan['errors']: raise ValueError('Assignment plan failed validation')
        Assignment.objects.bulk_create([Assignment(reviewer_id=i, project_id=p) for i, p in plan['added']])
        counts = Counter(i for i, p in plan['added'])
        if len(counts) != len(data['students']) or set(counts.values()) != {3}:
            raise ValueError('Expected exactly three assignments per student')
        Audit.objects.create(action='new course initialized', actor='offline initializer',
                             details={'event': e.pk, 'assignment_seed': plan['seed'], 'added': plan['added']})
        # Exclusive writes happen inside the transaction. Failure leaves only a CLOSED schema,
        # not a partially initialized course. No automatic deletion of failed artifacts.
        with private_file(credentials) as stream:
            writer = csv.writer(stream); writer.writerow(['student_id', 'reviewer_id', 'password', 'status']); writer.writerows(credentials_rows)
        write_json(receipt, {'event': e.pk, 'opened': False, 'confirmed': False, 'warnings': warnings,
                             'students': len(data['students']), 'projects': len(data['projects']),
                             'assignments': len(plan['added']), 'assignment_plan': plan,
                             'manifest_sha256': hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()})
    connection.close()
    return {'event': e.pk, 'students': len(data['students']), 'assignments': len(plan['added']), 'opened': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest'); parser.add_argument('--create', action='store_true')
    parser.add_argument('--database'); parser.add_argument('--credentials'); parser.add_argument('--receipt')
    args = parser.parse_args()
    data = json.loads(Path(args.manifest).read_text())
    _, warnings = validate(data)
    if args.create:
        if not all((args.database, args.credentials, args.receipt)): parser.error('--create requires --database, --credentials, --receipt')
        result = create(data, args.database, args.credentials, args.receipt)
    else:
        result = {'mode': 'preview only; no database created', 'students': len(data['students']), 'projects': len(data['projects'])}
    print(json.dumps({**result, 'warnings': warnings}, ensure_ascii=False))


if __name__ == '__main__':
    main()
