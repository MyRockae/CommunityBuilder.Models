from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone
from django.utils.text import slugify
from app_models.account.models import User
from app_models.shared.models import Tag
from app_models.shared.validators import slug_username_validator


def _current_year():
    return timezone.now().year


class CommunityMemberQuerySet(models.QuerySet):
    def active(self):
        return self.filter(left_at__isnull=True)


class CommunityMemberManager(models.Manager.from_queryset(CommunityMemberQuerySet)):
    pass


class Community(models.Model):
    name = models.CharField(max_length=255)
    alias = models.SlugField(
        max_length=255,
        unique=True,
        db_index=True,
        validators=[slug_username_validator],
        help_text='Unique URL-friendly identifier. Only letters, numbers, hyphens (-) and underscores (_) allowed.',
    )
    summary = models.CharField(max_length=500, blank=True, null=True, help_text='Short summary of the community')
    description = models.TextField(blank=True, null=True)
    public_notes = models.TextField(blank=True, null=True, help_text='Public notes visible to all community members and visitors')
    category = models.CharField(max_length=100, blank=True, null=True, help_text='Community category')
    is_open = models.BooleanField(default=True, help_text='If true, users can join without approval. If false, users become applicants needing approval.')
    restrict_posting_to_owners_moderators = models.BooleanField(default=False, help_text='If true, only owners and moderators can post on the community forum. If false, all members can post.')
    use_logo_only = models.BooleanField(default=False, help_text='If true, the community should be represented only by its logo/avatar without showing the name text. If false, display both logo and name. This is for frontend display purposes.')
    avatar_url = models.URLField(blank=True, null=True)
    banner_url = models.URLField(blank=True, null=True)
    tags = models.ManyToManyField(Tag, related_name='communities', blank=True)
    is_active = models.BooleanField(default=True, help_text='If false, the community is hidden or disabled.')
    is_listed = models.BooleanField(
        default=False,
        help_text=(
            'If false, the community is omitted from the public community directory. '
            'Direct links and membership stay available.'
        ),
    )
    flag_count = models.PositiveIntegerField(default=0, help_text='Number of times the community has been flagged by users.')
    bunny_collection_id = models.CharField(
        max_length=36,
        blank=True,
        null=True,
        help_text='Bunny Stream collection GUID for communities/{id}',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    members = models.ManyToManyField(User, through='CommunityMember', through_fields=('community', 'user'), related_name='communities')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Generate alias from name if not provided
        if not self.alias:
            base_alias = slugify(self.name)
            # Ensure uniqueness (case-insensitive: DBC and dbc are the same alias)
            alias = base_alias
            counter = 1
            while Community.objects.filter(alias__iexact=alias).exclude(pk=self.pk).exists():
                alias = f"{base_alias}-{counter}"
                counter += 1
            self.alias = alias
        
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'Community'
        verbose_name = 'Community'
        verbose_name_plural = 'Communities'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                Lower('alias'),
                name='community_alias_lower_uniq',
            ),
        ]


