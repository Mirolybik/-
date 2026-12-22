"""Группа менеджеров поездок с базовыми разрешениями.

Разрешения создаются здесь явно: на чистой базе post_migrate ещё не успел
создать стандартные Permission, а группе они уже нужны.
"""

from django.db import migrations

GROUP_NAME = "Менеджеры поездок"
PERMISSIONS = {
    "view_ride": "Может просматривать поездки",
    "change_ride": "Может изменять поездки",
    "cancel_ride": "Может отменять любые поездки",
}


def create_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")
    Ride = apps.get_model("velotrack", "Ride")

    content_type, _ = ContentType.objects.get_or_create(
        app_label="velotrack",
        model="ride",
    )
    permissions = []
    for codename, name in PERMISSIONS.items():
        permission, _ = Permission.objects.get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": name},
        )
        permissions.append(permission)

    group, _ = Group.objects.get_or_create(name=GROUP_NAME)
    group.permissions.set(permissions)


def remove_group(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=GROUP_NAME).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("velotrack", "0007_alter_ride_options"),
    ]

    operations = [
        migrations.RunPython(create_group, remove_group),
    ]
