"""Reject plan/group assignments that cross community boundaries."""

from django.core.exceptions import ValidationError
from django.db.models.signals import m2m_changed


def validate_same_community_ids(community_id, related_qs, label):
    if community_id is None:
        return
    if related_qs.exclude(community_id=community_id).exists():
        raise ValidationError(f'{label} must belong to the same community.')


def validate_feature_assignment_ids(feature, *, group_ids=None, plan_ids=None):
    community_id = getattr(feature, 'community_id', None)
    if group_ids is not None:
        from app_models.community.models import CommunityGroup

        validate_same_community_ids(
            community_id,
            CommunityGroup.objects.filter(id__in=list(group_ids)),
            'Groups',
        )
    if plan_ids is not None:
        from app_models.community.models import CommunityPlan

        validate_same_community_ids(
            community_id,
            CommunityPlan.objects.filter(id__in=list(plan_ids)),
            'Plans',
        )


def _handle_assignment_m2m(sender, instance, action, reverse, model, pk_set, **kwargs):
    if action != 'pre_add' or not pk_set:
        return
    related = model.objects.filter(pk__in=pk_set)
    if reverse:
        if related.exclude(community_id=instance.community_id).exists():
            raise ValidationError('Plan, group, and feature assignments must stay in the same community.')
        return
    if related.exclude(community_id=instance.community_id).exists():
        raise ValidationError('Plan, group, and feature assignments must stay in the same community.')


def connect_feature_assignment_signals(feature_model):
    m2m_changed.connect(
        _handle_assignment_m2m,
        sender=feature_model.community_groups.through,
        weak=False,
    )
    m2m_changed.connect(
        _handle_assignment_m2m,
        sender=feature_model.community_plans.through,
        weak=False,
    )
