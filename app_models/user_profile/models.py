from django.db import models
from app_models.account.models import User
from app_models.shared.models import Tag

def user_directory_path(instance, filename):
    # Extract the file extension (if any)
    ext = filename.split('.')[-1] if '.' in filename else ''
    # Create the new filename using the user's id
    new_filename = f"{instance.user.id}.{ext}" if ext else f"{instance.user.id}"
    # Save the file inside the public_html folder
    return f'rockae_user_profile/{new_filename}'

class UserProfile(models.Model):
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
        ('prefer_not_to_say', 'Prefer not to say'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, null=True, blank=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, null=True, blank=True)
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True, help_text='User date of birth')
    country = models.CharField(max_length=100, null=True, blank=True, help_text='User country name')
    country_flag_url = models.URLField(blank=True, null=True, help_text='URL of the country flag')
    buyer_country = models.CharField(
        max_length=2,
        blank=True,
        null=True,
        help_text='ISO 3166-1 alpha-2 country for catalog prices, currency, and buyer checkout routing (null until set)',
    )
    thumbnail_url = models.URLField(blank=True, null=True)
    last_seen_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the user was last connected to community chat',
    )
    bio = models.TextField(null=True, blank=True)
    about = models.TextField(null=True, blank=True, help_text='Detailed information about the user')
    interest = models.ManyToManyField(Tag, related_name='user_profiles', blank=True)

    def __str__(self):
        return self.last_name

    class Meta:
        db_table = 'UserProfile'
        verbose_name = 'UserProfile'
        verbose_name_plural = 'UserProfile'


class UserProfileSocialLink(models.Model):
    """
    External social or web links for a user profile.
    `platform` is a short key for UI (icon/label); use values your frontend understands.
    """
    user_profile = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name='social_links',
        help_text='User profile this link belongs to',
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
        db_table = 'UserProfileSocialLink'
        verbose_name = 'User profile social link'
        verbose_name_plural = 'User profile social links'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.user_profile_id} — {self.platform}'


class UserAddress(models.Model):
    """
    Postal-style address lines for display (billing / residence).
    Checkout country and payment-provider routing use UserProfile.buyer_country.
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='addresses',
        help_text='Owner of this address',
    )
    street_line1 = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Street address, line 1',
    )
    street_line2 = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text='Street address, line 2 (optional)',
    )
    city = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    country = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text='Country name for display (e.g. on invoices)',
    )
    country_code = models.CharField(
        max_length=2,
        blank=True,
        null=True,
        help_text='ISO 3166-1 alpha-2 for this address (billing / residence)',
    )
    billing_region = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text='State/province or subdivision for billing (e.g. code or name as required by the gateway)',
    )
    state = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text='Optional app-specific use (not the same as billing_region unless you choose to mirror it)',
    )
    address_type = models.CharField(
        max_length=64,
        default='residence',
        help_text='Purpose of this address (billing or residence); values are defined by your API/product',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'UserAddress'
        verbose_name = 'User address'
        verbose_name_plural = 'User addresses'
        ordering = ['address_type', '-updated_at']
        indexes = [
            models.Index(fields=['user', 'address_type'], name='UserAddress_user_id_type_idx'),
        ]

    def __str__(self):
        parts = [
            self.street_line1,
            self.city,
            self.billing_region,
            self.country or self.country_code,
        ]
        return ', '.join(p for p in parts if p) or f'Address #{self.pk}'
