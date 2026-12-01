from django.db import migrations, models
import django.db.models.deletion
from datetime import datetime, timezone

def baseline(apps,schema_editor):
    Review=apps.get_model('showcase','Review'); History=apps.get_model('showcase','ReviewHistory'); Config=apps.get_model('showcase','EventConfig')
    db=schema_editor.connection.alias
    cfg=Config.objects.using(db).filter(event_id=1).first()
    if not cfg:return
    original=cfg.review_end
    assert original==datetime(2026,11,27,15,59,tzinfo=timezone.utc), 'Unexpected original deadline'
    cfg.review_original_end=original;cfg.save(using=db,update_fields=['review_original_end'])
    for r in Review.objects.using(db).filter(assignment__project__event_id=1):
        r.pre_extension_submitted_at=r.submitted
        # Existing first times cannot be reconstructed; never fabricate them.
        assert r.submitted<original, 'Existing late record requires manual provenance review'
        r.save(using=db,update_fields=['pre_extension_submitted_at'])
        History.objects.using(db).create(review_id=r.pk,saved_at=r.submitted,kind='pre_extension',snapshot={'assignment_id':r.assignment_id,'scores':r.scores,'strength':r.strength,'improvement':r.improvement,'rubric_version':r.rubric_version,'is_late':False,'first_submitted_at':None,'pre_extension_submitted_at':r.submitted.isoformat()})

class Migration(migrations.Migration):
    dependencies=[('showcase','0014_review_rubric_version')]
    operations=[
        migrations.AddField(model_name='eventconfig',name='review_original_end',field=models.DateTimeField(null=True,blank=True,editable=False)),
        migrations.AddField(model_name='review',name='first_submitted_at',field=models.DateTimeField(null=True,editable=False)),
        migrations.AddField(model_name='review',name='pre_extension_submitted_at',field=models.DateTimeField(null=True,editable=False)),
        migrations.AddField(model_name='review',name='is_late',field=models.BooleanField(default=False,editable=False)),
        migrations.CreateModel(name='ReviewHistory',fields=[('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),('recorded_at',models.DateTimeField(auto_now_add=True)),('saved_at',models.DateTimeField()),('kind',models.CharField(max_length=32)),('snapshot',models.JSONField()),('review',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='history',to='showcase.review'))]),
        migrations.RunPython(baseline,migrations.RunPython.noop),
    ]
