from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from app_models.account.models import User
from app_models.app_payments.models import PaymentGateway
from app_models.community.models import Community, CommunityGroup, CommunityPlan

from app_models.app_subscription.entitlements import validate_tier_entitlements


class AppSubscriptionTier(models.Model):
    """App subscription tier definitions (Free/Hobby, Hobby, Professional, Enterprise)"""
    TIER_CHOICES = [
        ('free_hobby', 'Free/Hobby (Starter)'),
        ('hobby', 'Hobby (Growing)'),
        ('professional', 'Professional (Established)'),
        ('enterprise', 'Enterprise (Scale)'),
    ]

    tier_name = models.CharField(max_length=50, choices=TIER_CHOICES, unique=True, help_text='Tier identifier')
    display_name = models.CharField(max_length=255, help_text='Display name for the tier')

    entitlements = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Caps and feature flags: {"limits": {...}, "features": {...}}. '
            'Integer limits use null for unlimited. '
            'max_admins counts co-owners and moderators only (owner excluded). '
            'See app_models.app_subscription.entitlements.'
        ),
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AppSubscriptionTier'
        verbose_name = 'App Subscription Tier'
        verbose_name_plural = 'App Subscription Tiers'
        ordering = ['tier_name']

    def __str__(self):
        return f'{self.display_name} ({self.tier_name})'

    def clean(self):
        super().clean()
        validate_tier_entitlements(self.entitlements)

    def save(self, *args, **kwargs):
        validate_tier_entitlements(self.entitlements or {})
        super().save(*args, **kwargs)


class AppSubscriptionTierPrice(models.Model):
    """List price for an app tier in one ISO 4217 currency (USD for Stripe, NGN/GHS/ZAR etc. for Paystack)."""

    tier = models.ForeignKey(
        AppSubscriptionTier,
        on_delete=models.CASCADE,
        related_name='prices',
        help_text='Subscription tier this price applies to',
    )
    currency = models.CharField(
        max_length=3,
        help_text='ISO 4217 code (e.g. USD, NGN, GHS, ZAR)',
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Price in major units of this currency',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AppSubscriptionTierPrice'
        verbose_name = 'App subscription tier price'
        verbose_name_plural = 'App subscription tier prices'
        constraints = [
            models.UniqueConstraint(
                fields=['tier', 'currency'],
                name='appsubtierprice_unique_tier_currency',
            ),
        ]

    def __str__(self):
        return f'{self.tier.tier_name} {self.currency} {self.amount}'


class AppTierDiscountCode(models.Model):
    """Percentage discount for app subscription tier checkout (Payment service validates and charges)."""

    code = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        help_text='Public code (match case-insensitively in application code)',
    )
    discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('100'))],
        help_text='0–100: percent off list tier price (100 = free checkout)',
    )
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When set, code is invalid at or after this instant (timezone-aware)',
    )
    max_redemptions = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='When set, code cannot be redeemed more than this many times (successful payments only)',
    )
    redeemed_count = models.PositiveIntegerField(
        default=0,
        help_text='Number of successful redemptions (incremented by payment service)',
    )
    tier = models.ForeignKey(
        AppSubscriptionTier,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='discount_codes',
        help_text='When set, code only applies to this tier',
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AppTierDiscountCode'
        verbose_name = 'App tier discount code'
        verbose_name_plural = 'App tier discount codes'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code} ({self.discount_percent}%)'


class AppTierDiscountCodeAllowedEmail(models.Model):
    """Optional allowlist: when a code has any rows, only these emails may redeem it."""

    discount_code = models.ForeignKey(
        AppTierDiscountCode,
        on_delete=models.CASCADE,
        related_name='allowed_emails',
    )
    email_normalized = models.CharField(
        max_length=254,
        db_index=True,
        help_text='Lowercased, trimmed email',
    )

    class Meta:
        db_table = 'AppTierDiscountCodeAllowedEmail'
        verbose_name = 'App tier discount code allowed email'
        verbose_name_plural = 'App tier discount code allowed emails'
        constraints = [
            models.UniqueConstraint(
                fields=['discount_code', 'email_normalized'],
                name='apptierdiscountallowed_unique_code_email',
            ),
        ]

    def __str__(self):
        return f'{self.discount_code.code} → {self.email_normalized}'


