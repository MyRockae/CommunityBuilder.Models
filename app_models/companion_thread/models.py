from django.db import models
from app_models.account.models import User
from app_models.community.models import Community


class CompanionThread(models.Model):
    """One Lexie thread per member in a community. Not a human Conversation."""

    community = models.ForeignKey(
        Community,
        on_delete=models.CASCADE,
        related_name='companion_threads',
        help_text='Community this Lexie thread belongs to',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='companion_threads',
        help_text='Member this Lexie thread belongs to',
    )
    last_message_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Timestamp of the last companion message',
    )
    last_read_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the member last opened this Lexie thread',
    )
    last_briefing_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When the last canned briefing was written',
    )
    last_briefing_fingerprint = models.CharField(
        max_length=64,
        blank=True,
        default='',
        help_text='Hash of the facts last included in a briefing',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'CompanionThread'
        verbose_name = 'Companion Thread'
        verbose_name_plural = 'Companion Threads'
        unique_together = ['community', 'user']
        indexes = [
            models.Index(fields=['community', 'user']),
        ]

    def __str__(self):
        return f"Lexie thread {self.community_id}:{self.user_id}"


class CompanionMessage(models.Model):
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
        ('system', 'System'),
    ]
    KIND_CHOICES = [
        ('ask', 'Ask'),
        ('briefing', 'Briefing'),
    ]

    thread = models.ForeignKey(
        CompanionThread,
        on_delete=models.CASCADE,
        related_name='messages',
        help_text='Lexie thread this message belongs to',
    )
    role = models.CharField(max_length=16, choices=ROLE_CHOICES)
    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default='ask')
    content = models.TextField(help_text='Message text')
    payload = models.JSONField(
        null=True,
        blank=True,
        help_text='Optional catalog, sources, and other rail extras',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'CompanionMessage'
        verbose_name = 'Companion Message'
        verbose_name_plural = 'Companion Messages'
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['thread', 'created_at']),
        ]

    def __str__(self):
        return f"{self.role} {self.kind} in thread {self.thread_id}"
