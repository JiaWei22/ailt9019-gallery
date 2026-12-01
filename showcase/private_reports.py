import re
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_safe
from django.views.decorators.cache import never_cache

from .assignment_plans import eligible
from .authentication import staff_identity
from .models import Project
from .views import identity


def is_local_preview_report(url):
    origin = getattr(settings, 'W13_LOCAL_REPORT_ORIGIN', '')
    if not re.fullmatch(r'http://127\.0\.0\.1:[0-9]+', origin):
        return False
    return bool(re.fullmatch(
        re.escape(origin) + r'/review-system/w13/reports/[1-9][0-9]*/[1-9][0-9]*/[0-9a-f]{64}\.pdf',
        url,
    ))


@never_cache
@require_safe
def course_report(request, event_id, group, digest):
    staff = staff_identity(request)
    student = None if staff else identity(request)
    if not (staff or student):
        return redirect('showcase:login')
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise Http404
    path = reverse('showcase:course_report', args=[event_id, group, digest])
    project = get_object_or_404(
        Project.objects.select_related('event'), event_id=event_id,
        team__name=f'Group {group}', projectdetails__report_url__endswith=path,
    )
    if not staff:
        if not project.published or not project.event.opened:
            raise Http404
        report_viewers = getattr(settings, 'W13_REPORT_VIEWERS', {}).get(event_id, ())
        if student.code not in report_viewers and not eligible(project.event, student):
            raise Http404
    root = Path(getattr(settings, 'W13_PRIVATE_REPORT_ROOT', settings.BASE_DIR / 'private_gallery_reports'))
    try:
        pdf = (root / (digest + '.pdf')).open('rb')
    except FileNotFoundError:
        raise Http404
    response = FileResponse(pdf, content_type='application/pdf', filename=f'Group-{group:02}-report.pdf')
    response['X-Content-Type-Options'] = 'nosniff'
    return response
