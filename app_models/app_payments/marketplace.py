"""Community marketplace PaymentTransaction filters (membership, store, course, event)."""

from __future__ import annotations

from typing import Iterable, Optional

from django.db.models import Case, CharField, Q, QuerySet, Value, When

from app_models.app_payments.models import PaymentTransaction
from app_models.community_store.models import StoreProductKind

SOURCE_MEMBERSHIP = 'membership'
SOURCE_COURSE = 'course'
SOURCE_STORE = 'store'
SOURCE_EVENT = 'event'
SOURCES = (SOURCE_MEMBERSHIP, SOURCE_COURSE, SOURCE_STORE, SOURCE_EVENT)

_TX_MEMBERSHIP = 'community_member_subscription'
_TX_STORE = 'store_purchase'
_TX_EVENT = 'event_registration'


def marketplace_q(
    *,
    community_id: Optional[int] = None,
    community_ids: Optional[Iterable[int]] = None,
    source: Optional[str] = None,
) -> Q:
    ids = None
    if community_id is not None:
        ids = [community_id]
    elif community_ids is not None:
        ids = list(community_ids)

    membership = Q(transaction_type=_TX_MEMBERSHIP)
    course = Q(
        transaction_type=_TX_STORE,
        store_purchase__product__product_kind=StoreProductKind.COURSE,
    )
    store = Q(transaction_type=_TX_STORE) & ~Q(
        store_purchase__product__product_kind=StoreProductKind.COURSE,
    )
    event = Q(transaction_type=_TX_EVENT)

    if ids is not None:
        membership &= Q(community_member_subscription__community_id__in=ids)
        course &= Q(store_purchase__product__store__community_id__in=ids)
        store &= Q(store_purchase__product__store__community_id__in=ids)
        event &= Q(event_registration__event__community_id__in=ids)

    by_source = {
        SOURCE_MEMBERSHIP: membership,
        SOURCE_COURSE: course,
        SOURCE_STORE: store,
        SOURCE_EVENT: event,
    }
    if source:
        q = by_source.get(source)
        if q is None:
            return Q(pk__in=[])
        return q
    return membership | course | store | event


def marketplace_transactions(
    *,
    community_id: Optional[int] = None,
    community_ids: Optional[Iterable[int]] = None,
    source: Optional[str] = None,
) -> QuerySet:
    return PaymentTransaction.objects.filter(
        marketplace_q(community_id=community_id, community_ids=community_ids, source=source)
    )


def annotate_source(qs: QuerySet) -> QuerySet:
    return qs.annotate(
        source=Case(
            When(transaction_type=_TX_MEMBERSHIP, then=Value(SOURCE_MEMBERSHIP)),
            When(
                transaction_type=_TX_STORE,
                store_purchase__product__product_kind=StoreProductKind.COURSE,
                then=Value(SOURCE_COURSE),
            ),
            When(transaction_type=_TX_STORE, then=Value(SOURCE_STORE)),
            When(transaction_type=_TX_EVENT, then=Value(SOURCE_EVENT)),
            default=Value(''),
            output_field=CharField(),
        )
    )


def marketplace_title(tx: PaymentTransaction) -> str:
    if tx.transaction_type == _TX_MEMBERSHIP:
        sub = tx.community_member_subscription
        group = getattr(sub, 'community_group', None) if sub else None
        return (group.name if group else '') or 'Membership'
    if tx.transaction_type == _TX_STORE:
        purchase = tx.store_purchase
        product = getattr(purchase, 'product', None) if purchase else None
        kind = getattr(product, 'product_kind', None) if product else None
        name = (getattr(product, 'name', None) or '').strip() if product else ''
        if kind == StoreProductKind.COURSE:
            return name or 'Course sale'
        return name or 'Store sale'
    if tx.transaction_type == _TX_EVENT:
        reg = tx.event_registration
        event = getattr(reg, 'event', None) if reg else None
        title = (getattr(event, 'title', None) or '').strip() if event else ''
        return title or 'Event ticket'
    return ''


MARKETPLACE_SELECT_RELATED = (
    'community_member_subscription__user',
    'community_member_subscription__community_group',
    'store_purchase__product',
    'event_registration__event',
)
