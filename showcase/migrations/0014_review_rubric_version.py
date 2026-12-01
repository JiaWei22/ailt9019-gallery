from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('showcase', '0013_final_report_url')]
    operations = [
        migrations.AddField(
            model_name='review',
            name='rubric_version',
            field=models.PositiveSmallIntegerField(null=True, editable=False),
        ),
    ]
