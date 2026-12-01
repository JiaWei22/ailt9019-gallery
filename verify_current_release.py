"""Synthetic-only upgrade, late-review, five-vote and Staff export regression."""
import os, uuid, re, html
from pathlib import Path
from datetime import datetime, timedelta, timezone as utc
from io import BytesIO

root=Path(__file__).resolve().parent
os.chdir(root);(root/'local_data').mkdir(exist_ok=True)
os.environ['W13_QA_DB']=str(root/'local_data'/f'qa-release-{uuid.uuid4().hex}.sqlite3')
os.environ['DJANGO_SETTINGS_MODULE']='exhibition_local_settings'
import django
django.setup()
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client
from django.utils import timezone

checks=[]
def ok(value,label):
    assert value,label
    checks.append(label);print('PASS',label)

# Rehearse the deployed data migration with an actual pre-extension record.
ex=MigrationExecutor(connection);target=[('showcase','0014_review_rubric_version')]
ex.migrate(target);old=ex.loader.project_state(target).apps
T=old.get_model('reviews','Team');S=old.get_model('reviews','Student');I=old.get_model('reviews','ReviewerIdentity')
E=old.get_model('showcase','Event');C=old.get_model('showcase','EventConfig');P=old.get_model('showcase','Project');A=old.get_model('showcase','Assignment');R=old.get_model('showcase','Review')
cutoff=datetime(2026,11,27,15,59,tzinfo=utc.utc)
teams=[T.objects.create(name=f'Group {n}') for n in range(1,8)]
person=I.objects.create(student=S.objects.create(student_id='DEMO-001',name='Alex Example',team=teams[0]),code='R-SYN-01')
event=E.objects.create(title='Synthetic release rehearsal',opened=True,deadline=cutoff,project_counter=1)
C.objects.create(event=event,confirmed=True,review_end=cutoff,vote_end=cutoff)
p=P.objects.create(number=1,event=event,team=teams[1],title='Synthetic project 2',published=True,video='aqz-KE-bpKQ',demo_video='M7lc1UVf-VE')
a=A.objects.create(reviewer=person,project=p)
r=R.objects.create(assignment=a,scores=[1]*5,rubric_version=4,strength='Original strength retained.',improvement='Original improvement retained.')
R.objects.filter(pk=r.pk).update(submitted=cutoff-timedelta(hours=1))
assignment_before=list(A.objects.values_list('pk','reviewer_id','project_id','active'))
call_command('migrate',verbosity=0)
from showcase.models import Event,EventConfig,Project,Assignment,Review,Ballot,StaffAccount
from reviews.models import Student,ReviewerIdentity,Team
event=Event.objects.get(pk=event.pk);cfg=EventConfig.objects.get(event=event);r=Review.objects.get(pk=r.pk)
ok(list(Assignment.objects.values_list('pk','reviewer_id','project_id','active'))==assignment_before,'upgrade preserves original assignment rows')
ok(r.first_submitted_at is None and r.pre_extension_submitted_at==cutoff-timedelta(hours=1) and not r.is_late,'upgrade preserves legacy timestamp without inventing first submission')
ok(r.history.get(kind='pre_extension').snapshot['strength']==r.strength,'upgrade retains old scores and both comments')
now=timezone.now();cfg.review_original_end=now-timedelta(days=1);cfg.review_start=None;cfg.review_end=now+timedelta(days=1);cfg.vote_start=None;cfg.vote_end=now+timedelta(hours=1);cfg.save()
settings.W13_DEMO_IGNORE_SCHEDULE=False
student=Student.objects.get(pk=person.student_id);student.set_login_password('Synthetic-Student-2026')
tester=ReviewerIdentity.objects.create(student=Student.objects.create(student_id='DEMO-002',name='Blair Example',team_id=teams[2].pk),code='R-SYN-02');tester.student.set_login_password('Synthetic-Student-2026')
for team in Team.objects.exclude(pk=p.team_id):Project.objects.create(event=event,team=team,title=f'Synthetic project {team.pk}',published=True,video='aqz-KE-bpKQ',demo_video='M7lc1UVf-VE')
tasks=[Assignment.objects.create(reviewer=tester,project=x) for x in Project.objects.filter(event=event).exclude(team=tester.student.team)[:3]]
cfg.participant_codes=[person.code,tester.code];cfg.save(update_fields=['participant_codes'])
staff=StaffAccount(username='demo-staff');staff.set_password('Synthetic-Staff-2026');staff.save()
def token(response,name='csrfmiddlewaretoken'):
    m=re.search(r'name="'+name+r'" value="([^"]+)"',response.content.decode());assert m,name
    return html.unescape(m.group(1))
def login(client,code):
    page=client.get('/w13/login/');return client.post('/w13/login/',{'csrfmiddlewaretoken':token(page),'account':code,'password':'Synthetic-Student-2026'})
