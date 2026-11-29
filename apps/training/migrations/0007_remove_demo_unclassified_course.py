from django.db import migrations

DEMO_NAME = "[DEMO] Khóa học cũ chưa phân loại"


def remove_demo_course(apps, schema_editor):
    """Xóa khóa học DEMO 'chưa phân loại' do seed_demo tạo trước đây.

    Chỉ xóa khi đúng tên bản ghi demo và chưa có lớp, đăng ký, bài học hay đề xuất đánh giá nào tham chiếu.
    """
    Course = apps.get_model("training", "Course")
    for course in Course.objects.filter(course_name=DEMO_NAME):
        if (course.classes.exists() or course.enrollments.exists() or course.lessons.exists()
                or course.recommended_in_assessments.exists()):
            continue
        course.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("training", "0006_session_labels_and_capacity_cleanup"),
        ("crm", "0003_assessment_facebook_outbound_log_revision"),
    ]
    operations = [migrations.RunPython(remove_demo_course, migrations.RunPython.noop)]
