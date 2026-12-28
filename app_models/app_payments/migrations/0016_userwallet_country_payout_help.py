from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('app_payments', '0015_plan_referral_earnings'),
    ]

    operations = [
        migrations.AlterField(
            model_name='userwallet',
            name='country',
            field=models.CharField(
                blank=True,
                help_text='ISO 3166-1 alpha-2 country for personal payout routing (null until set)',
                max_length=2,
                null=True,
            ),
        ),
    ]
