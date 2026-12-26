from django.db import migrations


PLAN_LIMITS = {
    "max_active_community_plans": 5,
    "max_free_community_plans": 1,
    "min_active_community_plans": 1,
}


def seed_plan_limits(apps, schema_editor):
    Tier = apps.get_model("app_subscription", "AppSubscriptionTier")
    for tier in Tier.objects.all():
        ent = dict(tier.entitlements or {})
        limits = dict(ent.get("limits") or {})
        for key, value in PLAN_LIMITS.items():
            limits.setdefault(key, value)
        ent["limits"] = limits
        if "features" not in ent:
            ent["features"] = {}
        tier.entitlements = ent
        tier.save(update_fields=["entitlements"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("app_subscription", "0024_communitymembersubscription_community_plan"),
    ]

    operations = [
        migrations.RunPython(seed_plan_limits, noop_reverse),
    ]
