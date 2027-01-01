from django.db import migrations, models


def backfill_confirmed_folders(apps, schema_editor):
    CommunityDriveConnection = apps.get_model(
        'community_resource',
        'CommunityDriveConnection',
    )
    CommunityDriveConnection.objects.exclude(resource_folder_id='').update(
        resource_folder_confirmed=True,
    )
    CommunityDriveConnection.objects.exclude(store_folder_id='').update(
        store_folder_confirmed=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('community_resource', '0016_resource_community_plans'),
    ]

    operations = [
        migrations.AddField(
            model_name='communitydriveconnection',
            name='resource_folder_confirmed',
            field=models.BooleanField(
                default=False,
                help_text='True after the owner confirms the Resources folder or My Drive',
            ),
        ),
        migrations.AddField(
            model_name='communitydriveconnection',
            name='store_folder_confirmed',
            field=models.BooleanField(
                default=False,
                help_text='True after the owner confirms the Store folder or My Drive',
            ),
        ),
        migrations.RunPython(backfill_confirmed_folders, migrations.RunPython.noop),
    ]
