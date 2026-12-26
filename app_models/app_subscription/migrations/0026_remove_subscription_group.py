from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('app_subscription', '0025_community_plan_entitlements'),
        ('community', '0042_remove_group_selling_fields'),
        ('app_payments', '0015_plan_referral_earnings'),
    ]
    operations = [
        migrations.RemoveField(model_name='communitymembersubscription', name='community_group'),
    ]
