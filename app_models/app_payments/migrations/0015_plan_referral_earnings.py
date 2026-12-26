from django.db import migrations, models
import django
import django.db.models.deletion


def move_referral_earnings(apps, schema_editor):
    alias = schema_editor.connection.alias
    Earning = apps.get_model('app_payments', 'UserEarning')
    Plan = apps.get_model('community', 'CommunityPlan')
    for earning in Earning.objects.using(alias).filter(kind='community_group').select_related(
        'community_member_subscription', 'community_group'
    ).iterator():
        subscription = earning.community_member_subscription
        plan_id = subscription.community_plan_id if subscription else None
        if not plan_id and earning.community_group_id:
            group = earning.community_group
            candidates = Plan.objects.using(alias).filter(
                community_id=earning.community_id, plan_groups__community_group_id=group.pk,
            )
            plan = candidates.filter(name=group.name).first()
            if not plan:
                plan = candidates.filter(name__contains=f' (group {group.pk}').first()
            if not plan and candidates.count() == 1:
                plan = candidates.first()
            plan_id = plan.pk if plan else None
        if not plan_id:
            raise RuntimeError(f'Referral earning {earning.pk} has no verifiable membership plan. Resolve before migration.')
        earning.community_plan_id = plan_id
        earning.kind = 'community_plan'
        earning.save(update_fields=['community_plan', 'kind'], using=alias)


condition = models.Q(kind='community_plan', community_plan__isnull=False, store_product__isnull=True) | models.Q(
    kind='store_product', community_plan__isnull=True, store_product__isnull=False,
)
constraint = (
    models.CheckConstraint(condition=condition, name='userearning_kind_matches_subject')
    if django.VERSION >= (5, 2)
    else models.CheckConstraint(check=condition, name='userearning_kind_matches_subject')
)


class Migration(migrations.Migration):
    dependencies = [
        ('app_payments', '0014_userearning_referral_commission'),
        ('community', '0042_remove_group_selling_fields'),
    ]
    operations = [
        migrations.AddField(
            model_name='userearning', name='community_plan',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                    related_name='referral_earnings', to='community.communityplan',
                                    help_text='Set when kind is community_plan'),
        ),
        migrations.RemoveConstraint(model_name='userearning', name='userearning_kind_matches_subject'),
        migrations.RunPython(move_referral_earnings),
        migrations.RemoveField(model_name='userearning', name='community_group'),
        migrations.AlterField(model_name='userearning', name='kind', field=models.CharField(
            max_length=32, choices=[('community_plan', 'Membership plan'), ('store_product', 'Store product')],
            help_text='How this credit was earned',
        )),
        migrations.AlterField(model_name='userearning', name='community_member_subscription',
                              field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                                    related_name='referral_earnings', to='app_subscription.communitymembersubscription',
                                                    help_text='Plan subscription this commission is tied to (first payment only)')),
        migrations.AddConstraint(model_name='userearning', constraint=constraint),
    ]