class CommunitySettings(models.Model):
    """
    Community-scoped configuration (one row per community). Prefer new JSON domains here
    over widening the Community row.
    """

    community = models.OneToOneField(
        Community,
        on_delete=models.CASCADE,
        related_name='settings',
        help_text='Community these settings belong to',
    )
    owner_notification_preferences = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Owner/co-owner notification opt-ins by event type. Keys are stable event ids '
            '(e.g. feedback, public_feed_reply, blog_reply, quiz_submission); '
            'values are typically boolean. Omitted keys are treated as off (opt-in).'
        ),
    )
    companion_guidance = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Owner-supplied Companion reference facts: mission, audience, faqs, '
            'starting_points, escalation. Untrusted content; never system instructions.'
        ),
    )
    member_companion_enabled = models.BooleanField(
        default=False,
        help_text=(
            'Owner opt-in for the member Companion rail. Does not enable a future '
            'owner companion. Preference only; never system instructions.'
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunitySettings'
        verbose_name = 'Community settings'
        verbose_name_plural = 'Community settings'

    def __str__(self):
        return f'Settings for {self.community.name}'


class CommunityMember(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Owner'),
        ('co_owner', 'Co-Owner'),
        ('moderator', 'Moderator'),
        ('contributor', 'Contributor'),
        ('member', 'Member'),
    ]
    STATUS_PENDING_APPROVAL = 'pending_approval'
    STATUS_PENDING_PLAN = 'pending_plan'
    STATUS_ACTIVE = 'active'
    STATUS_CHOICES = [
        (STATUS_PENDING_APPROVAL, 'Awaiting approval'),
        (STATUS_PENDING_PLAN, 'Choose a plan'),
        (STATUS_ACTIVE, 'Active'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_memberships')
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='community_members')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='member')
    status = models.CharField(
        max_length=32,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
        help_text='Membership lifecycle: pending_approval, pending_plan, or active. Blocked is tracked separately.',
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='approved_memberships',
        help_text='User who approved this membership (for join requests)'
    )
    is_blocked = models.BooleanField(default=False, help_text='Whether the user is blocked from the community')
    blocked_at = models.DateTimeField(null=True, blank=True)
    blocked_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='blocked_memberships',
        help_text='User who blocked this member'
    )
    points = models.PositiveBigIntegerField(default=0, help_text='Cumulative points for community leaderboard')
    leaderboard_year = models.PositiveSmallIntegerField(
        default=_current_year,
        help_text='Deprecated: unused for leaderboard resets; cumulative points use points only.',
    )
    referred_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='referred_community_members',
        help_text='Community referrer stamped once when this membership row is created.',
    )
    left_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text='When the user left or was removed. Null means they are still in the community.',
    )

    objects = CommunityMemberManager()

    class Meta:
        db_table = 'CommunityMember'
        verbose_name = 'Community Member'
        verbose_name_plural = 'Community Members'
        unique_together = ['user', 'community']
        ordering = ['-joined_at']

    def clean(self):
        """Validate that only one active owner exists per community"""
        from django.core.exceptions import ValidationError
        
        # Only check if this is being set to owner while still in the community
        if self.role == 'owner' and self.left_at is None:
            existing_owner = CommunityMember.objects.active().filter(
                community=self.community,
                role='owner'
            ).exclude(pk=self.pk if self.pk else None).first()
            
            if existing_owner:
                raise ValidationError(
                    f"A community can only have one owner. {existing_owner.user.email} is already the owner."
                )
    
    def save(self, *args, **kwargs):
        """Override save to call clean validation"""
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email} - {self.community.name} ({self.get_role_display()})"

