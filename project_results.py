"""Staff project results for the selected Gallery activity."""
import re
from io import BytesIO

from django.conf import settings
from django.db import OperationalError, transaction
from django.http import Http404, HttpResponse
from showcase.authentication import session_marker
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from showcase.assignment_plans import participants
from showcase.models import Audit, Review
from showcase.reporting import vote_totals
from showcase.peer_rubric import export_columns, export_scores

def roster_order(group):
    name = group['team'].strip()
    match = re.fullmatch(r'Group\s+(\d+)', name, re.IGNORECASE)
    if match:
        return (0, int(match[1]), name.casefold())
    return (1, 0, name.casefold())


def project_rows(event):
    eligible = set(participants(event).values_list('pk', flat=True))
    groups = {}
    for item in vote_totals(event):
        project = item['project']
        groups[project.pk] = dict(project=project, team=project.team.name, votes=item['votes'], reviews=[], count=0, points=0, average=None)
    reviews = Review.objects.filter(assignment__project__event=event).select_related(
        'assignment__reviewer__student__team').order_by('submitted', 'pk')
    for review in reviews:
        a = review.assignment
        group = groups[a.project_id]
        counted = a.active and group['project'].published and a.reviewer_id in eligible
        total = sum(review.scores)
        group['reviews'].append(dict(review=review, reviewer=a.reviewer.code, name=a.reviewer.student.name or a.reviewer.code, home_group=a.reviewer.student.team.name, total=total, counted=counted))
        if counted:
            group['count'] += 1
            group['points'] += total
    for group in groups.values():
        if group['count']:
            group['average'] = group['points'] / group['count']
    return sorted(groups.values(), key=roster_order)


def workbook(event, groups, labels):
    book = Workbook()
    book.properties.title = event.title
    summary = book.active
    summary.title = 'Project summary'
    detail = book.create_sheet('Review details')
    summary.append(['Project code', 'Group', 'Project', 'Reviews counted', 'Mean score / 10', 'Votes'])
    versions = {item['review'].rubric_version for group in groups for item in group['reviews']}
    score_columns = export_columns(versions)
    detail.append(['Project code', 'Group', 'Project', 'Reviewer ID', 'Counted', *score_columns, 'Total / 10',
                   'One specific strength', 'One actionable improvement', 'Submitted (Hong Kong)', 'Student name', 'Reviewer home group', 'Rubric version', 'First submitted (Hong Kong)', 'Pre-extension saved (Hong Kong)', 'Late first submission', 'Edited after original deadline'])
    def append(sheet, values):
        sheet.append(values)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = 's'
    for g in groups:
        p = g['project']
        prefix = [p.code, g['team'], p.title]
        append(summary, [*prefix, g['count'], g['average'], g['votes']])
        summary.cell(summary.max_row, 5).number_format = '0.00'
        for item in g['reviews']:
            r = item['review']
            append(detail, [*prefix, item['reviewer'], item['counted'], *export_scores(r, score_columns), item['total'],
                            r.strength, r.improvement, timezone.localtime(r.submitted).replace(tzinfo=None), item['name'], item['home_group'], r.rubric_version or 1,timezone.localtime(r.first_submitted_at).replace(tzinfo=None) if r.first_submitted_at else None,timezone.localtime(r.pre_extension_submitted_at).replace(tzinfo=None) if r.pre_extension_submitted_at else None,r.is_late,bool(event.eventconfig.review_original_end and r.submitted>=event.eventconfig.review_original_end)])
    for sheet, widths in [(summary, [16, 20, 58, 20, 21, 12]),
                          (detail, [16, 20, 48, 22, 12, *[24 for _ in score_columns], 15, 62, 62, 25, 30, 22, 16])]:
        sheet.freeze_panes = 'D2'
        sheet.auto_filter.ref = sheet.dimensions
        for i, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(i)].width = width
        for row in sheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical='top')
                if cell.row == 1:
                    cell.fill = PatternFill('solid', fgColor='142647')
                    cell.font = Font(bold=True, color='FFFFFF')
        sheet.row_dimensions[1].height = 32
    from showcase.models import ReviewHistory
    history = book.create_sheet('Review history')
    history.append(['Group', 'Project', 'Student name', 'Version type', 'Saved at (Hong Kong)', 'Recorded at (Hong Kong)', 'Scores', 'Strength', 'Improvement', 'Late first submission'])
    review_ids = [item['review'].pk for group in groups for item in group['reviews']]
    for h in ReviewHistory.objects.filter(review_id__in=review_ids).select_related('review__assignment__project__team','review__assignment__reviewer__student').order_by('review_id','id'):
        a=h.review.assignment
        append(history,[a.project.team.name,a.project.title,a.reviewer.student.name,h.kind,timezone.localtime(h.saved_at).replace(tzinfo=None),timezone.localtime(h.recorded_at).replace(tzinfo=None),str(h.snapshot.get('scores')),h.snapshot.get('strength',''),h.snapshot.get('improvement',''),h.snapshot.get('is_late',False)])
    history.freeze_panes='D2'
    history.auto_filter.ref=history.dimensions
    for i,width in enumerate([18,45,28,22,25,25,24,60,60,24],1): history.column_dimensions[get_column_letter(i)].width=width
    for row in history:
        for cell in row:
            cell.alignment=Alignment(wrap_text=True,vertical='top')
            if cell.row==1:
                cell.fill=PatternFill('solid',fgColor='142647');cell.font=Font(bold=True,color='FFFFFF')
    buffer = BytesIO()
    book.save(buffer)
    response = HttpResponse(buffer.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="gallery-event-{event.pk}-project-results.xlsx"'
    return response


def project_results(request, event, actor, labels):
    # Called only after the existing Staff authentication check.
    if not event or event.pk not in (1, 2, 3):
        raise Http404()
    export = request.GET.get('format') == 'xlsx'
    if export and not getattr(settings, 'W13_WRITES_ENABLED', False):
        return HttpResponse('Audited exports are unavailable in read-only mode.', status=503)
    try:
        with transaction.atomic():
            if export:
                audit = Audit.objects.create(action='export', actor=actor.username,
                                            details={'event': event.pk, 'kind': 'project_results_xlsx'})
            groups = project_rows(event)
            if export:
                response = workbook(event, groups, labels)
                audit.details['rows'] = len(groups)
                audit.save(update_fields=['details'])
                return response
    except OperationalError:
        return HttpResponse('Results temporarily unavailable. Please retry.', status=503)
    return render(request, 'showcase/project_results.html', dict(session_marker=session_marker(request), event=event, nav_event=event, staff=actor, groups=groups))
