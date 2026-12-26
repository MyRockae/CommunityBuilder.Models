from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0039_safe_membership_plan_backfill'),
        ('community_quiz', '0007_simplequizsubmission_lesson_placement'),
    ]

    operations = [
        migrations.AddField(
            model_name='simplequiz',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct standalone access to this quiz.',
                related_name='simple_quizzes',
                to='community.communityplan',
            ),
        ),
    ]
