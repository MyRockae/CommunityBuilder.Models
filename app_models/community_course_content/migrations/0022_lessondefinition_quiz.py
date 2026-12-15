import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community_course_content', '0021_lesson_material_resource_content'),
        ('community_quiz', '0006_quiz_attach_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='lessondefinition',
            name='quiz',
            field=models.ForeignKey(
                blank=True,
                help_text='Optional quiz attached to this lesson definition. One per definition; reuse allowed.',
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='attached_lessons',
                to='community_quiz.simplequiz',
            ),
        ),
    ]
