from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0039_safe_membership_plan_backfill'),
        ('community_course', '0018_course_featured_at'),
    ]

    operations = [
        migrations.AddField(
            model_name='course',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct access to this course',
                related_name='courses',
                to='community.communityplan',
            ),
        ),
        migrations.AddField(
            model_name='coursebundle',
            name='community_plans',
            field=models.ManyToManyField(
                blank=True,
                help_text='Membership plans that have direct access to this classroom',
                related_name='course_bundles',
                to='community.communityplan',
            ),
        ),
    ]
