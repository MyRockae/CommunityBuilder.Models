# Attach polls to posts and drop unused group gating.

import django.db.models.deletion
from django.db import migrations, models


def wipe_standalone_polls(apps, schema_editor):
    Poll = apps.get_model('community_polls', 'Poll')
    Poll.objects.all().delete()


class Migration(migrations.Migration):

    # DELETE on Poll fires FK cascade triggers; Postgres cannot ALTER in the same transaction.
    atomic = False

    dependencies = [
        ('community_forum', '0004_rename_payment_plans_m2m_to_community_groups'),
        ('community_polls', '0005_poll_voting_settings'),
    ]

    operations = [
        migrations.RunPython(wipe_standalone_polls, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='poll',
            name='community_groups',
        ),
        migrations.RemoveField(
            model_name='poll',
            name='community',
        ),
        migrations.RemoveField(
            model_name='poll',
            name='is_active',
        ),
        migrations.AddField(
            model_name='poll',
            name='post',
            field=models.OneToOneField(
                help_text='Top-level post this poll belongs to',
                on_delete=django.db.models.deletion.CASCADE,
                related_name='poll',
                to='community_forum.post',
            ),
        ),
        migrations.AlterField(
            model_name='poll',
            name='title',
            field=models.CharField(help_text='Question of the poll', max_length=255),
        ),
        migrations.AlterField(
            model_name='poll',
            name='description',
            field=models.TextField(
                blank=True,
                help_text='Optional extra context; the post message is the body',
                null=True,
            ),
        ),
    ]
