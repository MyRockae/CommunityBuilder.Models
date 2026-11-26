"""Purchase eligibility and course entitlement helpers shared by Main API and Payment."""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone

from app_models.community.models import CommunityMember, CommunityGroupAccess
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
    if membership.is_blocked or membership.role == 'applicant':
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


def _active_course_group_access(user, course, community):
    if not user or not getattr(user, 'is_authenticated', False) or course is None or community is None:
        return CommunityGroupAccess.objects.none()
    group_ids = list(course.community_groups.values_list('id', flat=True))
    if not group_ids:
        return CommunityGroupAccess.objects.none()
    now = timezone.now()
    return (
        CommunityGroupAccess.objects.filter(
            user=user,
            community=community,
            community_group_id__in=group_ids,
            is_active=True,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        .select_related('community_group')
        .order_by('community_group__name', 'community_group_id')
    )


def user_has_course_group_access(user, course, community) -> bool:
    """Active CommunityGroupAccess overlap with course.community_groups (no membership required for the query)."""
    return _active_course_group_access(user, course, community).exists()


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
    return [
        {'id': row.community_group_id, 'name': row.community_group.name}
        for row in _active_course_group_access(user, course, community)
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
