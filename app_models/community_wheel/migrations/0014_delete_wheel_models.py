from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("community_wheel", "0013_alter_wheel_round_duration_days"),
    ]

    operations = [
        migrations.DeleteModel(name="WheelHandoffAttachment"),
        migrations.DeleteModel(name="WheelHandoff"),
        migrations.DeleteModel(name="WheelParticipant"),
        migrations.DeleteModel(name="Wheel"),
    ]
