from django.db import migrations, models
from django.db.models.functions import Lower


class Migration(migrations.Migration):

    dependencies = [
        ("community", "0035_referral_stamps_and_group_bonus"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="community",
            constraint=models.UniqueConstraint(
                Lower("alias"),
                name="community_alias_lower_uniq",
            ),
        ),
    ]
