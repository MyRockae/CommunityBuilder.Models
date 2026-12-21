from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("community", "0036_community_alias_lower_uniq"),
    ]

    operations = [
        migrations.AddField(
            model_name="communitymember",
            name="left_at",
            field=models.DateTimeField(
                blank=True,
                db_index=True,
                help_text="When the user left or was removed. Null means they are still in the community.",
                null=True,
            ),
        ),
    ]
