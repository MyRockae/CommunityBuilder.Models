from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0039_safe_membership_plan_backfill'),
        ('community_resource', '0015_drive_resource_and_store_folders'),
    ]

    operations = [
        migrations.AddField(
            model_name='resource',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct access to this resource.',
                related_name='resources',
                to='community.communityplan',
            ),
        ),
    ]
