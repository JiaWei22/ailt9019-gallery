from .models import Review, ReviewHistory

def snapshot(r):
    return {'scores':r.scores,'strength':r.strength,'improvement':r.improvement,'rubric_version':r.rubric_version,
            'assignment_id':r.assignment_id,'is_late':r.is_late,'first_submitted_at':r.first_submitted_at.isoformat() if r.first_submitted_at else None,
            'pre_extension_submitted_at':r.pre_extension_submitted_at.isoformat() if r.pre_extension_submitted_at else None}

def save_review(assignment, old, values, cfg):
    # Called inside the existing transaction, after permission/revision validation.
    if old:
        ReviewHistory.objects.create(review=old,saved_at=old.submitted,kind='before_edit',snapshot=snapshot(old))
    r,created=Review.objects.update_or_create(assignment=assignment,defaults=values)
    if created:
        r.first_submitted_at=r.submitted
        r.is_late=bool(cfg.review_original_end and r.submitted>=cfg.review_original_end)
        r.save(update_fields=['first_submitted_at','is_late'])
    ReviewHistory.objects.create(review=r,saved_at=r.submitted,kind='first_submission' if created else 'edit',snapshot=snapshot(r))
    return r