class CommunityLike(models.Model):
    """Model to track user likes on communities"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_likes')
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='likes')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'CommunityLike'
        verbose_name = 'Community Like'
        verbose_name_plural = 'Community Likes'
        unique_together = ['user', 'community']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.email} liked {self.community.name}"


class CommunityView(models.Model):
    """Model to track community views (who viewed, when). User is nullable for anonymous views."""
    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='community_views',
        help_text='Community that was viewed',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='community_views',
        null=True,
        blank=True,
        help_text='User who viewed; null for anonymous views.',
    )
    viewed_at = models.DateTimeField(auto_now_add=True, help_text='When the view was recorded')
    referrer_url = models.URLField(max_length=2048, blank=True, null=True, help_text='URL of the referring page')
    referrer_domain = models.CharField(max_length=255, blank=True, null=True, help_text='Domain of the referrer')
    country = models.CharField(max_length=100, blank=True, null=True, help_text='Country of the viewer')
    region = models.CharField(max_length=100, blank=True, null=True, help_text='Region/state of the viewer')
    city = models.CharField(max_length=100, blank=True, null=True, help_text='City of the viewer')

    class Meta:
        db_table = 'CommunityView'
        verbose_name = 'Community View'
        verbose_name_plural = 'Community Views'
        ordering = ['-viewed_at']

    def __str__(self):
        viewer = self.user.email if self.user else 'anonymous'
        return f"{viewer} viewed {self.community.name} at {self.viewed_at}"

class CommunityGroup(models.Model):
    class BillingPeriod(models.TextChoices):
        MONTHLY = 'monthly', 'Monthly'
        YEARLY = 'yearly', 'Yearly'
        LIFETIME = 'lifetime', 'Lifetime'
        CUSTOM = 'custom', 'Custom'

    """
    Access bucket for community content (courses, forums, resources, quizzes, meetings).
    Membership plans sell access; groups no longer act as the priced product.
    Historical billing fields remain for leftover rows and are not required for new groups.
    """
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='community_groups')
    name = models.CharField(max_length=255, help_text='Name of the group tier (e.g., "Standard", "Premium", "Enterprise")')
    description = models.TextField(blank=True, null=True, help_text='Description of what this tier offers')
    avatar_url = models.URLField(blank=True, null=True)
    billing_period = models.CharField(
        max_length=20,
        choices=BillingPeriod.choices,
        default=BillingPeriod.MONTHLY,
        help_text='Billing cadence for paid tiers: monthly, yearly, lifetime, or custom fixed date range.',
    )
    custom_period_start_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Fixed access window start for custom billing period tiers.',
    )
    custom_period_end_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Fixed access window end for custom billing period tiers.',
    )
    offerings = models.JSONField(default=dict, blank=True, help_text='JSON field to store tier offerings/features')
    is_active = models.BooleanField(default=True, help_text='Whether this tier is currently active and available')
    is_closed = models.BooleanField(
        default=False,
        help_text=(
            'If true, self-serve subscribe requires an approved CommunityGroupJoinRequest for this tier; '
            'legacy members with CommunityGroupAccess may auto-approve on subscribe per payment rules.'
        ),
    )
    trial_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Optional free trial length in days for paid tiers. Null or 0 means no trial.',
    )
    referral_bonus_enabled = models.BooleanField(
        default=False,
        help_text='If true, the community referrer may earn on the referred member’s first paid group charge.',
    )
    referral_bonus_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('50.00'))],
        help_text='Percent of community_amount (list price) paid to the referrer. Max 50.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityGroup'
        verbose_name = 'Community Group'
        verbose_name_plural = 'Community Groups'
        unique_together = ['community', 'name']
        ordering = ['created_at']

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.billing_period == self.BillingPeriod.CUSTOM:
            if not self.custom_period_start_at or not self.custom_period_end_at:
                raise ValidationError('Custom billing period requires custom_period_start_at and custom_period_end_at.')
            if self.custom_period_end_at <= self.custom_period_start_at:
                raise ValidationError('custom_period_end_at must be greater than custom_period_start_at.')
        elif self.custom_period_start_at or self.custom_period_end_at:
            raise ValidationError('custom_period_start_at/custom_period_end_at are only allowed when billing_period is custom.')

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} - {self.community.name}"


class CommunityGroupPrice(models.Model):
    """
    List price for a community group (paid tier) in one ISO 4217 currency.
    Used for gateway-aware checkout (e.g. USD/Stripe vs NGN/Paystack), mirroring AppSubscriptionTierPrice.
    """

    community_group = models.ForeignKey(
        CommunityGroup,
        on_delete=models.CASCADE,
        related_name='prices',
        help_text='Community group tier this price applies to',
    )
    currency = models.CharField(
        max_length=3,
        help_text='ISO 4217 code (e.g. USD, NGN, GHS, ZAR)',
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Fee in major units of this currency',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityGroupPrice'
        verbose_name = 'Community group price'
        verbose_name_plural = 'Community group prices'
        constraints = [
            models.UniqueConstraint(
                fields=['community_group', 'currency'],
                name='commgroupprice_unique_group_currency',
            ),
        ]

    def __str__(self):
        return f'{self.community_group_id} {self.currency} {self.amount}'


class CommunityPlan(models.Model):
    class BillingPeriod(models.TextChoices):
        MONTHLY = 'monthly', 'Monthly'
        YEARLY = 'yearly', 'Yearly'
        LIFETIME = 'lifetime', 'Lifetime'
        CUSTOM = 'custom', 'Custom'

    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='community_plans')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    avatar_url = models.URLField(blank=True, null=True)
    benefits = models.JSONField(default=dict, blank=True)
    is_free = models.BooleanField(default=False)
    is_default = models.BooleanField(default=False)
    is_draft = models.BooleanField(default=True)
    is_active = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    is_recommended = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    billing_period = models.CharField(
        max_length=20,
        choices=BillingPeriod.choices,
        default=BillingPeriod.MONTHLY,
    )
    custom_period_start_at = models.DateTimeField(null=True, blank=True)
    custom_period_end_at = models.DateTimeField(null=True, blank=True)
    trial_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Optional free trial length in days for paid plans. Null or 0 means no trial.',
    )
    referral_bonus_enabled = models.BooleanField(default=False)
    referral_bonus_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('50.00'))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityPlan'
        verbose_name = 'Community plan'
        verbose_name_plural = 'Community plans'
        unique_together = ['community', 'name']
        ordering = ['display_order', 'created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['community'],
                condition=models.Q(is_default=True, is_archived=False),
                name='communityplan_one_default_per_community',
            ),
            models.UniqueConstraint(
                fields=['community'],
                condition=models.Q(is_recommended=True, is_archived=False),
                name='communityplan_one_recommended_per_community',
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.is_archived and self.is_active:
            raise ValidationError('Archived plans cannot be active.')
        if self.is_free and self.trial_days:
            raise ValidationError('Free plans cannot offer a trial.')
        if self.billing_period == self.BillingPeriod.CUSTOM:
            if not self.custom_period_start_at or not self.custom_period_end_at:
                raise ValidationError('Custom billing period requires custom_period_start_at and custom_period_end_at.')
            if self.custom_period_end_at <= self.custom_period_start_at:
                raise ValidationError('custom_period_end_at must be greater than custom_period_start_at.')
        elif self.custom_period_start_at or self.custom_period_end_at:
            raise ValidationError('custom_period_start_at/custom_period_end_at are only allowed when billing_period is custom.')

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def has_linked_group(self):
        return self.plan_groups.exists()

    def has_valid_price(self):
        return self.prices.filter(amount__gt=0).exists()

    def has_direct_feature(self):
        return (
            self.courses.exists()
            or self.course_bundles.exists()
            or self.forums.exists()
            or self.simple_quizzes.exists()
            or self.meeting_series.exists()
            or self.meetings.exists()
            or self.resources.exists()
        )

    def is_empty_catalog(self):
        return (not self.has_linked_group()) and (not self.has_direct_feature())

    def can_publish(self):
        if not self.is_free and not self.has_valid_price():
            return False, 'A paid plan needs at least one valid price before it can be published.'
        return True, None

    def is_enrollable(self):
        return (not self.is_draft) and self.is_active and (not self.is_archived)

    def __str__(self):
        return f'{self.name} - {self.community.name}'


class CommunityPlanPrice(models.Model):
    community_plan = models.ForeignKey(
        CommunityPlan,
        on_delete=models.CASCADE,
        related_name='prices',
    )
    currency = models.CharField(max_length=3)
    billing_period = models.CharField(
        max_length=20,
        choices=CommunityPlan.BillingPeriod.choices,
        default=CommunityPlan.BillingPeriod.MONTHLY,
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityPlanPrice'
        verbose_name = 'Community plan price'
        verbose_name_plural = 'Community plan prices'
        constraints = [
            models.UniqueConstraint(
                fields=['community_plan', 'currency', 'billing_period'],
                name='communityplanprice_unique_plan_currency_period',
            ),
        ]

    def __str__(self):
        return f'{self.community_plan_id} {self.currency} {self.billing_period} {self.amount}'


class CommunityPlanGroup(models.Model):
    community_plan = models.ForeignKey(
        CommunityPlan,
        on_delete=models.CASCADE,
        related_name='plan_groups',
    )
    community_group = models.ForeignKey(
        CommunityGroup,
        on_delete=models.CASCADE,
        related_name='plan_links',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'CommunityPlanGroup'
        verbose_name = 'Community plan group'
        verbose_name_plural = 'Community plan groups'
        constraints = [
            models.UniqueConstraint(
                fields=['community_plan', 'community_group'],
                name='communityplangroup_unique_plan_group',
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if (
            self.community_plan_id
            and self.community_group_id
            and self.community_plan.community_id != self.community_group.community_id
        ):
            raise ValidationError('Plan and group must belong to the same community.')

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.community_plan_id} -> {self.community_group_id}'


class CommunityGroupAccess(models.Model):
    """
    Manual or complimentary group access. Plan-derived groups are resolved from the
    member's active CommunityMemberSubscription and CommunityPlanGroup links.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_group_accesses')
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='community_group_access_entries')
    community_group = models.ForeignKey(CommunityGroup, on_delete=models.CASCADE, related_name='access_assignments')
    subscribed_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True, help_text='When access expires (null for lifetime)')
    is_active = models.BooleanField(default=True, help_text='Whether this access is currently active')

    class Meta:
        db_table = 'CommunityGroupAccess'
        verbose_name = 'Community Group Access'
        verbose_name_plural = 'Community Group Access'
        unique_together = ['user', 'community', 'community_group']
        ordering = ['-subscribed_at']

    def __str__(self):
        return f"{self.user.email} - {self.community_group.name} ({self.community.name})"


