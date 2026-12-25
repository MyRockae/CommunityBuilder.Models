from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from app_models.community.models import Community
from app_models.community_course.models import Course
from app_models.account.models import User
from app_models.community_quiz.models import SimpleQuiz


class LessonDefinition(models.Model):
    """Community-scoped canonical lesson (video, notes, materials). Not tied to a single course."""

    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='lesson_definitions',
        help_text='Community this lesson definition belongs to',
    )
    quiz = models.ForeignKey(
        SimpleQuiz,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='attached_lessons',
        help_text='Optional quiz attached to this lesson definition. One per definition; reuse allowed.',
    )
    title = models.CharField(max_length=255, help_text='Title of the lesson')
    description = models.TextField(blank=True, null=True, help_text='Description')
    notes = models.TextField(blank=True, null=True, help_text='Lesson notes/details')
    content_url = models.URLField(
        blank=True,
        null=True,
        help_text='Storage ref or external URL for non-video files; embeds use a full https URL',
    )
    thumbnail_url = models.URLField(blank=True, null=True, help_text='Thumbnail image URL (public)')
    content_source = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text='Source: application, youtube, vimeo, etc.',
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
    TRANSCRIPT_STATUS_NONE = 'none'
    TRANSCRIPT_STATUS_QUEUED = 'queued'
    TRANSCRIPT_STATUS_READY = 'ready'
    TRANSCRIPT_STATUS_FAILED = 'failed'
    TRANSCRIPT_STATUS_SKIPPED = 'skipped'
    TRANSCRIPT_STATUS_CHOICES = [
        (TRANSCRIPT_STATUS_NONE, 'None'),
        (TRANSCRIPT_STATUS_QUEUED, 'Queued'),
        (TRANSCRIPT_STATUS_READY, 'Ready'),
        (TRANSCRIPT_STATUS_FAILED, 'Failed'),
        (TRANSCRIPT_STATUS_SKIPPED, 'Skipped'),
    ]
    transcript_status = models.CharField(
        max_length=20,
        choices=TRANSCRIPT_STATUS_CHOICES,
        default=TRANSCRIPT_STATUS_NONE,
        help_text='Bunny caption / Companion transcript readiness for this lesson',
    )
    transcript_language = models.CharField(max_length=8, blank=True, default='en')
    transcript_error = models.TextField(blank=True, null=True)
    companion_index_revision = models.PositiveIntegerField(
        default=0,
        help_text='Monotonic Companion index order for this lesson. Not a content hash.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'LessonDefinition'
        verbose_name = 'Lesson Definition'
        verbose_name_plural = 'Lesson Definitions'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        prev_guid = None
        if self.pk:
            prev_guid = (
                type(self)
                .objects.filter(pk=self.pk)
                .values_list('bunny_video_id', flat=True)
                .first()
            )
        old_guid = (prev_guid or '').strip()
        new_guid = (self.bunny_video_id or '').strip()
        if self.pk and old_guid != new_guid:
            self.transcript_status = self.TRANSCRIPT_STATUS_NONE
            self.transcript_error = None
            if old_guid:
                self._companion_invalidate_transcript = True
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                extra = {'transcript_status', 'transcript_error', 'updated_at'}
                kwargs['update_fields'] = list(set(list(update_fields)) | extra)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.community_id})"


class CourseLessonPlacement(models.Model):
    """Links a lesson definition into a course syllabus with ordering."""

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='lesson_placements',
        help_text='Course syllabus',
    )
    lesson_definition = models.ForeignKey(
        LessonDefinition,
        on_delete=models.CASCADE,
        related_name='placements',
        help_text='Canonical lesson row',
    )
    order = models.IntegerField(default=0, help_text='Order within this course (lower first)')
    is_preview = models.BooleanField(
        default=False,
        help_text='When true, unauthenticated visitors can view this syllabus row (notes and playback) on the public course page.',
    )

    class Meta:
        db_table = 'CourseLessonPlacement'
        verbose_name = 'Course Lesson Placement'
        verbose_name_plural = 'Course Lesson Placements'
        ordering = ['order', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['course', 'lesson_definition'],
                name='uniq_course_lessondefinition_placement',
            ),
        ]
        indexes = [
            models.Index(fields=['course'], name='clp_course_idx'),
            models.Index(fields=['lesson_definition'], name='clp_lesson_definition_idx'),
            models.Index(fields=['course', 'is_preview'], name='clp_course_preview_idx'),
        ]

    def __str__(self):
        return f"placement {self.pk} — {self.lesson_definition_id} in course {self.course_id}"


