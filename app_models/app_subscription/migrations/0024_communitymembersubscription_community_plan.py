import django.db.models.deletion
from django.db import migrations, models


def point_default_group_subscriptions_at_free_plan(apps, schema_editor):
    """
    Point leftover subscriptions at the community Free plan only when the
    subscription is on the default hobby-plan group. Extra-group subscriptions
    stay unconverted for review.
    """
    CommunityMemberSubscription = apps.get_model("app_subscription", "CommunityMemberSubscription")
    CommunityPlan = apps.get_model("community", "CommunityPlan")
    CommunityGroup = apps.get_model("community", "CommunityGroup")

    hobby_group_ids = set(
        CommunityGroup.objects.filter(name__iexact="hobby plan").values_list("id", flat=True)
    )
    free_plans = {
        plan.community_id: plan.id
        for plan in CommunityPlan.objects.filter(is_default=True, is_free=True)
    }
    for row in CommunityMemberSubscription.objects.filter(
        community_plan__isnull=True,
        community_group_id__in=hobby_group_ids,
    ).iterator():
        plan_id = free_plans.get(row.community_id)
        if plan_id:
            row.community_plan_id = plan_id
            row.save(update_fields=["community_plan_id"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("app_subscription", "0023_learning_companion_all_tiers"),
        ("community", "0039_safe_membership_plan_backfill"),
    ]

    operations = [
        migrations.AddField(
            model_name="communitymembersubscription",
            name="community_plan",
            field=models.ForeignKey(
                blank=True,
                help_text="Membership plan this subscription is for. Required for new rows.",
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="member_subscriptions",
                to="community.communityplan",
            ),
        ),
        migrations.AlterField(
            model_name="communitymembersubscription",
            name="community_group",
            field=models.ForeignKey(
                blank=True,
                help_text="Historical group tier for leftover rows.",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="member_subscriptions",
                to="community.communitygroup",
            ),
        ),
        migrations.AlterField(
            model_name="communitymembersubscription",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "Pending Payment"),
                    ("active", "Active"),
                    ("cancelled", "Cancelled"),
                    ("expired", "Expired"),
                    ("superseded", "Superseded"),
                ],
                default="pending",
                help_text="Current status of the subscription",
                max_length=20,
            ),
        ),
        migrations.AlterUniqueTogether(
            name="communitymembersubscription",
            unique_together=set(),
        ),
        migrations.RunPython(point_default_group_subscriptions_at_free_plan, noop_reverse),
    ]
