import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community_course', '0018_course_featured_at'),
        ('community_course_content', '0022_lessondefinition_quiz'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='UserCourseWatch',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('last_watched_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('course', models.ForeignKey(
                    help_text='Course that was opened',
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='user_watches',
                    to='community_course.course',
                )),
                ('last_placement', models.ForeignKey(
                    blank=True,
                    help_text='Syllabus row last opened; null if that placement was deleted',
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name='user_watches',
                    to='community_course_content.courselessonplacement',
                )),
                ('user', models.ForeignKey(
                    help_text='Member who opened a lesson',
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='course_watches',
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                'verbose_name': 'User Course Watch',
                'verbose_name_plural': 'User Course Watches',
                'db_table': 'UserCourseWatch',
                'ordering': ['-last_watched_at'],
                'unique_together': {('user', 'course')},
            },
        ),
        migrations.AddIndex(
            model_name='usercoursewatch',
            index=models.Index(fields=['user', '-last_watched_at'], name='ucw_user_watched_idx'),
        ),
    ]
