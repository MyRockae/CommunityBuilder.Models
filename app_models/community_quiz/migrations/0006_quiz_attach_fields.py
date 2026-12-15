from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community_quiz', '0005_rename_payment_plans_m2m_to_community_groups'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='simplequiz',
            name='has_attempt_limit',
        ),
        migrations.RemoveField(
            model_name='simplequiz',
            name='is_timed',
        ),
        migrations.AddField(
            model_name='simplequiz',
            name='retain_attempts_days',
            field=models.PositiveIntegerField(
                blank=True,
                help_text='How long to keep answer sheets. Null = later platform default. Not used until a Scheduler job exists.',
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name='simplequiz',
            name='max_attempts',
            field=models.PositiveIntegerField(
                blank=True,
                help_text='Maximum attempts per user (and per lesson placement when attached). Null means unlimited.',
                null=True,
            ),
        ),
    ]
