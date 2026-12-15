import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community_course_content', '0022_lessondefinition_quiz'),
        ('community_quiz', '0006_quiz_attach_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='simplequizsubmission',
            name='lesson_placement',
            field=models.ForeignKey(
                blank=True,
                help_text='Syllabus row when taken on a lesson. Null for standalone (or legacy) attempts.',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='quiz_submissions',
                to='community_course_content.courselessonplacement',
            ),
        ),
    ]