c=Client(enforce_csrf_checks=True);ok(login(c,tester.code).status_code==302,'test student password login with CSRF')
saved=[]
for task in tasks:
    url=f'/w13/reviews/{task.pk}/';page=c.get(url)
    ok(all(x in page.content for x in [b'Presentation video',b'Demo video',b'Problem &amp; Purpose']),'both video panels and v4 rubric render')
    data={'csrfmiddlewaretoken':token(page),'revision':token(page,'revision'),'strength':'Synthetic strength with video evidence.','improvement':'Synthetic improvement with an actionable example.',**{f'score{i}':2 for i in range(5)}}
    ok(c.post(url,data).status_code==302,'late review submits successfully')
    review=Review.objects.get(assignment=task);saved.append(review)
    ok(review.is_late and review.first_submitted_at==review.submitted and review.strength==data['strength'] and review.improvement==data['improvement'],'late flag, first timestamp and both comments persist')
ok(b'3 / 3 completed' in c.get('/w13/reviews/').content,'student progress reaches 3/3')
task=tasks[-1];url=f'/w13/reviews/{task.pk}/';page=c.get(url);first=saved[-1].first_submitted_at
data={'csrfmiddlewaretoken':token(page),'revision':token(page,'revision'),'strength':'Edited synthetic strength.','improvement':'Edited synthetic improvement.',**{f'score{i}':1 for i in range(5)}}
ok(c.post(url,data).status_code==302,'late review edits successfully');review=Review.objects.get(assignment=task)
ok(review.first_submitted_at==first and review.submitted>first and review.history.filter(kind='before_edit').exists() and review.history.filter(kind='edit').exists(),'edit keeps first timestamp and both history versions')
ok(c.post(url,data).status_code==409,'stale review cannot overwrite new version')
page=c.get('/w13/vote/');ids=list(Project.objects.filter(event=event).values_list('pk',flat=True)[:5]);ballot={'csrfmiddlewaretoken':token(page),'revision':token(page,'revision'),'choices':ids,'event':event.pk}
ok(c.post('/w13/vote/',ballot).status_code==302 and len(Ballot.objects.get(reviewer=tester).choices)==5,'five-project ballot saves')
page=c.get('/w13/vote/');ballot.update(csrfmiddlewaretoken=token(page),revision=token(page,'revision'),choices=list(Project.objects.filter(event=event).values_list('pk',flat=True)[:6]))
ok(c.post('/w13/vote/',ballot).status_code==200 and len(Ballot.objects.get(reviewer=tester).choices)==5,'sixth project rejected without overwriting ballot')
legacy=Client(enforce_csrf_checks=True);ok(login(legacy,person.code).status_code==302,'legacy on-time student login')
url=f'/w13/reviews/{a.pk}/';page=legacy.get(url);data={'csrfmiddlewaretoken':token(page),'revision':token(page,'revision'),'strength':'Updated on-time strength.','improvement':'Updated on-time improvement.',**{f'score{i}':2 for i in range(5)}}
ok(legacy.post(url,data).status_code==302 and not Review.objects.get(pk=r.pk).is_late,'editing on-time review keeps on-time status')
admin=Client(enforce_csrf_checks=True);page=admin.get('/w13/manage/');ok(admin.post('/w13/manage/',{'csrfmiddlewaretoken':token(page),'username':'demo-staff','password':'Synthetic-Staff-2026'}).status_code==302,'Staff login')
page=admin.get('/w13/manage/review-results/',{'event':event.pk});ok(page.status_code==200 and b'Edited synthetic improvement.' in page.content and b'Late first submission' in page.content,'Staff shows comments and late timestamps')
page=admin.get('/w13/manage/review-results/',{'event':event.pk,'view':'projects','format':'xlsx'})
from openpyxl import load_workbook
book=load_workbook(BytesIO(page.content),data_only=True)
ok(page.status_code==200 and book['Review details'].max_row==5 and 'Review history' in book.sheetnames,'Staff project Excel includes reviews and history')
ok(any('Edited synthetic strength.' in row and 'Edited synthetic improvement.' in row for row in book['Review details'].values),'Excel retains both edited comments')
before=Review.objects.get(assignment=tasks[0]).submitted;cfg.review_end=now-timedelta(minutes=1);cfg.save(update_fields=['review_end']);url=f'/w13/reviews/{tasks[0].pk}/';page=c.get(url)
ok(c.post(url,{'csrfmiddlewaretoken':token(c.get('/w13/vote/'))}).status_code==200 and Review.objects.get(assignment=tasks[0]).submitted==before,'Review deadline rejects writes')
cfg.vote_end=now-timedelta(minutes=1);cfg.save(update_fields=['vote_end']);old=Ballot.objects.get(reviewer=tester).submitted
ok(c.post('/w13/vote/',ballot).status_code==200 and Ballot.objects.get(reviewer=tester).submitted==old,'Vote deadline enforced independently')
print(f'CURRENT RELEASE: {len(checks)} checks passed; synthetic DB only.')
