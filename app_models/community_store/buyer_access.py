"""Purchase eligibility and course entitlement helpers shared by Main API and Payment."""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone

from app_models.community.models import CommunityMember, CommunityGroupAccess
from app_models.community.membership_access import (
    get_effective_group_ids,
    member_has_feature_assignment_access,
)
from app_models.community_store.models import (
    StoreBuyerAudience,
    StoreProduct,
    StoreProductKind,
    StorePurchase,
)


def is_approved_community_member(user, community) -> bool:
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    try:
        membership = community.community_members.get(user=user)
    except CommunityMember.DoesNotExist:
        return False
    if membership.is_blocked or membership.status == CommunityMember.STATUS_PENDING_APPROVAL:
        return False
    return True


def user_has_completed_course_purchase(user, course) -> bool:
    if not user or not getattr(user, 'is_authenticated', False) or course is None:
        return False
    return StorePurchase.objects.filter(
        buyer_user=user,
        status=StorePurchase.STATUS_COMPLETED,
        product__product_kind=StoreProductKind.COURSE,
        product__course_id=course.pk,
    ).exists()


def _viewer_course_group_ids(user, course, community):
    if not user or not getattr(user, 'is_authenticated', False) or course is None or community is None:
        return []
    group_ids = list(course.community_groups.values_list('id', flat=True))
    if not group_ids:
        return []
    return list(set(get_effective_group_ids(user, community)).intersection(group_ids))


def user_has_course_group_access(user, course, community) -> bool:
    """Direct plan link, plan-derived group, or complimentary group overlap."""
    return member_has_feature_assignment_access(course, user, community)


def course_access_group_rows(course) -> list[dict]:
    """Every group that grants classroom access to this course."""
    if course is None:
        return []
    return [
        {'id': group.id, 'name': group.name}
        for group in course.community_groups.all().order_by('name', 'id')
    ]


def viewer_course_group_rows(user, course, community) -> list[dict]:
    """Groups on this course that the viewer currently belongs to."""
    from app_models.community.models import CommunityGroup

    ids = _viewer_course_group_ids(user, course, community)
    return [
        {'id': group.id, 'name': group.name}
        for group in CommunityGroup.objects.filter(id__in=ids).order_by('name', 'id')
    ]


def user_owns_course(user, course, community) -> bool:
    """Completed course purchase only. Group access does not own the product.

    ``community`` is unused; callers still pass it, and owners are checked separately.
    """
    del community
    return user_has_completed_course_purchase(user, course)


def active_course_sale_product(course) -> StoreProduct | None:
    if course is None:
        return None
    return (
        StoreProduct.objects.filter(
            product_kind=StoreProductKind.COURSE,
            course_id=course.pk,
            is_active=True,
            store__is_active=True,
        )
        .select_related('store')
        .prefetch_related('prices')
        .first()
    )


def viewer_may_buy_store_product(product: StoreProduct, user, community) -> tuple[bool, str | None]:
    """
    Whether this viewer may start checkout for the product.
    Courses always require a signed-in user.
    """
    kind = product.product_kind or StoreProductKind.FILE
    audience = product.buyer_audience or StoreBuyerAudience.ANYONE
    authenticated = bool(user and getattr(user, 'is_authenticated', False))

    if kind == StoreProductKind.COURSE:
        if not authenticated:
            return False, 'Sign in to buy this course.'
        if user_owns_course(user, product.course, community):
            return False, 'You already own this course.'
        # Also reject duplicate purchase row
        if StorePurchase.objects.filter(
            product=product,
            buyer_user=user,
            status=StorePurchase.STATUS_COMPLETED,
        ).exists():
            return False, 'You already own this product.'

    is_member = is_approved_community_member(user, community) if authenticated else False

    if audience == StoreBuyerAudience.MEMBERS:
        if not is_member:
            return False, 'Only community members can buy this product.'
    elif audience == StoreBuyerAudience.NON_MEMBERS:
        if not authenticated:
            return False, 'Sign in to buy this product.'
        if is_member:
            return False, 'This product is only available to non-members.'

    return True, None


def viewer_can_buy_course(user, course, community, sale_product: StoreProduct | None = None) -> bool:
    product = sale_product if sale_product is not None else active_course_sale_product(course)
    if not product or not product.is_active:
        return False
    ok, _ = viewer_may_buy_store_product(product, user, community)
    return ok
