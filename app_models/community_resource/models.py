from django.db import models
from django.utils import timezone
from app_models.account.models import User
from app_models.community.models import Community, CommunityGroup, CommunityPlan
from app_models.shared.validators import slug_username_validator


class DriveConnectionStatus(models.TextChoices):
    ACTIVE = 'active', 'Active'
    EXPIRED = 'expired', 'Expired'
    REVOKED = 'revoked', 'Revoked'


class CommunityDriveConnection(models.Model):
    """Owner-connected Google Drive account for one community."""

    community = models.OneToOneField(
        Community,
        on_delete=models.CASCADE,
        related_name='drive_connection',
    )
    connected_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='community_drive_connections',
    )
    account_email = models.EmailField(blank=True, default='')
    provider_user_id = models.CharField(max_length=255, blank=True, default='')
    refresh_token_encrypted = models.TextField(blank=True, default='')
    access_token_encrypted = models.TextField(blank=True, default='')
    access_token_expires_at = models.DateTimeField(null=True, blank=True)
    scopes = models.TextField(blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=DriveConnectionStatus.choices,
        default=DriveConnectionStatus.ACTIVE,
        db_index=True,
    )
    resource_folder_id = models.CharField(
        max_length=128,
        blank=True,
        default='',
        help_text='Google Drive folder id for new resource uploads',
    )
    resource_folder_name = models.CharField(max_length=512, blank=True, default='')
    store_folder_id = models.CharField(
        max_length=128,
        blank=True,
        default='',
        help_text='Google Drive folder id for new store digital downloads',
    )
    store_folder_name = models.CharField(max_length=512, blank=True, default='')
    resource_folder_confirmed = models.BooleanField(
        default=False,
        help_text='True after the owner confirms the Resources folder or My Drive',
    )
    store_folder_confirmed = models.BooleanField(
        default=False,
        help_text='True after the owner confirms the Store folder or My Drive',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CommunityDriveConnection'
        verbose_name = 'Community Drive connection'
        verbose_name_plural = 'Community Drive connections'

    def __str__(self):
        return f'{self.community_id} drive ({self.status})'


class Resource(models.Model):
    """
    Resource is a folder for a community: name, friendly name, description.
    Can be associated with zero or many community groups (tiers) for access control.
    """
    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='resources',
        help_text='Community this resource belongs to',
    )
    name = models.CharField(
        max_length=255,
        validators=[slug_username_validator],
        help_text='Slug-like name (letters, numbers, hyphens, underscores). Used for URL/folder identifier.',
    )
    friendly_name = models.CharField(
        max_length=255,
        help_text='Display name for the resource (folder name shown on frontend)',
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text='Description of the resource',
    )
    community_groups = models.ManyToManyField(
        CommunityGroup,
        related_name='resources',
        blank=True,
        help_text='Community groups (tiers) that have access to this resource. Zero or many.',
    )
    community_plans = models.ManyToManyField(
        CommunityPlan,
        related_name='resources',
        blank=True,
        help_text='Membership plans that have direct access to this resource.',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Whether this resource is active and visible. Inactive resources can be hidden from members.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Resource'
        verbose_name = 'Resource'
        verbose_name_plural = 'Resources'
        unique_together = ['community', 'name']
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.friendly_name} - {self.community.name}"


class ResourceContent(models.Model):
    """
    A file within a resource. Files are stored in storage buckets; file_url points to the object.
    """
    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name='contents',
        help_text='Resource (folder) this file belongs to',
    )
    title = models.CharField(max_length=255, help_text='Title of this content (file)')
    description = models.TextField(
        blank=True,
        null=True,
        help_text='Description of this content',
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text='Display order (lower numbers appear first)',
    )
    resource_type = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text='Type/category of resource content (API-defined string)',
    )
    content_type = models.CharField(
        max_length=50,
        help_text='Type of file (e.g. video, document, pdf, image). API-defined.',
    )
    content_source = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text='Source of the content, e.g. upload, youtube, vimeo (API-defined string)',
    )
    file_url = models.URLField(
        help_text='Storage ref or external URL for the file',
    )
    thumbnail_url = models.URLField(
        blank=True,
        null=True,
        help_text='URL of the thumbnail image for this content',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Whether this content is active and visible. Inactive content can be hidden from members.',
    )
    activated_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text='Set once when the content is first activated; remains set if is_active is toggled off so downstream notifications fire only once.',
    )
    VIDEO_STATUS_NONE = 'none'
    VIDEO_STATUS_PROCESSING = 'processing'
    VIDEO_STATUS_READY = 'ready'
    VIDEO_STATUS_FAILED = 'failed'
    VIDEO_STATUS_CHOICES = [
        (VIDEO_STATUS_NONE, 'None'),
        (VIDEO_STATUS_PROCESSING, 'Processing'),
        (VIDEO_STATUS_READY, 'Ready'),
        (VIDEO_STATUS_FAILED, 'Failed'),
    ]
    video_status = models.CharField(
        max_length=20,
        choices=VIDEO_STATUS_CHOICES,
        default=VIDEO_STATUS_NONE,
        help_text='Bunny Stream encode state',
    )
    bunny_video_id = models.CharField(
        max_length=36,
        blank=True,
        null=True,
        help_text='Bunny Stream video GUID',
    )
    bunny_thumbnail_file_name = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text='Bunny CDN thumbnail filename (e.g. thumbnail.jpg)',
    )
    video_error = models.TextField(
        blank=True,
        null=True,
        help_text='Last Bunny encode error when video_status is failed',
    )
    drive_file_id = models.CharField(
        max_length=128,
        blank=True,
        default='',
        help_text='Google Drive file id when content_source is google_drive',
    )
    drive_file_name = models.CharField(max_length=512, blank=True, default='')
    drive_mime_type = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_google_drive(self) -> bool:
        return bool((self.drive_file_id or '').strip()) or (
            (self.content_source or '').strip() == 'google_drive'
        )

    class Meta:
        db_table = 'ResourceContent'
        verbose_name = 'Resource Content'
        verbose_name_plural = 'Resource Contents'
        ordering = ['order', '-created_at']

    def save(self, *args, **kwargs):
        update_fields = kwargs.get('update_fields')
        if self.is_active and self.activated_at is None:
            self.activated_at = timezone.now()
            if update_fields is not None:
                kwargs['update_fields'] = list({*update_fields, 'activated_at'})
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} - {self.resource.friendly_name}"


from app_models.community.assignment_validation import connect_feature_assignment_signals

connect_feature_assignment_signals(Resource)
