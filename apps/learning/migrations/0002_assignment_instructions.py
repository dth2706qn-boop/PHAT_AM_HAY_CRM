from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="assignment",
            name="description",
            field=models.TextField(blank=True, null=True, verbose_name="Yêu cầu ngắn gọn"),
        ),
        migrations.AddField(
            model_name="assignment",
            name="instructions",
            field=models.TextField(blank=True, null=True, verbose_name="Hướng dẫn chi tiết"),
        ),
    ]
