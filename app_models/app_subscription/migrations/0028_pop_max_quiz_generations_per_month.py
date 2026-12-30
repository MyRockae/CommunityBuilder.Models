from django.db import migrations


def pop_max_quiz_generations_per_month(apps, schema_editor):
    Tier = apps.get_model("app_subscription", "AppSubscriptionTier")
    for tier in Tier.objects.all().iterator():
        entitlements = dict(tier.entitlements or {})
        limits = entitlements.get("limits")
        if not isinstance(limits, dict) or "max_quiz_generations_per_month" not in limits:
            continue
        limits = dict(limits)
        limits.pop("max_quiz_generations_per_month", None)
        entitlements["limits"] = limits
        if "features" not in entitlements:
            entitlements["features"] = {}
        tier.entitlements = entitlements
        tier.save(update_fields=["entitlements"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("app_subscription", "0027_tier_description_and_limit_keys"),
    ]

    operations = [
        migrations.RunPython(pop_max_quiz_generations_per_month, noop_reverse),
    ]
