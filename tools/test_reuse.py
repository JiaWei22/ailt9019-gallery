"""Synthetic maintenance regression; artifacts stay in ignored local_data/qa-* paths."""
import csv
import json
import os
import sqlite3
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from tools.initialize_course import validate, video_id
from tools.sqlite_archive import backup, verify, copy_database, digest

ROOT = Path(__file__).resolve().parent.parent


class ReuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ROOT / 'local_data' / ('qa-tools-' + uuid.uuid4().hex)
        cls.root.mkdir(parents=True)
        cls.source = cls.root / 'course.sqlite3'
        cls.credentials = cls.root / 'credentials.csv'
        cls.receipt = cls.root / 'receipt.json'
        cls.manifest = json.loads((ROOT / 'demo/course.example.json').read_text())
        cls.run_tool('tools.initialize_course', 'demo/course.example.json', '--create',
                     '--database', str(cls.source), '--credentials', str(cls.credentials), '--receipt', str(cls.receipt))
        cls.before_fixtures = digest(cls.source)
        # Populate only the new synthetic DB, never load school settings.
        fixture = r'''
import sys
from tools.common import setup_django
setup_django(sys.argv[1], readonly=False)
from datetime import timedelta
from django.utils import timezone
from django.db import connection
from reviews.models import Student, ReviewerIdentity, Team
from showcase.models import Event, EventConfig, Project, Assignment, Review, ReviewHistory, Ballot
from showcase.late_reviews import snapshot
e=Event.objects.get(pk=1); cfg=e.eventconfig
now=timezone.now(); original=now-timedelta(days=1); end=now+timedelta(days=1)
cfg.review_original_end=original;cfg.review_end=end;cfg.vote_end=end;cfg.save()
people=list(ReviewerIdentity.objects.order_by('pk')); projects=list(Project.objects.filter(event=e).order_by('pk'))
def review(a, late=False, version=4):
    saved=now-timedelta(minutes=30) if late else original-timedelta(hours=1)
    r=Review.objects.create(assignment=a,scores=[1]*5,rubric_version=version,
       strength='=SUM(1,2) literal evidence\n第二行',improvement='Give a concrete counterexample.',is_late=late)
    Review.objects.filter(pk=r.pk).update(submitted=saved, first_submitted_at=saved)
    r.refresh_from_db(); ReviewHistory.objects.create(review=r,saved_at=saved,kind='first_submission',snapshot=snapshot(r))
    return r
rs=[review(a) for a in Assignment.objects.filter(reviewer=people[0])]
rs += [review(a,late=True,version=3) for a in Assignment.objects.filter(reviewer=people[1])[:2]]
r=rs[-1]; ReviewHistory.objects.create(review=r,saved_at=r.submitted,kind='before_edit',snapshot=snapshot(r))
r.strength='Edited late strength.';r.improvement='Edited late improvement.';r.save()
ReviewHistory.objects.create(review=r,saved_at=r.submitted,kind='edit',snapshot=snapshot(r))
# Preserve a legacy on-time snapshot with no reconstructed first timestamp.
r=rs[0]; r.first_submitted_at=None;r.pre_extension_submitted_at=r.submitted
Review.objects.filter(pk=r.pk).update(first_submitted_at=None,pre_extension_submitted_at=r.submitted)
h=r.history.first();h.kind='pre_extension';h.snapshot=snapshot(r);h.save()
ta=ReviewerIdentity.objects.create(code='R-TEST-ONLY',student=Student.objects.create(student_id='SYN-TEST',name='Fictional test account',team=projects[0].team))
review(Assignment.objects.create(reviewer=ta,project=projects[1]),late=True)
Ballot.objects.create(event=e,reviewer=ta,choices=[projects[0].pk])
withdrawn=Project.objects.create(event=e,team=Team.objects.create(name='Group 70'),title='Withdrawn synthetic',published=False)
review(Assignment.objects.create(reviewer=people[0],project=withdrawn,active=False),late=True)
republished=Project.objects.create(event=e,team=Team.objects.create(name='Group 80'),title='Republished synthetic',published=True,vote_reset_at=end)
Ballot.objects.create(event=e,reviewer=people[0],choices=[p.pk for p in projects[:5]])
Ballot.objects.create(event=e,reviewer=people[1],choices=[projects[-1].pk,withdrawn.pk,republished.pk,999999])
b=Ballot.objects.create(event=e,reviewer=people[2],choices=[projects[0].pk]);Ballot.objects.filter(pk=b.pk).update(submitted=end)
other=Event.objects.create(title='Other synthetic activity',deadline=end)
otherp=Project.objects.create(event=other,team=projects[0].team,title='Other event project',published=True)
review(Assignment.objects.create(reviewer=people[1],project=otherp),late=True)
Ballot.objects.create(event=other,reviewer=people[0],choices=[otherp.pk])
connection.close()
'''
        result = subprocess.run([sys.executable, '-c', fixture, str(cls.source)], cwd=ROOT, text=True, capture_output=True)
        if result.returncode: raise AssertionError(result.stderr)
        cls.source_hash = digest(cls.source)
        cls.output = cls.root / 'export'
        cls.export(cls.source, cls.output)
        cls.data = json.loads((cls.output / 'results.json').read_text())

    @classmethod
    def run_tool(cls, module, *args, success=True):
        result = subprocess.run([sys.executable, '-m', module, *args], cwd=ROOT, text=True, capture_output=True)
        if success and result.returncode: raise AssertionError(result.stderr)
        if not success and result.returncode == 0: raise AssertionError('Expected safe refusal: ' + module)
        return result

    @classmethod
    def export(cls, database, output, *extra, success=True):
        return cls.run_tool('tools.export_results', '--database', str(database), '--event', '1',
                            '--roster', 'demo/official-roster.example.json', '--expected-students', '6',
                            '--output-dir', str(output), *extra, success=success)

    def test_initializer_closed_with_exact_external_assignments(self):
        receipt = json.loads(self.receipt.read_text())
        self.assertEqual((receipt['students'], receipt['assignments'], receipt['opened'], receipt['confirmed']), (6, 18, False, False))
        with sqlite3.connect(self.source) as db:
            self.assertEqual(db.execute('SELECT opened FROM showcase_event WHERE id=1').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT confirmed FROM showcase_eventconfig WHERE event_id=1').fetchone()[0], 0)
            self.assertEqual(db.execute('''SELECT count(*) FROM showcase_assignment a
                JOIN showcase_project p ON p.id=a.project_id JOIN reviews_revieweridentity i ON i.id=a.reviewer_id
                JOIN reviews_student s ON s.id=i.student_id WHERE a.active=1 AND p.event_id=1 AND p.team_id=s.team_id''').fetchone()[0], 0)

    def test_generated_passwords_private_and_valid(self):
        from django.contrib.auth.hashers import PBKDF2PasswordHasher
        with self.credentials.open() as stream: rows = list(csv.DictReader(stream))
        self.assertEqual(len({r['password'] for r in rows}), 6)
        with sqlite3.connect(self.source) as db:
            for row in rows:
                hashed, issued = db.execute('SELECT password, issued_password FROM reviews_student WHERE student_id=?', (row['student_id'],)).fetchone()
                self.assertTrue(PBKDF2PasswordHasher().verify(row['password'], hashed));self.assertEqual(issued, '')
        self.assertEqual(self.credentials.stat().st_mode & 0o777, 0o600)

    def test_preview_and_invalid_manifest_do_not_create_database(self):
        result = self.run_tool('tools.initialize_course', 'demo/course.example.json')
        self.assertIn('preview only', result.stdout)
        for mutate in [lambda d: d['students'].append(d['students'][0]),
                       lambda d: d['event'].update(review_end='2020-01-01T00:00:00+08:00'),
                       lambda d: d['event'].update(review_start='2027-11-23T00:00:00'),
                       lambda d: d.update(projects=d['projects'][:2]),
                       lambda d: d['students'][0].update(password='forbidden')]:
            data=json.loads(json.dumps(self.manifest));mutate(data)
            with self.assertRaises(ValueError): validate(data)
        self.assertEqual(video_id('https://youtu.be/aqz-KE-bpKQ'), 'aqz-KE-bpKQ')
        with self.assertRaises(ValueError): video_id('https://evil.example/aqz-KE-bpKQ')

    def test_initializer_refuses_overwrite(self):
        self.run_tool('tools.initialize_course', 'demo/course.example.json', '--create', '--database', str(self.source),
                      '--credentials', str(self.root/'another.csv'), '--receipt', str(self.root/'another.json'), success=False)
        self.assertEqual(digest(self.source), self.source_hash)

    def test_initializer_rejects_unusable_ids_and_corrupt_hashes(self):
        for changed in [{'reviewer_id':'r-new-01'}, {'reviewer_id':'NEW01'},
                        {'student_id':'R-UID'},
                        {'password_hash':'pbkdf2_sha256$1$salt$abc'},
                        {'password_hash':'pbkdf2_sha256$1000$salt$'+('A'*44)}]:
            data=json.loads(json.dumps(self.manifest));data['students'][0].update(changed)
            with self.assertRaises(ValueError):validate(data)
        data=json.loads(json.dumps(self.manifest));data['students'][0]['reviewer_id']='bad-id'
        manifest=self.root/'bad-id.json';manifest.write_text(json.dumps(data))
        target=self.root/'must-not-create.sqlite3'
        self.run_tool('tools.initialize_course',str(manifest),'--create','--database',str(target),
                      '--credentials',str(self.root/'bad-id-credentials.csv'),'--receipt',str(self.root/'bad-id-receipt.json'),success=False)
        self.assertFalse(target.exists())

    def test_resume_existing_database_over_real_loopback_http(self):
        target=self.root/'resume.sqlite3';copy_database(self.source,target)
        with self.credentials.open() as stream:person=next(csv.DictReader(stream))
        code=r'''
import sys,sqlite3,re,html,threading,http.cookiejar,urllib.request,urllib.parse
from pathlib import Path
from resume_demo import prepare
from tools.sqlite_archive import digest
db=Path(sys.argv[1]);before_hash=digest(db)
def records():
    with sqlite3.connect(db) as c:
        return {t:c.execute('SELECT * FROM '+t+' ORDER BY id').fetchall() for t in
                ('showcase_event','showcase_eventconfig','showcase_assignment','showcase_review','showcase_reviewhistory','showcase_ballot','reviews_student')}
before=records();app=prepare(db)
assert digest(db)==before_hash, 'startup must not migrate, seed or reset any records'
from django.conf import settings
assert settings.W13_DEMO_IGNORE_SCHEDULE is False
assert settings.DEBUG is False
from wsgiref.simple_server import make_server,WSGIRequestHandler
class Quiet(WSGIRequestHandler):
    def log_message(self,*args):pass
with make_server('127.0.0.1',0,app,handler_class=Quiet) as server:
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:'+str(server.server_port)
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        page=opener.open(base+'/review-system/w13/login/',timeout=10).read().decode()
        token=html.unescape(re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"',page).group(1))
        response=opener.open(base+'/review-system/w13/login/',urllib.parse.urlencode({'account':sys.argv[2],'password':sys.argv[3],'csrfmiddlewaretoken':token}).encode(),timeout=10)
        assert response.status==200 and response.url.endswith('/review-system/w13/')
        assert b'3 / 3 completed' in opener.open(base+'/review-system/w13/reviews/?event=1',timeout=10).read()
        assert opener.open(base+'/review-system/static/showcase/course/home.css',timeout=10).status==200
        assert opener.open(base+'/review-system/static/showcase/course/campus.jpg',timeout=10).status==200
    finally:
        server.shutdown();thread.join(timeout=5)
assert records()==before, 'login may add session/throttle rows but must retain course records and passwords'
print('persistent local preview and static assets passed')
'''
        r=subprocess.run([sys.executable,'-c',code,str(target),person['reviewer_id'],person['password']],cwd=ROOT,text=True,capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr)

    def test_resume_refuses_missing_outside_and_unmigrated_databases(self):
        from resume_demo import preview_path
        with self.assertRaises(FileNotFoundError):preview_path(self.root/'missing.sqlite3')
        with self.assertRaises(ValueError):preview_path(ROOT/'README.md')
        target=self.root/'unmigrated.sqlite3'
        with sqlite3.connect(target) as db:db.execute('CREATE TABLE placeholder(value TEXT)')
        before=digest(target)
        r=subprocess.run([sys.executable,'resume_demo.py','--database',str(target)],cwd=ROOT,text=True,capture_output=True,timeout=15)
        self.assertNotEqual(r.returncode,0);self.assertIn('never migrates automatically',r.stderr)
        self.assertEqual(digest(target),before)

    def test_new_empty_course_exports_zero_and_retains_existing_hash(self):
        from django.contrib.auth.hashers import PBKDF2PasswordHasher
        data=json.loads(json.dumps(self.manifest))
        hasher=PBKDF2PasswordHasher()
        hashed=hasher.encode('Private-Synthetic-Reused-Password',hasher.salt())
        data['students'][0]['password_hash']=hashed
        manifest=self.root/'reuse-hash.json';manifest.write_text(json.dumps(data))
        db=self.root/'empty.sqlite3';creds=self.root/'empty-credentials.csv'
        self.run_tool('tools.initialize_course',str(manifest),'--create','--database',str(db),
                      '--credentials',str(creds),'--receipt',str(self.root/'empty-receipt.json'))
        with sqlite3.connect(db) as connection:
            self.assertEqual(connection.execute("SELECT password FROM reviews_student WHERE student_id='SYN-001'").fetchone()[0],hashed)
        with creds.open() as stream: rows=list(csv.DictReader(stream))
        self.assertEqual(rows[0]['password'],'');self.assertEqual(rows[0]['status'],'existing hash retained')
        output=self.root/'empty-export';self.export(db,output)
        result=json.loads((output/'results.json').read_text())
        self.assertEqual((result['summary']['reviews'],result['summary']['ballot_students'],result['summary']['valid_selections']),(0,0,0))
        self.assertEqual(result['summary']['review_distribution']['0'],6)

    def test_new_course_student_and_staff_login_with_production_settings(self):
        instance=self.root/'school-layout'; (instance/'state').mkdir(parents=True)
        copy_database(self.source,instance/'state/gallery.sqlite3')
        with self.credentials.open() as stream: person=next(csv.DictReader(stream))
        env={**os.environ,'GALLERY_ROOT':str(instance),'GALLERY_ALLOWED_HOSTS':'testserver',
             'DJANGO_SECRET_KEY':'synthetic-secret-for-isolated-test-only-0123456789',
             'DJANGO_SETTINGS_MODULE':'school_settings','GALLERY_WRITES_ENABLED':'1',
             'GALLERY_ENABLE_TEST_DISPATCH':'0','GALLERY_STUDENT_ACCESS':'0'}
        env.pop('FORCE_SCRIPT_NAME',None)
        code=r'''
import django,sys,re,html
django.setup()
from django.test import Client
from django.conf import settings
from django.db import connection
from showcase.models import StaffAccount
staff=StaffAccount(username='synthetic-staff');staff.set_password('Synthetic-Staff-Password');staff.save()
def token(response):
    return html.unescape(re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"',response.content.decode()).group(1))
c=Client(enforce_csrf_checks=True)
page=c.get('/gallery-2026/login/',secure=True)
assert b'not open to students yet' in page.content and b'2026' not in page.content
settings.GALLERY_STUDENT_ACCESS=True
page=c.get('/gallery-2026/login/',secure=True)
assert page.status_code==200
assert c.post('/gallery-2026/login/',{'account':sys.argv[1],'password':sys.argv[2],'csrfmiddlewaretoken':token(page)},secure=True,HTTP_ORIGIN='https://testserver').status_code==302
assert c.get('/gallery-2026/reviews/?event=1',secure=True).status_code==200
assert c.session.get('w13_identity')
page=c.get('/gallery-2026/manage/',secure=True)
assert c.post('/gallery-2026/manage/',{'username':'synthetic-staff','password':'Synthetic-Staff-Password','csrfmiddlewaretoken':token(page)},secure=True,HTTP_ORIGIN='https://testserver').status_code==302
assert c.session.get('w13_staff') and not c.session.get('w13_identity')
assert c.get('/gallery-2026/manage/review-results/?event=1&view=projects',secure=True).status_code==200
connection.close()
print('student/Staff login and role switch passed')
'''
        result=subprocess.run([sys.executable,'-c',code,person['reviewer_id'],person['password']],env=env,cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(digest(self.source),self.source_hash)

    def test_readonly_export_counts_and_exclusions(self):
        s=self.data['summary']
        self.assertEqual((s['students'],s['reviewers'],s['reviews'],s['on_time_reviews'],s['late_reviews']), (6,2,5,3,2))
        self.assertEqual(s['review_distribution'], {'0':4,'1':0,'2':1,'3':1})
        self.assertEqual((s['ballot_students'],s['valid_selections']), (2,6))
        self.assertEqual(s['ballot_distribution']['5'],1)
        self.assertEqual(s['exclusions'], {'nonroster_reviews':1,'inactive_withdrawn_or_self_reviews':1,'nonroster_ballots':1,
                                         'after_deadline_ballots':1,'choices':{'withdrawn':1,'before_republication':1,'unknown_or_other_event':1}})
        self.assertNotIn('R-TEST-ONLY', json.dumps(self.data))
        self.assertEqual(digest(self.source), self.source_hash)

    def test_excel_comments_history_and_formula_text(self):
        from openpyxl import load_workbook
        wb=load_workbook(self.output/'results.xlsx')
        self.assertEqual(len(wb.sheetnames),7)
        self.assertEqual(wb['Reviews'].max_row,6);self.assertEqual(wb['Review history'].max_row,8)
        headers=[c.value for c in wb['Reviews'][1]]
        strength=headers.index('Strength')+1; improvement=headers.index('Improvement')+1
        for n,r in enumerate(self.data['reviews'],2):
            self.assertEqual(wb['Reviews'].cell(n,strength).value,r['strength'])
            self.assertEqual(wb['Reviews'].cell(n,improvement).value,r['improvement'])
            self.assertEqual(wb['Reviews'].cell(n,strength).data_type,'s')
        self.assertEqual(len(wb['Projects']._charts),1)
        self.assertIn('Valid votes by group',(self.output/'votes.svg').read_text())
        wb.close()

    def test_backup_and_restore_preserve_every_table(self):
        target=self.root/'backup.sqlite3';restored=self.root/'restored.sqlite3'
        backup(self.source,target);manifest=str(target)+'.manifest.json'
        verify(target,manifest)
        self.run_tool('tools.sqlite_archive','restore',str(target),str(restored),'--manifest',manifest)
        with sqlite3.connect(self.source) as a, sqlite3.connect(restored) as b:
            tables=[r[0] for r in a.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            for table in tables:
                self.assertEqual(a.execute(f'SELECT * FROM "{table}"').fetchall(), b.execute(f'SELECT * FROM "{table}"').fetchall())
        out=self.root/'restored-export';self.export(restored,out)
        data=json.loads((out/'results.json').read_text())
        for key in ('students','projects','reviews','review_history','ballots'):self.assertEqual(data[key],self.data[key])

    def test_wal_backup_contains_committed_not_uncommitted_data(self):
        source=self.root/'wal.sqlite3';target=self.root/'wal-backup.sqlite3'
        with sqlite3.connect(source) as db:
            db.execute('PRAGMA journal_mode=WAL');db.execute('CREATE TABLE example(value TEXT)');db.commit()
            db.execute("INSERT INTO example VALUES ('committed')");db.commit()
            db.execute("INSERT INTO example VALUES ('not committed')")
            backup(source,target)
            with sqlite3.connect(target) as check:
                self.assertEqual(check.execute('SELECT value FROM example').fetchall(),[('committed',)])
            db.rollback()

    def test_backup_restore_refuse_existing_paths_and_bad_hash(self):
        existing=self.root/'existing.txt';existing.write_text('keep me')
        with self.assertRaises(FileExistsError):copy_database(self.source,existing)
        self.assertEqual(existing.read_text(),'keep me')
        target=self.root/'tamper.sqlite3';backup(self.source,target)
        manifest=Path(str(target)+'.manifest.json');data=json.loads(manifest.read_text());data['sha256']='0'*64
        wrong=self.root/'wrong-manifest.json';wrong.write_text(json.dumps(data))
        with self.assertRaises(ValueError):verify(target,wrong)

    def test_export_refuses_wrong_roster_and_existing_output(self):
        self.export(self.source,self.output,success=False)
        bad=self.root/'bad-roster.json';bad.write_text('["R-NOT-FOUND"]')
        out=self.root/'bad-output'
        self.export(self.source,out,'--roster',str(bad),success=False)
        self.assertFalse(out.exists())

    def test_export_refuses_history_mismatch_and_extra_assignment(self):
        bad=self.root/'bad-history.sqlite3';copy_database(self.source,bad)
        with sqlite3.connect(bad) as db:db.execute("UPDATE showcase_review SET improvement='untracked mutation' WHERE id=1")
        self.export(bad,self.root/'bad-history-output',success=False)
        extra=self.root/'extra.sqlite3';copy_database(self.source,extra)
        with sqlite3.connect(extra) as db:
            db.execute('UPDATE showcase_assignment SET active=1 WHERE active=0')
            db.execute("UPDATE showcase_project SET published=1 WHERE title='Withdrawn synthetic'")
        self.export(extra,self.root/'extra-output',success=False)

    def test_readonly_connection_rejects_sql_write(self):
        code='''from tools.common import setup_django
import sys
setup_django(sys.argv[1])
from django.db import connection, OperationalError
try:
    connection.cursor().execute("UPDATE showcase_event SET opened=1")
except OperationalError:
    print("write rejected")
else:
    raise RuntimeError("read-only guard failed")
finally:
    connection.close()
'''
        result=subprocess.run([sys.executable,'-c',code,str(self.source)],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertIn('write rejected',result.stdout)
        self.assertEqual(digest(self.source),self.source_hash)


if __name__ == '__main__':
    unittest.main()
