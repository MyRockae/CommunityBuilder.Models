"""Convert leftover paid groups into membership plans, then delete every group."""

from __future__ import annotations


FEATURE_LINKS = (
    ('community_course', 'Course', 'courses'),
    ('community_course', 'CourseBundle', 'course_bundles'),
    ('community_forum', 'Forum', 'forums'),
    ('community_quiz', 'SimpleQuiz', 'simple_quizzes'),
    ('community_meetings', 'MeetingSeries', 'meeting_series'),
    ('community_meetings', 'Meeting', 'meetings'),
    ('community_resource', 'Resource', 'resources'),
)


def _models(apps=None):
    if apps is None:
        from app_models.app_subscription.models import CommunityMemberSubscription
        from app_models.community.models import (
            Community,
            CommunityGroup,
            CommunityGroupPrice,
            CommunityMember,
            CommunityPlan,
            CommunityPlanPrice,
        )
        from app_models.community_course.models import Course, CourseBundle
        from app_models.community_forum.models import Forum
        from app_models.community_meetings.models import Meeting, MeetingSeries
        from app_models.community_quiz.models import SimpleQuiz
        from app_models.community_resource.models import Resource

        return {
            'Community': Community,
            'CommunityGroup': CommunityGroup,
            'CommunityGroupPrice': CommunityGroupPrice,
            'CommunityMember': CommunityMember,
            'CommunityPlan': CommunityPlan,
            'CommunityPlanPrice': CommunityPlanPrice,
            'CommunityMemberSubscription': CommunityMemberSubscription,
            'Course': Course,
            'CourseBundle': CourseBundle,
            'Forum': Forum,
            'SimpleQuiz': SimpleQuiz,
            'MeetingSeries': MeetingSeries,
            'Meeting': Meeting,
            'Resource': Resource,
        }
    return {
        'Community': apps.get_model('community', 'Community'),
        'CommunityGroup': apps.get_model('community', 'CommunityGroup'),
        'CommunityGroupPrice': apps.get_model('community', 'CommunityGroupPrice'),
        'CommunityMember': apps.get_model('community', 'CommunityMember'),
        'CommunityPlan': apps.get_model('community', 'CommunityPlan'),
        'CommunityPlanPrice': apps.get_model('community', 'CommunityPlanPrice'),
        'CommunityMemberSubscription': apps.get_model(
            'app_subscription', 'CommunityMemberSubscription'
        ),
        'Course': apps.get_model('community_course', 'Course'),
        'CourseBundle': apps.get_model('community_course', 'CourseBundle'),
        'Forum': apps.get_model('community_forum', 'Forum'),
        'SimpleQuiz': apps.get_model('community_quiz', 'SimpleQuiz'),
        'MeetingSeries': apps.get_model('community_meetings', 'MeetingSeries'),
        'Meeting': apps.get_model('community_meetings', 'Meeting'),
        'Resource': apps.get_model('community_resource', 'Resource'),
    }


def _is_hobby(group):
    return (group.name or '').strip().lower() == 'hobby plan'


def _paid_group_ids(models, community):
    return set(
        models['CommunityGroupPrice'].objects.filter(
            community_group__community=community,
            amount__gt=0,
        ).values_list('community_group_id', flat=True)
    )


def _pick_paid_group(models, community):
    paid_ids = _paid_group_ids(models, community)
    if not paid_ids:
        return None
    groups = list(
        models['CommunityGroup'].objects.filter(community=community, id__in=paid_ids).order_by('id')
    )
    non_hobby = [group for group in groups if not _is_hobby(group)]
    pool = non_hobby or groups
    return pool[0] if pool else None


def _ensure_free_plan(models, community):
    plan = models['CommunityPlan'].objects.filter(community=community, is_default=True).first()
    if plan is not None:
        return plan
    return models['CommunityPlan'].objects.create(
        community=community,
        name='Free',
        description='Default free membership plan',
        is_free=True,
        is_default=True,
        is_draft=False,
        is_active=True,
        is_archived=False,
        billing_period='lifetime',
    )


def _copy_group_features(models, group, plan):
    for _app, model_name, _related in FEATURE_LINKS:
        model = models[model_name]
        for feature in model.objects.filter(community=group.community, community_groups=group):
            feature.community_plans.add(plan)


def _point_subscriptions(models, community, group, plan):
    models['CommunityMemberSubscription'].objects.filter(
        community=community,
        community_group=group,
    ).update(community_plan=plan, community_group=None)


def _create_paid_plan_from_group(models, community, group):
    existing = models['CommunityPlan'].objects.filter(
        community=community, name=group.name
    ).first()
    if existing is not None:
        return existing, False
    plan = models['CommunityPlan'].objects.create(
        community=community,
        name=group.name,
        description=group.description,
        benefits=group.offerings or {},
        is_free=False,
        is_default=False,
        is_draft=False,
        is_active=True,
        is_archived=False,
        billing_period=group.billing_period or 'monthly',
        custom_period_start_at=group.custom_period_start_at,
        custom_period_end_at=group.custom_period_end_at,
        trial_days=group.trial_days,
        referral_bonus_enabled=bool(group.referral_bonus_enabled),
        referral_bonus_percent=group.referral_bonus_percent or 0,
    )
    for price in models['CommunityGroupPrice'].objects.filter(community_group=group):
        models['CommunityPlanPrice'].objects.get_or_create(
            community_plan=plan,
            currency=price.currency,
            billing_period=plan.billing_period,
            defaults={'amount': price.amount},
        )
    return plan, True


def convert_community(models, community):
    groups = list(models['CommunityGroup'].objects.filter(community=community).order_by('id'))
    if not groups:
        _ensure_free_plan(models, community)
        return {'converted': False, 'deleted_groups': 0}

    models['CommunityMember'].objects.filter(community=community, role='applicant').update(
        role='member',
        status='pending_approval',
    )
    free_plan = _ensure_free_plan(models, community)
    paid_group = _pick_paid_group(models, community)
    paid_plan = None
    created_paid = False
    if paid_group is not None:
        paid_plan, created_paid = _create_paid_plan_from_group(models, community, paid_group)
        _copy_group_features(models, paid_group, paid_plan)
        _point_subscriptions(models, community, paid_group, paid_plan)

    for group in groups:
        if paid_group is not None and group.id == paid_group.id:
            continue
        destination = free_plan
        if _paid_group_ids(models, community) and group.id in _paid_group_ids(models, community):
            destination = paid_plan or free_plan
        elif _is_hobby(group):
            destination = free_plan
        _copy_group_features(models, group, destination)
        _point_subscriptions(models, community, group, destination)

    leftover = models['CommunityMemberSubscription'].objects.filter(
        community=community,
        community_group__isnull=False,
    )
    for row in leftover:
        destination = paid_plan if paid_plan and row.community_group_id in _paid_group_ids(models, community) else free_plan
        row.community_plan = row.community_plan or destination
        row.community_group = None
        row.save(update_fields=['community_plan', 'community_group'])

    deleted = models['CommunityGroup'].objects.filter(community=community).count()
    models['CommunityGroup'].objects.filter(community=community).delete()
    return {
        'converted': True,
        'created_paid': created_paid,
        'deleted_groups': deleted,
        'paid_plan_id': getattr(paid_plan, 'id', None),
    }


def convert_all_communities(apps=None):
    models = _models(apps)
    results = []
    for community in models['Community'].objects.all().iterator():
        results.append({'community_id': community.id, **convert_community(models, community)})
    return results
