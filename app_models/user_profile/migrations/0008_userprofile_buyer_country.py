from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('user_profile', '0007_userprofile_last_seen_at'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='buyer_country',
            field=models.CharField(
                blank=True,
                help_text='ISO 3166-1 alpha-2 country for catalog prices, currency, and buyer checkout routing (null until set)',
                max_length=2,
                null=True,
            ),
        ),
    ]
