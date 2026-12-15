from django.db import models
from django.utils import timezone
from app_models.account.models import User
from app_models.community_forum.models import Post


class Poll(models.Model):
    """Poll attached to a top-level Town Hall or Forum post. Access follows the post."""

    post = models.OneToOneField(
        Post,
        on_delete=models.CASCADE,
        related_name='poll',
        help_text='Top-level post this poll belongs to',
    )
    title = models.CharField(max_length=255, help_text='Question of the poll')
    description = models.TextField(
        blank=True,
        null=True,
        help_text='Optional extra context; the post message is the body',
    )
    allow_multiple_choices = models.BooleanField(
        default=False,
        help_text='When true, voters may select more than one option',
    )
    allow_revote = models.BooleanField(
        default=True,
        help_text='When true, voters may change their previous selection(s)',
    )
    show_results = models.BooleanField(
        default=True,
        help_text='When true, vote tallies are visible to members',
    )
    closed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='When set, the poll no longer accepts votes',
    )
    closes_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Optional scheduled close time',
    )
    close_after_votes = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Optional unique-voter cap; poll closes when this many people have voted',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'Poll'
        verbose_name = 'Poll'
        verbose_name_plural = 'Polls'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def voter_count(self):
        return self.votes.values('user_id').distinct().count()

    def compute_is_closed(self, voter_count=None):
        if self.closed_at:
            return True
        if self.closes_at and self.closes_at <= timezone.now():
            return True
        cap = self.close_after_votes
        if cap:
            n = voter_count if voter_count is not None else self.voter_count()
            if n >= cap:
                return True
        return False

    def ensure_closed_state(self):
        if self.closed_at:
            return True
        if not self.compute_is_closed():
            return False
        self.closed_at = timezone.now()
        self.save(update_fields=['closed_at', 'updated_at'])
        return True


class PollOption(models.Model):
    poll = models.ForeignKey(
        Poll,
        on_delete=models.CASCADE,
        related_name='options',
        help_text='Poll this option belongs to',
    )
    text = models.CharField(max_length=255, help_text='Text of the poll option')
    order = models.IntegerField(default=0, help_text='Order/position of this option in the poll')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'PollOption'
        verbose_name = 'Poll Option'
        verbose_name_plural = 'Poll Options'
        ordering = ['order', 'created_at']

    def __str__(self):
        return f'{self.text} - {self.poll.title}'


class PollVote(models.Model):
    poll = models.ForeignKey(
        Poll,
        on_delete=models.CASCADE,
        related_name='votes',
        help_text='Poll this vote belongs to',
    )
    option = models.ForeignKey(
        PollOption,
        on_delete=models.CASCADE,
        related_name='votes',
        help_text='Poll option that was voted for',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='poll_votes',
        help_text='User who cast the vote',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'PollVote'
        verbose_name = 'Poll Vote'
        verbose_name_plural = 'Poll Votes'
        unique_together = ['poll', 'user', 'option']
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.email} - {self.option.text} - {self.poll.title}'
