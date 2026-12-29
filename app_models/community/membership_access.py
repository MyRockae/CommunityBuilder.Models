"""Shared membership status and plan-aware group access helpers."""

from django.db.models import Q
from django.utils import timezone

from app_models.community.models import (
    CommunityGroupAccess,
    CommunityMember,
    CommunityPlanGroup,
)
from app_models.app_subscription.models import CommunityMemberSubscription

STAFF_ROLES = ('owner', 'co_owner', 'moderator')
MANAGER_ROLES = STAFF_ROLES


def membership_status_value(membership):
    if membership is None:
        return None
    if membership.is_blocked:
        return 'blocked'
    return membership.status or CommunityMember.STATUS_ACTIVE


def is_staff_membership(membership):
    return bool(membership and membership.role in STAFF_ROLES and not membership.is_blocked)


def is_pending_approval(membership):
    return bool(
        membership
        and not membership.is_blocked
        and membership.status == CommunityMember.STATUS_PENDING_APPROVAL
    )


def is_pending_plan(membership):
    return bool(
        membership
        and not membership.is_blocked
        and membership.status == CommunityMember.STATUS_PENDING_PLAN
    )


def membership_has_entitled_plan(membership, now=None):
    if membership is None:
        return False
    return (
        get_active_plan_subscription(membership.user, membership.community, now=now)
        is not None
    )


def can_enter_member_app(membership):
    if membership is None or membership.left_at is not None or membership.is_blocked:
        return False
    if is_staff_membership(membership):
        return True
    status = membership.status or CommunityMember.STATUS_ACTIVE
    if status != CommunityMember.STATUS_ACTIVE:
        return False
    return membership_has_entitled_plan(membership)


def sync_membership_plan_status(membership):
    """Keep non-staff membership status aligned with the entitled plan."""
    if membership is None or membership.left_at is not None or membership.is_blocked:
        return membership
    if is_staff_membership(membership):
        return membership
    if membership.status == CommunityMember.STATUS_PENDING_APPROVAL:
        return membership
    desired = (
        CommunityMember.STATUS_ACTIVE
        if membership_has_entitled_plan(membership)
        else CommunityMember.STATUS_PENDING_PLAN
    )
    if membership.status != desired:
        membership.status = desired
        membership.save(update_fields=['status'])
    return membership


def membership_access_payload(membership, sync=True):
    """Single access result for my-membership and community detail."""
    if membership is None:
        return None
    if sync:
        membership = sync_membership_plan_status(membership)
    status_value = membership_status_value(membership)
    entitled_plan_id = None
    if not membership.is_blocked and membership.left_at is None:
        subscription = get_active_plan_subscription(membership.user, membership.community)
        if subscription and subscription.community_plan_id:
            entitled_plan_id = subscription.community_plan_id
    can_enter = can_enter_member_app(membership)
    if (
        not membership.is_blocked
        and not is_staff_membership(membership)
        and status_value == CommunityMember.STATUS_ACTIVE
        and entitled_plan_id is None
    ):
        status_value = CommunityMember.STATUS_PENDING_PLAN
        can_enter = False
    return {
        'id': membership.id,
        'status': status_value,
        'member_role': membership.role,
        'can_enter': can_enter,
        'entitled_plan_id': entitled_plan_id,
        'is_pending_plan': status_value == CommunityMember.STATUS_PENDING_PLAN,
    }


def backfill_membership_plan_statuses():
    """Set pending_plan / active from the current entitled plan for non-staff rows."""
    updated_pending_plan = 0
    updated_active = 0
    rows = CommunityMember.objects.filter(left_at__isnull=True).exclude(
        role__in=STAFF_ROLES
    )
    for membership in rows.iterator():
        before = membership.status
        sync_membership_plan_status(membership)
        if membership.status == before:
            continue
        if membership.status == CommunityMember.STATUS_PENDING_PLAN:
            updated_pending_plan += 1
        elif membership.status == CommunityMember.STATUS_ACTIVE:
            updated_active += 1
    return {
        'pending_plan': updated_pending_plan,
        'active': updated_active,
    }


def subscription_is_entitled(subscription, now=None):
    if subscription is None:
        return False
    now = now or timezone.now()
    if subscription.status == 'pending' or subscription.status in ('expired', 'superseded'):
        return False
    if subscription.status == 'active':
        return not (subscription.expires_at and subscription.expires_at <= now)
    if subscription.status == 'cancelled':
        return bool(subscription.expires_at and subscription.expires_at > now)
    return False