class CommunityGroupJoinRequest(models.Model):
    """
    Member request to join a closed community tier (CommunityGroup).
    Owner/co-owner approve or reject; Payment subscribe gates on approved rows for is_closed tiers.
    """

    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_group_join_requests')
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='community_group_join_requests')
    community_group = models.ForeignKey(
        CommunityGroup,
        on_delete=models.CASCADE,
        related_name='join_requests',
        help_text='Tier this request applies to; CASCADE removes requests when the tier is hard-deleted.',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    message = models.TextField(blank=True, null=True, help_text='Optional note from the member')
    source = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        help_text='Optional audit tag (e.g. owner_grant, subscribe_auto_legacy)',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_community_group_join_requests',
        help_text='Owner/co-owner who approved or rejected; null for system-created rows',
    )

    class Meta:
        db_table = 'CommunityGroupJoinRequest'
        verbose_name = 'Community group join request'
        verbose_name_plural = 'Community group join requests'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['community_group', 'status']),
            models.Index(fields=['user', 'community_group']),
        ]

    def __str__(self):
        return f'{self.user_id} {self.community_group_id} {self.status}'


class CommunityBadgeDefinition(models.Model):
    """
    Community-level badge definition. e.g. first_post, posts_5, post_likes_100.
    """
    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='badge_definitions',
        help_text='Community this badge belongs to',
    )
    code = models.CharField(
        max_length=64,
        help_text='Unique code within the community (e.g. first_post, posts_5, post_likes_100)',
    )
    name = models.CharField(max_length=255, help_text='Display name of the badge')
    description = models.TextField(blank=True, null=True, help_text='Short description of how to earn this badge')
    icon_url = models.URLField(
        blank=True,
        null=True,
        help_text='URL of the badge icon image (optional)',
    )
    criteria = models.JSONField(
        default=dict,
        blank=True,
        help_text='Optional criteria (e.g. {"min_posts": 5})',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityBadgeDefinition'
        verbose_name = 'Community Badge Definition'
        verbose_name_plural = 'Community Badge Definitions'
        unique_together = ['community', 'code']
        ordering = ['community', 'code']

    def __str__(self):
        return f"{self.name} ({self.code}) - {self.community.name}"


class CommunityMemberBadge(models.Model):
    """
    Links a community member to a community-level badge they have been awarded.
    """
    community_member = models.ForeignKey(
        CommunityMember,
        on_delete=models.CASCADE,
        related_name='badges',
        help_text='Community member who was awarded this badge',
    )
    community_badge = models.ForeignKey(
        CommunityBadgeDefinition,
        on_delete=models.CASCADE,
        related_name='member_badges',
        help_text='The community badge that was awarded',
    )
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'CommunityMemberBadge'
        verbose_name = 'Community Member Badge'
        verbose_name_plural = 'Community Member Badges'
        unique_together = ['community_member', 'community_badge']
        ordering = ['-awarded_at']

    def __str__(self):
        return f"{self.community_member.user.email} - {self.community_badge.code} ({self.community_member.community.name})"


class CommunitySocialLink(models.Model):
    """
    External social or web links for a community (e.g. website, X, Discord).
    `platform` is a short key for UI (icon/label); use values your frontend understands.
    """
    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='social_links',
        help_text='Community this link belongs to',
    )
    platform = models.CharField(
        max_length=64,
        help_text='Platform key for display/icons (e.g. website, twitter, discord, linkedin)',
    )
    url = models.URLField(
        max_length=2048,
        help_text='Full URL for this link',
    )
    sort_order = models.PositiveSmallIntegerField(
        default=0,
        help_text='Lower values appear first when listing links',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunitySocialLink'
        verbose_name = 'Community social link'
        verbose_name_plural = 'Community social links'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.community.name} — {self.platform}'


