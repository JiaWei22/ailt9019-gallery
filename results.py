from showcase.authentication import session_marker
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from showcase.authentication import staff_identity
from showcase.views import event_for,LABELS
from showcase.models import Review
from showcase.peer_rubric import labels_for, limits_for
from showcase.reporting import progress

@never_cache
@require_safe
def review_results(request):
    actor=staff_identity(request)
    if not actor:
        return redirect('showcase:manage')
    event=event_for(request)
    if request.GET.get('view') == 'projects':
        from project_results import project_results
        return project_results(request, event, actor, LABELS)
    summary=progress(event)
    indexed={p['reviewer']:p for p in summary}
    reviews=Review.objects.filter(assignment__project__event=event).select_related('assignment__project__team','assignment__reviewer__student__team').order_by('-submitted','pk')
    rows=[]
    for r in reviews:
        a=r.assignment
        rows.append((r,a.project,a.reviewer.code,list(zip(labels_for(r),r.scores,limits_for(r))),sum(r.scores),indexed.get(a.reviewer.code)))
    return render(request,'showcase/review_results.html',dict(session_marker=session_marker(request),staff=actor,event=event,nav_event=event,rows=rows,
                  finished=sum(p['completed']==3 for p in summary),participants=len(summary)))