def get_active_plan_subscription(user, community, now=None):
    if not user or not community:
        return None
    now = now or timezone.now()
    rows = (
        CommunityMemberSubscription.objects.filter(
            user=user,
            community=community,
            community_plan__isnull=False,
        )
        .select_related('community_plan')
        .order_by('-activated_at', '-id')
    )
    for row in rows:
        if subscription_is_entitled(row, now=now):
            return row
    return None


def user_has_used_community_trial(user, community):
    if not user or not community:
        return False
    return CommunityMemberSubscription.objects.filter(
        user=user,
        community=community,
        is_trial=True,
    ).exists()


def get_plan_group_ids(plan):
    if plan is None:
        return []
    return list(
        CommunityPlanGroup.objects.filter(community_plan=plan).values_list(
            'community_group_id', flat=True
        )
    )


def get_complimentary_group_ids(user, community, now=None):
    if not user or not community:
        return []
    now = now or timezone.now()
    return list(
        CommunityGroupAccess.objects.filter(
            user=user,
            community=community,
            is_active=True,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        .values_list('community_group_id', flat=True)
    )


def get_effective_group_ids(user, community, membership=None):
    """Plan groups plus complimentary grants, only while membership can use them."""
    if not user or not community:
        return []
    if membership is None:
        membership = (
            CommunityMember.objects.active()
            .filter(user=user, community=community)
            .first()
        )
    if membership is None or membership.is_blocked:
        return []
    if is_staff_membership(membership):
        from app_models.community.models import CommunityGroup

        return list(
            CommunityGroup.objects.filter(community=community).values_list(
                'id', flat=True
            )
        )
    if membership.status != CommunityMember.STATUS_ACTIVE:
        return []
    group_ids = set(get_complimentary_group_ids(user, community))
    subscription = get_active_plan_subscription(user, community)
    if subscription and subscription.community_plan_id:
        group_ids.update(get_plan_group_ids(subscription.community_plan))
    return list(group_ids)


def get_entitled_plan_id(user, community, membership=None):
    """Return the member's currently entitled plan id, or None."""
    if not user or not community:
        return None
    if membership is None:
        membership = (
            CommunityMember.objects.active()
            .filter(user=user, community=community)
            .first()
        )
    if membership is None or membership.is_blocked or is_pending_approval(membership):
        return None
    if (
        membership.status != CommunityMember.STATUS_ACTIVE
        and membership.status != CommunityMember.STATUS_PENDING_PLAN
        and not is_staff_membership(membership)
        and membership.status
    ):
        return None
    subscription = get_active_plan_subscription(user, community)
    if subscription and subscription.community_plan_id:
        return subscription.community_plan_id
    return None


def _related_ids(feature, field_name):
    cache = getattr(feature, '_prefetched_objects_cache', None) or {}
    if field_name in cache:
        return {getattr(obj, 'id') for obj in getattr(feature, field_name).all()}
    manager = getattr(feature, field_name, None)
    if manager is None:
        return set()
    return set(manager.values_list('id', flat=True))


def feature_assignment_ids(feature):
    return _related_ids(feature, 'community_groups'), _related_ids(feature, 'community_plans')


def member_has_feature_assignment_access(feature, user, community, membership=None):
    """True when a direct plan link or an effective group grants the feature."""
    group_ids, plan_ids = feature_assignment_ids(feature)
    if not group_ids and not plan_ids:
        return False
    entitled_plan_id = get_entitled_plan_id(user, community, membership=membership)
    if entitled_plan_id and entitled_plan_id in plan_ids:
        return True
    if group_ids:
        return bool(group_ids.intersection(get_effective_group_ids(user, community, membership=membership)))
    return False


def feature_access_q(user, community, membership=None, prefix=''):
    """Q object matching features reachable by the member's plan or groups."""
    entitled_plan_id = get_entitled_plan_id(user, community, membership=membership)
    group_ids = get_effective_group_ids(user, community, membership=membership)
    query = Q()
    matched = False
    if entitled_plan_id:
        query |= Q(**{f'{prefix}community_plans__id': entitled_plan_id})
        matched = True
    if group_ids:
        query |= Q(**{f'{prefix}community_groups__id__in': group_ids})
        matched = True
    if not matched:
        return None
    return query