class LessonDefinitionAttachment(models.Model):
    """Supplementary files and lesson materials for a lesson definition."""

    MATERIAL_KIND_FILE = 'file'
    MATERIAL_KIND_SUPPLEMENT = 'supplement'

    KIND_CHOICES = [
        (MATERIAL_KIND_FILE, 'File'),
        (MATERIAL_KIND_SUPPLEMENT, 'Supplement'),
    ]

    lesson_definition = models.ForeignKey(
        LessonDefinition,
        on_delete=models.CASCADE,
        related_name='attachments',
        help_text='Lesson this row belongs to',
    )
    resource_content = models.ForeignKey(
        'community_resource.ResourceContent',
        on_delete=models.CASCADE,
        related_name='lesson_attachments',
        null=True,
        blank=True,
        help_text='Drive-backed library file when kind=file. Null for supplements.',
    )
    title = models.CharField(max_length=255, help_text='Display title or label')
    kind = models.CharField(
        max_length=20,
        choices=KIND_CHOICES,
        help_text='file (Drive resource pointer) or supplement (notes overlay)',
    )
    url = models.TextField(blank=True, null=True, help_text='Storage ref for supplements')
    content_source = models.CharField(max_length=50, blank=True, null=True, help_text='Unused for Drive pointers')
    supplement_file_type = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        help_text='When kind=supplement: image, video, pdf, file',
    )
    description = models.TextField(blank=True, null=True, help_text='Optional description (legacy attachments)')
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'LessonDefinitionAttachment'
        verbose_name = 'Lesson Definition Attachment'
        verbose_name_plural = 'Lesson Definition Attachments'
        ordering = ['order', 'id']
        indexes = [
            models.Index(fields=['lesson_definition']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['lesson_definition', 'resource_content'],
                condition=models.Q(resource_content__isnull=False),
                name='uniq_ld_att_resource_content',
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.kind})"


class LessonPlacementCompletion(models.Model):
    """Completion is per placement (per course syllabus), not per definition alone."""

    placement = models.ForeignKey(
        CourseLessonPlacement,
        on_delete=models.CASCADE,
        related_name='completions',
        help_text='Syllabus row completed',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='lesson_placement_completions',
        help_text='User who completed',
    )
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'LessonPlacementCompletion'
        verbose_name = 'Lesson Placement Completion'
        verbose_name_plural = 'Lesson Placement Completions'
        unique_together = [['placement', 'user']]
        ordering = ['-completed_at']

    def __str__(self):
        return f"{self.user_id} completed placement {self.placement_id}"


