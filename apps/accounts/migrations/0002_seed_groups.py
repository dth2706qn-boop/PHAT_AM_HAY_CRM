"""Tạo 5 Django Group vai trò (ERD mục VIII: Group thay cho ROLE/USER_ROLE).

Đây là dữ liệu cấu hình bắt buộc để phân quyền hoạt động, không phải dữ liệu nghiệp vụ.
"""
from django.db import migrations

GROUPS = ["ADMIN", "CSKH", "TEACHER", "TA", "STUDENT"]


def seed(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for name in GROUPS:
        Group.objects.get_or_create(name=name)


def unseed(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name__in=GROUPS).delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(seed, unseed)]
