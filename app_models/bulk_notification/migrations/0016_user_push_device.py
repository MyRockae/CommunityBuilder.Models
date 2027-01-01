import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('account', '0005_user_referral_code'),
        ('bulk_notification', '0015_direct_message_event'),
    ]

    operations = [
        migrations.CreateModel(
            name='UserPushDevice',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('token', models.CharField(max_length=255, unique=True)),
                ('platform', models.CharField(choices=[('ios', 'iOS'), ('android', 'Android')], max_length=16)),
                ('app_version', models.CharField(blank=True, default='', max_length=32)),
                ('last_seen_at', models.DateTimeField()),
                ('disabled_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='push_devices', to='account.user')),
            ],
            options={
                'verbose_name': 'User push device',
                'verbose_name_plural': 'User push devices',
                'db_table': 'UserPushDevice',
            },
        ),
        migrations.CreateModel(
            name='PushDelivery',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ticket_id', models.CharField(blank=True, default='', max_length=64)),
                ('error', models.TextField(blank=True, default='')),
                ('sent_at', models.DateTimeField(blank=True, null=True)),
                ('receipt_checked_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('batch', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='push_deliveries', to='bulk_notification.notificationbatch')),
                ('device', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='deliveries', to='bulk_notification.userpushdevice')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='push_deliveries', to='account.user')),
            ],
            options={
                'verbose_name': 'Push delivery',
                'verbose_name_plural': 'Push deliveries',
                'db_table': 'PushDelivery',
            },
        ),
        migrations.AddIndex(
            model_name='userpushdevice',
            index=models.Index(fields=['user', 'disabled_at'], name='push_device_user_active_idx'),
        ),
        migrations.AddIndex(
            model_name='pushdelivery',
            index=models.Index(fields=['ticket_id'], name='push_delivery_ticket_idx'),
        ),
        migrations.AddIndex(
            model_name='pushdelivery',
            index=models.Index(fields=['receipt_checked_at', 'sent_at'], name='push_delivery_receipt_idx'),
        ),
        migrations.AddConstraint(
            model_name='pushdelivery',
            constraint=models.UniqueConstraint(fields=('batch', 'user', 'device'), name='push_delivery_batch_user_device_uq'),
        ),
    ]