class AppSubscription(models.Model):
    """Owner's subscription to the app platform"""
    STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='app_subscriptions', help_text='Community owner')
    tier = models.ForeignKey(AppSubscriptionTier, on_delete=models.PROTECT, related_name='subscriptions', help_text='Subscription tier')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    subscribed_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    stripe_subscription_id = models.CharField(max_length=255, blank=True, null=True)
    stripe_customer_id = models.CharField(max_length=255, blank=True, null=True)
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True, null=True)

    billing_country = models.CharField(
        max_length=2,
        blank=True,
        null=True,
        help_text='ISO 3166-1 alpha-2 country used for this subscription checkout',
    )
    payment_gateway = models.CharField(
        max_length=20,
        choices=PaymentGateway.choices,
        blank=True,
        null=True,
        help_text='Payment processor handling this subscription',
    )
    paystack_customer_code = models.CharField(max_length=255, blank=True, null=True)
    paystack_subscription_code = models.CharField(max_length=255, blank=True, null=True)
    paystack_transaction_reference = models.CharField(max_length=255, blank=True, null=True)

    applied_discount_code = models.ForeignKey(
        AppTierDiscountCode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='app_subscriptions',
        help_text='Discount code applied at subscribe (snapshot percent stored separately)',
    )
    discount_percent_applied = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Snapshot of discount_percent at checkout so code edits do not change in-flight amounts',
    )
    discount_redeemed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When redemption was counted against the code (idempotency for confirm vs webhook)',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'AppSubscription'
        verbose_name = 'App Subscription'
        verbose_name_plural = 'App Subscriptions'
        ordering = ['-subscribed_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['status', 'expires_at']),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.tier.display_name} - {self.status}"

    def is_active(self):
        if self.status != 'active':
            return False
        if self.expires_at and self.expires_at < timezone.now():
            return False
        return True


class CommunityMemberSubscription(models.Model):
    """Billing record for a member's community membership plan."""
    STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
        ('superseded', 'Superseded'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_member_subscriptions', help_text='Member who has the subscription')
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='member_subscriptions', help_text='Community this subscription is for')
    community_plan = models.ForeignKey(
        CommunityPlan,
        on_delete=models.PROTECT,
        related_name='member_subscriptions',
        null=True,
        blank=True,
        help_text='Membership plan this subscription is for. Required for new rows.',
    )
    community_group = models.ForeignKey(
        CommunityGroup,
        on_delete=models.CASCADE,
        related_name='member_subscriptions',
        null=True,
        blank=True,
        help_text='Historical group tier for leftover rows.',
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', help_text='Current status of the subscription')
    is_trial = models.BooleanField(
        default=False,
        help_text='True when access was granted via a free trial (no payment yet).',
    )
    subscribed_at = models.DateTimeField(auto_now_add=True, help_text='When the subscription was created')
    activated_at = models.DateTimeField(null=True, blank=True, help_text='When the subscription was activated (payment confirmed)')
    expires_at = models.DateTimeField(null=True, blank=True, help_text='When the subscription expires (for recurring plans)')
    cancelled_at = models.DateTimeField(null=True, blank=True, help_text='When the subscription was cancelled')

    stripe_subscription_id = models.CharField(max_length=255, null=True, blank=True, help_text='Stripe subscription ID (for recurring subscriptions)')
    stripe_customer_id = models.CharField(max_length=255, null=True, blank=True, help_text='Stripe customer ID')
    stripe_payment_intent_id = models.CharField(max_length=255, null=True, blank=True, help_text='Stripe payment intent ID (for one-time payments)')

    billing_country = models.CharField(
        max_length=2,
        blank=True,
        null=True,
        help_text='ISO 3166-1 alpha-2 country for this member subscription checkout',
    )
    payment_gateway = models.CharField(
        max_length=20,
        choices=PaymentGateway.choices,
        blank=True,
        null=True,
        help_text='Payment processor handling this subscription',
    )
    paystack_customer_code = models.CharField(max_length=255, blank=True, null=True)
    paystack_subscription_code = models.CharField(max_length=255, blank=True, null=True)
    paystack_transaction_reference = models.CharField(max_length=255, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityMemberSubscription'
        verbose_name = 'Community Member Subscription'
        verbose_name_plural = 'Community Member Subscriptions'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'community', 'status']),
            models.Index(fields=['status', 'expires_at']),
        ]
        # One entitled plan per member/community is enforced in application
        # transactions. A DB unique constraint is deferred until leftover
        # multi-group subscriptions have been reviewed.

    def __str__(self):
        plan_name = self.community_plan.name if self.community_plan_id else (
            self.community_group.name if self.community_group_id else 'plan'
        )
        return f"{self.user.email} - {self.community.name} - {plan_name}"

    def is_active(self):
        if self.status != 'active':
            return False
        if self.expires_at and self.expires_at < timezone.now():
            return False
        return True

    def days_until_expiry(self):
        if not self.expires_at:
            return None
        delta = self.expires_at - timezone.now()
        return max(0, delta.days)

