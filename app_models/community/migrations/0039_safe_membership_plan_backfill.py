from django.db import migrations


def backfill_safe_rows(apps, schema_editor):
    """
    Convert only founder-safe rows:
    - applicant role -> member + pending_approval
    - default Free plan per community
    - link the existing hobby plan group to Free
    Extra paid/closed groups and their subscriptions are left unchanged.
    """
    Community = apps.get_model("community", "Community")
    CommunityMember = apps.get_model("community", "CommunityMember")
    CommunityGroup = apps.get_model("community", "CommunityGroup")
    CommunityPlan = apps.get_model("community", "CommunityPlan")
    CommunityPlanGroup = apps.get_model("community", "CommunityPlanGroup")

    CommunityMember.objects.filter(role="applicant").update(
        role="member",
        status="pending_approval",
    )

    for community in Community.objects.all().iterator():
        plan = CommunityPlan.objects.filter(community=community, is_default=True).first()
        if plan is None:
            plan = CommunityPlan.objects.create(
                community=community,
                name="Free",
                description="Default free membership plan",
                is_free=True,
                is_default=True,
                is_draft=False,
                is_active=True,
                is_archived=False,
                billing_period="lifetime",
            )
        group = (
            CommunityGroup.objects.filter(community=community, name__iexact="hobby plan").first()
            or CommunityGroup.objects.filter(community=community).order_by("id").first()
        )
        if group is not None:
            CommunityPlanGroup.objects.get_or_create(
                community_plan=plan,
                community_group=group,
            )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("community", "0038_membership_plans_and_status"),
    ]

    operations = [
        migrations.RunPython(backfill_safe_rows, noop_reverse),
    ]
