from django.db import migrations


def convert_forward(apps, schema_editor):
    from app_models.community.plan_conversion import convert_all_communities

    convert_all_communities(apps)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0039_safe_membership_plan_backfill'),
        ('community_course', '0019_course_community_plans'),
        ('community_forum', '0005_forum_community_plans'),
        ('community_quiz', '0008_simplequiz_community_plans'),
        ('community_meetings', '0006_meeting_community_plans'),
        ('community_resource', '0016_resource_community_plans'),
        ('app_subscription', '0025_community_plan_entitlements'),
    ]

    operations = [
        migrations.RunPython(convert_forward, noop_reverse),
    ]