@receiver(post_delete, sender=CommunityGroupAccess)
def delete_join_requests_when_group_access_deleted(sender, instance, **kwargs):
    """Remove join-request rows for this user+tier when CommunityGroupAccess is deleted (any path)."""
    CommunityGroupJoinRequest.objects.filter(
        user_id=instance.user_id,
        community_group_id=instance.community_group_id,
    ).delete()


class LeaderboardPointAward(models.Model):
    """Idempotent record for one-time leaderboard point events (join, tier subscribe, etc.)."""

    community_member = models.ForeignKey(
        CommunityMember,
        on_delete=models.CASCADE,
        related_name='leaderboard_point_awards',
    )
    action_key = models.CharField(max_length=64, db_index=True)
    source_id = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'LeaderboardPointAward'
        constraints = [
            models.UniqueConstraint(
                fields=['community_member', 'action_key', 'source_id'],
                name='uniq_leaderboard_point_award_member_action_source',
            ),
        ]


class LeaderboardChatDailyCounter(models.Model):
    """Daily cap for chat_message leaderboard awards per member."""

    community_member = models.ForeignKey(
        CommunityMember,
        on_delete=models.CASCADE,
        related_name='leaderboard_chat_daily_counters',
    )
    award_date = models.DateField(db_index=True)
    award_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = 'LeaderboardChatDailyCounter'
        constraints = [
            models.UniqueConstraint(
                fields=['community_member', 'award_date'],
                name='uniq_leaderboard_chat_daily_member_date',
            ),
        ]


