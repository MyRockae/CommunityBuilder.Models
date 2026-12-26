from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0039_safe_membership_plan_backfill'),
        ('community_meetings', '0005_meeting_room_source'),
    ]

    operations = [
        migrations.AddField(
            model_name='meetingseries',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct access to this series',
                related_name='meeting_series',
                to='community.communityplan',
            ),
        ),
        migrations.AddField(
            model_name='meeting',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct access to this meeting',
                related_name='meetings',
                to='community.communityplan',
            ),
        ),
    ]
