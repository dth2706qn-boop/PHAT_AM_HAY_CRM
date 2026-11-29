from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("training", "0004_alter_session_lesson_content_lesson_session_lesson_and_more"),
    ]

    def normalize_capacity(apps, schema_editor):
        Class = apps.get_model("training", "Class")
        for row in Class.objects.all().only("pk", "min_capacity", "max_capacity").iterator():
            minimum = max(5, min(int(row.min_capacity), 10))
            maximum = max(5, min(int(row.max_capacity), 10))
            if minimum > maximum:
                minimum = maximum
            if (row.min_capacity, row.max_capacity) != (minimum, maximum):
                Class.objects.filter(pk=row.pk).update(min_capacity=minimum, max_capacity=maximum)

    operations = [
        migrations.RunPython(normalize_capacity, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="class",
            constraint=models.CheckConstraint(
                condition=models.Q(min_capacity__gte=5),
                name="ck_class_min_capacity_at_least_5",
            ),
        ),
        migrations.AddConstraint(
            model_name="class",
            constraint=models.CheckConstraint(
                condition=models.Q(max_capacity__lte=10),
                name="ck_class_max_capacity_at_most_10",
            ),
        ),
    ]