class FeaturedCommunity(models.Model):
    """Curated homepage / discovery slot for a community (at most one per community)."""

    community = models.OneToOneField(
        Community,
        on_delete=models.CASCADE,
        related_name='featured_slot',
    )
    featured_image_url = models.URLField(max_length=2048)
    display_order = models.PositiveIntegerField(default=0, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'FeaturedCommunity'
        ordering = ['display_order', 'id']

    def __str__(self):
        return f'FeaturedCommunity({self.community_id}, order={self.display_order})'


class CompanionMemberRequest(models.Model):
    """Member-confirmed Companion referral to current owners. No conversation transcript."""

    LEARNING_CONTENT = 'learning_content'
    INSTRUCTOR_HELP = 'instructor_help'
    COMMUNITY_SUPPORT = 'community_support'
    REQUEST_CHOICES = [
        (LEARNING_CONTENT, 'Learning content'),
        (INSTRUCTOR_HELP, 'Instructor help'),
        (COMMUNITY_SUPPORT, 'Community support'),
    ]

    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='companion_member_requests',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='companion_member_requests',
    )
    request_type = models.CharField(max_length=32, choices=REQUEST_CHOICES)
    topic = models.CharField(max_length=200)
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'CompanionMemberRequest'
        indexes = [
            models.Index(fields=['community', 'user', 'created_at']),
        ]

    def __str__(self):
        return f'{self.request_type} {self.topic} ({self.community_id})'


# Signal to create the default access group and Free membership plan
@receiver(post_save, sender=Community)
def create_default_community_group(sender, instance, created, **kwargs):
    """Create a published Free plan when a community is created. Groups are optional."""
    if created:
        CommunityPlan.objects.create(
            community=instance,
            name='Free',
            description='Default free membership plan',
            is_free=True,
            is_default=True,
            is_draft=False,
            is_active=True,
            is_archived=False,
            billing_period=CommunityPlan.BillingPeriod.LIFETIME,
        )


@receiver(post_save, sender=Community)
def create_default_community_settings(sender, instance, created, **kwargs):
    """Create an empty CommunitySettings row when a community is created."""
    if created:
        CommunitySettings.objects.get_or_create(community=instance)
