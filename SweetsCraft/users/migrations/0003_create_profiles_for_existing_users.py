from django.conf import settings
from django.db import migrations


def create_missing_profiles(apps, schema_editor):
    Profile = apps.get_model('users', 'Profile')
    User = apps.get_model(*settings.AUTH_USER_MODEL.split('.'))
    database = schema_editor.connection.alias

    for user in User.objects.using(database).all().iterator():
        Profile.objects.using(database).get_or_create(user_id=user.pk)


class Migration(migrations.Migration):
    dependencies = [
        ('users', '0002_profile_bonus_points_profile_bonus_rubles_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(create_missing_profiles, migrations.RunPython.noop),
    ]
