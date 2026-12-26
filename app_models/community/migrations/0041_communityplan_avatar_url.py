from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0040_convert_groups_to_plan_features'),
    ]

    operations = [
        migrations.AddField(
            model_name='communityplan',
            name='avatar_url',
            field=models.URLField(blank=True, null=True),
        ),
    ]
