from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0039_safe_membership_plan_backfill'),
        ('community_forum', '0004_rename_payment_plans_m2m_to_community_groups'),
    ]

    operations = [
        migrations.AddField(
            model_name='forum',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct access to this forum',
                related_name='forums',
                to='community.communityplan',
            ),
        ),
    ]
