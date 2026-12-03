"""Bổ sung buổi học còn thiếu cho các lớp hiện có để đủ số buổi theo thời lượng khóa học.

Mặc định chỉ liệt kê (chạy thử). Thêm --apply để tạo buổi. Lệnh chỉ THÊM buổi mới,
không sửa hay xóa buổi học, điểm danh, bài tập hiện có.

    python manage.py fill_class_sessions            # xem trước
    python manage.py fill_class_sessions --apply    # thực hiện
    python manage.py fill_class_sessions --apply --class 12
"""
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

from apps.training import services
from apps.training.models import Class, ClassStatus


class Command(BaseCommand):
    help = "Bổ sung buổi học còn thiếu cho lớp theo thời lượng khóa học (mặc định chạy thử)."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Thực sự tạo buổi học (mặc định chỉ xem trước).")
        parser.add_argument("--class", dest="class_id", type=int, help="Chỉ xử lý một lớp theo mã lớp.")

    def handle(self, *args, apply=False, class_id=None, **opts):
        qs = Class.objects.select_related("course").exclude(class_status__in=[ClassStatus.COMPLETED, ClassStatus.CANCELLED])
        if class_id:
            qs = qs.filter(pk=class_id)
        total = 0
        for cls in qs.order_by("pk"):
            missing = services.missing_session_count(cls)
            if not missing:
                continue
            if not apply:
                self.stdout.write(f"[xem trước] {cls.class_name}: khóa {cls.course.duration} buổi, thiếu {missing} buổi")
                total += missing
                continue
            try:
                n = services.fill_missing_sessions(class_obj=cls)
            except ValidationError as exc:
                self.stderr.write(f"[bỏ qua] {cls.class_name}: {' '.join(exc.messages)}")
                continue
            total += n
            self.stdout.write(self.style.SUCCESS(f"{cls.class_name}: đã thêm {n} buổi"))
        verb = "Sẽ thêm" if not apply else "Đã thêm"
        self.stdout.write(f"{verb} tổng cộng {total} buổi." + ("" if apply else " Chạy lại với --apply để thực hiện."))
