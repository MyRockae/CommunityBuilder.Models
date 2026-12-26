from django.db import migrations, models
from django.utils import timezone


def move_remaining_group_sales_to_plans(apps, schema_editor):
    """Preserve group IDs/content and billing references before dropping sales fields."""
    alias = schema_editor.connection.alias
    Group = apps.get_model('community', 'CommunityGroup')
    Plan = apps.get_model('community', 'CommunityPlan')
    Price = apps.get_model('community', 'CommunityGroupPrice')
    PlanPrice = apps.get_model('community', 'CommunityPlanPrice')
    Link = apps.get_model('community', 'CommunityPlanGroup')
    Subscription = apps.get_model('app_subscription', 'CommunityMemberSubscription')
    Earning = apps.get_model('app_payments', 'UserEarning')

    for group in Group.objects.using(alias).all().order_by('pk').iterator():
        prices = list(Price.objects.using(alias).filter(community_group_id=group.pk))
        paid = any(p.amount > 0 for p in prices)
        subscriptions = Subscription.objects.using(alias).filter(community_group_id=group.pk)
        earnings = Earning.objects.using(alias).filter(community_group_id=group.pk)
        if not paid and not subscriptions.exists() and not earnings.exists():
            continue

        # Prefer the same named plan when it already includes this group and
        # matches its former commercial type; never overwrite an existing plan.
        plan = Plan.objects.using(alias).filter(
            community_id=group.community_id, name=group.name, is_free=not paid,
            plan_groups__community_group_id=group.pk,
        ).first()
        if plan is None:
            name = group.name
            if Plan.objects.using(alias).filter(community_id=group.community_id, name=name).exists():
                suffix = f' (group {group.pk})'
                name = group.name[:255-len(suffix)] + suffix
                counter = 2
                while Plan.objects.using(alias).filter(community_id=group.community_id, name=name).exists():
                    suffix = f' (group {group.pk}-{counter})'
                    name = group.name[:255-len(suffix)] + suffix
                    counter += 1
            period = group.billing_period if paid else 'lifetime'
            # An expired fixed-period offer must not be newly enrollable.
            custom_valid = period != 'custom' or (
                group.custom_period_start_at and group.custom_period_end_at
                and group.custom_period_end_at > group.custom_period_start_at
            )
            if not custom_valid:
                raise RuntimeError(f'Group {group.pk} has an invalid custom billing window; correct it before migration.')
            enrollable = bool(group.is_active and (
                period != 'custom' or group.custom_period_end_at > timezone.now()
            ))
            plan = Plan.objects.using(alias).create(
                community_id=group.community_id, name=name, description=group.description,
                avatar_url=group.avatar_url, benefits=group.offerings or {},
                is_free=not paid, is_default=False, is_active=enrollable,
                is_draft=False, is_archived=not enrollable,
                billing_period=period,
                custom_period_start_at=group.custom_period_start_at if period == 'custom' else None,
                custom_period_end_at=group.custom_period_end_at if period == 'custom' else None,
                trial_days=group.trial_days if paid else None,
                referral_bonus_enabled=bool(group.referral_bonus_enabled and paid),
                referral_bonus_percent=group.referral_bonus_percent if paid else 0,
            )
            for price in prices:
                if price.amount > 0:
                    PlanPrice.objects.using(alias).get_or_create(
                        community_plan_id=plan.pk, currency=price.currency.upper(),
                        billing_period=period, defaults={'amount': price.amount},
                    )
        Link.objects.using(alias).get_or_create(community_plan_id=plan.pk, community_group_id=group.pk)
        # Keep IDs, statuses, amounts, gateway IDs and transaction FKs unchanged.
        subscriptions.filter(community_plan_id__isnull=True).update(community_plan_id=plan.pk)
        # Earnings still have a group FK until the separate payments migration.
    if Subscription.objects.using(alias).filter(community_group_id__isnull=False, community_plan_id__isnull=True).exists():
        raise RuntimeError('Unmapped group subscription. No group columns were dropped.')


class Migration(migrations.Migration):
    dependencies = [
        ('community', '0041_communityplan_avatar_url'),
        ('app_subscription', '0025_community_plan_entitlements'),
        ('app_payments', '0014_userearning_referral_commission'),
    ]
    operations = [
        migrations.RunPython(move_remaining_group_sales_to_plans),
        migrations.DeleteModel(name='CommunityGroupJoinRequest'),
        migrations.DeleteModel(name='CommunityGroupPrice'),
        *[migrations.RemoveField(model_name='communitygroup', name=field) for field in (
            'avatar_url', 'billing_period', 'custom_period_start_at', 'custom_period_end_at',
            'offerings', 'is_active', 'is_closed', 'trial_days', 'referral_bonus_enabled',
            'referral_bonus_percent',
        )],
        migrations.AlterField(model_name='communitygroup', name='name', field=models.CharField(max_length=255, help_text='Name of the content group')),
        migrations.AlterField(model_name='communitygroup', name='description', field=models.TextField(blank=True, null=True, help_text='Optional description of the group')),
    ]
