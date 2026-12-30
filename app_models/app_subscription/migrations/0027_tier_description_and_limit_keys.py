from django.db import migrations, models


OLD_LIMIT_KEYS = (
    "max_free_community_groups",
    "max_paid_community_groups",
    "max_active_community_plans",
    "max_free_community_plans",
)


def _finite_int(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return None if value == 0 else value
    return None


def rewrite_limit_keys(apps, schema_editor):
    Tier = apps.get_model("app_subscription", "AppSubscriptionTier")
    for tier in Tier.objects.all().iterator():
        entitlements = dict(tier.entitlements or {})
        limits = dict(entitlements.get("limits") or {})

        if "max_community_groups" not in limits:
            free_groups = limits.get("max_free_community_groups")
            paid_groups = limits.get("max_paid_community_groups")
            free_n = _finite_int(free_groups)
            paid_n = _finite_int(paid_groups)
            if "max_free_community_groups" in limits or "max_paid_community_groups" in limits:
                if free_n is None or paid_n is None:
                    limits["max_community_groups"] = None
                else:
                    limits["max_community_groups"] = free_n + paid_n

        if "max_community_plans" not in limits and "max_active_community_plans" in limits:
            limits["max_community_plans"] = limits.get("max_active_community_plans")

        for key in OLD_LIMIT_KEYS:
            limits.pop(key, None)

        entitlements["limits"] = limits
        if "features" not in entitlements:
            entitlements["features"] = {}
        tier.entitlements = entitlements
        tier.save(update_fields=["entitlements"])


def reverse_limit_keys(apps, schema_editor):
    Tier = apps.get_model("app_subscription", "AppSubscriptionTier")
    for tier in Tier.objects.all().iterator():
        entitlements = dict(tier.entitlements or {})
        limits = dict(entitlements.get("limits") or {})

        if "max_community_groups" in limits:
            groups = limits.pop("max_community_groups")
            limits.setdefault("max_free_community_groups", groups)
            limits.setdefault("max_paid_community_groups", None)

        if "max_community_plans" in limits:
            limits.setdefault("max_active_community_plans", limits.pop("max_community_plans"))
            limits.setdefault("max_free_community_plans", 1)

        limits.pop("max_classrooms", None)
        limits.pop("max_lessons", None)
        entitlements["limits"] = limits
        tier.entitlements = entitlements
        tier.save(update_fields=["entitlements"])


class Migration(migrations.Migration):

    dependencies = [
        ("app_subscription", "0026_remove_subscription_group"),
    ]

    operations = [
        migrations.AddField(
            model_name="appsubscriptiontier",
            name="description",
            field=models.TextField(
                blank=True,
                help_text="Optional marketing description for the tier",
            ),
        ),
        migrations.RunPython(rewrite_limit_keys, reverse_limit_keys),
    ]
