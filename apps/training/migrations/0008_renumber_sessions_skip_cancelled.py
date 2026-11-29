"""Đánh lại số buổi học: buổi đã hủy không được tính.

Chỉ đổi cột session_number (không xóa/không thêm bản ghi). Buổi đang diễn ra /
đã học được đánh 1..n theo ngày, giờ; buổi đã hủy xếp số sau cùng.
"""
from django.db import migrations


def renumber(apps, schema_editor):
    Class = apps.get_model("training", "Class")
    Session = apps.get_model("training", "Session")
    for cls in Class.objects.all():
        rows = list(Session.objects.filter(class_obj=cls).order_by("session_date", "start_time", "pk"))
        ordered = ([s for s in rows if s.session_status != "CANCELLED"]
                   + [s for s in rows if s.session_status == "CANCELLED"])
        wanted = {s.pk: i for i, s in enumerate(ordered, start=1)}
        changed = [s for s in ordered if s.session_number != wanted[s.pk]]
        if not changed:
            continue
        offset = max([s.session_number for s in rows] + [len(rows)]) + 1
        for i, s in enumerate(changed):
            Session.objects.filter(pk=s.pk).update(session_number=offset + i)
        for s in changed:
            Session.objects.filter(pk=s.pk).update(session_number=wanted[s.pk])


class Migration(migrations.Migration):
    dependencies = [("training", "0007_remove_demo_unclassified_course")]
    operations = [migrations.RunPython(renumber, migrations.RunPython.noop)]
