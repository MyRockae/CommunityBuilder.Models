from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community_polls', '0006_poll_on_post'),
    ]

    operations = [
        migrations.AddField(
            model_name='poll',
            name='closed_at',
            field=models.DateTimeField(
                blank=True,
                help_text='When set, the poll no longer accepts votes',
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='poll',
            name='closes_at',
            field=models.DateTimeField(
                blank=True,
                help_text='Optional scheduled close time',
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='poll',
            name='close_after_votes',
            field=models.PositiveIntegerField(
                blank=True,
                help_text='Optional unique-voter cap; poll closes when this many people have voted',
                null=True,
            ),
        ),
    ]