class UserCourseWatch(models.Model):
    """Last time this member opened a lesson in a course (continue-watching)."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='course_watches',
        help_text='Member who opened a lesson',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='user_watches',
        help_text='Course that was opened',
    )
    last_placement = models.ForeignKey(
        CourseLessonPlacement,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='user_watches',
        help_text='Syllabus row last opened; null if that placement was deleted',
    )
    last_watched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'UserCourseWatch'
        verbose_name = 'User Course Watch'
        verbose_name_plural = 'User Course Watches'
        unique_together = [['user', 'course']]
        ordering = ['-last_watched_at']
        indexes = [
            models.Index(fields=['user', '-last_watched_at'], name='ucw_user_watched_idx'),
        ]

    def __str__(self):
        return f"{self.user_id} watched course {self.course_id}"


class CourseCertificate(models.Model):
    """Stores certificates issued to users for completing all content in a course"""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='certificates', help_text='Course this certificate is for')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='course_certificates', help_text='User who received the certificate')
    certificate_url = models.URLField(blank=True, null=True, help_text='URL of the certificate file (if stored)')
    issued_at = models.DateTimeField(auto_now_add=True, help_text='When the certificate was issued')

    class Meta:
        db_table = 'CourseCertificate'
        verbose_name = 'Course Certificate'
        verbose_name_plural = 'Course Certificates'
        unique_together = ['course', 'user']
        ordering = ['-issued_at']

    def __str__(self):
        return f"Certificate for {self.user.email} - {self.course.name}"


class CompanionIndexOutbox(models.Model):
    """Durable Companion index job. Written in the same transaction as the lesson change."""

    EVENT_UPSERT = 'upsert'
    EVENT_DELETE = 'delete'
    EVENT_INVALIDATE_TRANSCRIPT = 'invalidate_transcript'
    EVENT_CHOICES = [
        (EVENT_UPSERT, 'upsert'),
        (EVENT_DELETE, 'delete'),
        (EVENT_INVALIDATE_TRANSCRIPT, 'invalidate_transcript'),
    ]

    STATUS_PENDING = 'pending'
    STATUS_COMPLETE = 'complete'
    STATUS_FAILED = 'failed'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'pending'),
        (STATUS_COMPLETE, 'complete'),
        (STATUS_FAILED, 'failed'),
    ]

    event = models.CharField(max_length=24, choices=EVENT_CHOICES)
    community_id = models.BigIntegerField()
    lesson_definition_id = models.BigIntegerField()
    content_version = models.CharField(max_length=64, blank=True, default='')
    index_revision = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=16,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    last_error = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'CompanionIndexOutbox'
        ordering = ['id']
        indexes = [
            models.Index(fields=['status', 'created_at'], name='companion_outbox_status_idx'),
            models.Index(fields=['lesson_definition_id', 'status'], name='companion_outbox_lesson_idx'),
        ]

    def __str__(self):
        return f'{self.event} lesson={self.lesson_definition_id} ({self.status})'


class CompanionTranscriptJob(models.Model):
    """One billable Bunny transcribe attempt per Stream GUID + language."""

    STATUS_CLAIMED = 'claimed'
    STATUS_QUEUED = 'queued'
    STATUS_UNCERTAIN = 'uncertain'
    STATUS_READY = 'ready'
    STATUS_FAILED = 'failed'
    STATUS_CHOICES = [
        (STATUS_CLAIMED, 'claimed'),
        (STATUS_QUEUED, 'queued'),
        (STATUS_UNCERTAIN, 'uncertain'),
        (STATUS_READY, 'ready'),
        (STATUS_FAILED, 'failed'),
    ]

    bunny_video_id = models.CharField(max_length=36)
    language = models.CharField(max_length=8, default='en')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_CLAIMED, db_index=True)
    attempt_count = models.PositiveIntegerField(default=0)
    claimed_at = models.DateTimeField(null=True, blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default='')
    source_lesson_definition_id = models.BigIntegerField()
    cues_json = models.JSONField(default=list, blank=True)
    caption_version = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CompanionTranscriptJob'
        constraints = [
            models.UniqueConstraint(
                fields=['bunny_video_id', 'language'],
                name='companion_transcript_job_video_lang',
            ),
        ]
        indexes = [
            models.Index(fields=['status', 'updated_at'], name='companion_txjob_status_idx'),
        ]

    def __str__(self):
        return f'{self.bunny_video_id} {self.language} ({self.status})'


class CompanionAttachmentExtractJob(models.Model):
    """Background text extract for one lesson attachment file version."""

    STATUS_PENDING = 'pending'
    STATUS_READY = 'ready'
    STATUS_SKIPPED = 'skipped'
    STATUS_FAILED = 'failed'
    STATUS_STALE = 'stale'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'pending'),
        (STATUS_READY, 'ready'),
        (STATUS_SKIPPED, 'skipped'),
        (STATUS_FAILED, 'failed'),
        (STATUS_STALE, 'stale'),
    ]

    KIND_PDF = 'pdf'
    KIND_DOCX = 'docx'
    KIND_PPTX = 'pptx'
    KIND_CHOICES = [
        (KIND_PDF, 'pdf'),
        (KIND_DOCX, 'docx'),
        (KIND_PPTX, 'pptx'),
    ]

    attachment_id = models.BigIntegerField()
    lesson_definition_id = models.BigIntegerField()
    community_id = models.BigIntegerField()
    file_version = models.CharField(max_length=1024, help_text='Storage ref captured at enqueue')
    filename = models.CharField(max_length=255, blank=True, default='')
    kind = models.CharField(max_length=8, choices=KIND_CHOICES)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    enqueue_index_revision = models.PositiveIntegerField(default=0)
    pages_json = models.JSONField(default=list, blank=True)
    last_error = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CompanionAttachmentExtractJob'
        ordering = ['id']
        indexes = [
            models.Index(fields=['status', 'id'], name='companion_attjob_status_idx'),
            models.Index(fields=['attachment_id', 'status'], name='companion_attjob_att_idx'),
            models.Index(fields=['lesson_definition_id', 'status'], name='companion_attjob_lesson_idx'),
        ]

    def __str__(self):
        return f'extract att={self.attachment_id} ({self.status})'
