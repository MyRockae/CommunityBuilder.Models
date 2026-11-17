from django.db import migrations, models


def stamp_featured_at(apps, schema_editor):
    Course = apps.get_model('community_course', 'Course')
    for course in Course.objects.filter(is_featured=True, featured_at__isnull=True).iterator():
        course.featured_at = course.updated_at or course.created_at
        course.save(update_fields=['featured_at'])


class Migration(migrations.Migration):

    dependencies = [
        ('community_course', '0017_course_is_downloadable'),
    ]

    operations = [
        migrations.AddField(
            model_name='course',
            name='featured_at',
            field=models.DateTimeField(
                blank=True,
                help_text='When this course was last featured. Cleared when unfeatured. Used to drop the oldest course past the featured limit.',
                null=True,
            ),
        ),
        migrations.RunPython(stamp_featured_at, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='course',
            name='public_preview_scope',
        ),
    ]
