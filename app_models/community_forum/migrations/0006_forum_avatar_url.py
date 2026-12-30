from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("community_forum", "0005_forum_community_plans"),
    ]

    operations = [
        migrations.AddField(
            model_name="forum",
            name="avatar_url",
            field=models.URLField(
                blank=True,
                help_text="Optional forum profile image",
                null=True,
            ),
        ),
    ]
