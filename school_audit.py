from django.shortcuts import render,get_object_or_404
from django.http import HttpResponseForbidden
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from showcase.authentication import session_marker,staff_identity
from showcase.assignment_plans import participants
from showcase.models import Event,Assignment
@never_cache
@require_safe
def assignments(request):
    actor=staff_identity(request)
    if not actor:return HttpResponseForbidden()
    event=get_object_or_404(Event,pk=1)
    people=list(participants(event).select_related('student__team'))
    tasks={person.pk:[] for person in people}
    unexpected=0
    for row in Assignment.objects.filter(project__event=event,active=True).select_related('project__team').order_by('project__number'):
        if row.reviewer_id in tasks:tasks[row.reviewer_id].append(row.project)
        else:unexpected+=1
    rows=[]
    for person in people:
        projects=tasks[person.pk]
        ok=len(projects)==len({p.pk for p in projects})==3 and all(p.published and p.team_id!=person.student.team_id for p in projects)
        rows.append((person.student.name or person.code,person.student.team.name,projects,ok))
    return render(request,'showcase/assignment_audit.html',dict(session_marker=session_marker(request),rows=rows,failures=sum(not r[3] for r in rows)+unexpected,staff=actor,event=event,nav_event=event))
