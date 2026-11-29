"""Hàm tạo dữ liệu cho kiểm thử tự động (không phải dữ liệu nghiệp vụ)."""
from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.utils import timezone

PWD = "Test@12345"


def make_staff(username, group, staff_type, code=None):
    from apps.accounts.models import Staff

    u = User.objects.create_user(username=username, password=PWD)
    u.groups.add(Group.objects.get(name=group))
    return Staff.objects.create(user=u, staff_code=code or username.upper(), staff_name=username.title(), staff_type=staff_type)


def make_team():
    return {
        "admin": make_staff("ql", "ADMIN", "MANAGER"),
        "cskh": make_staff("cskh", "CSKH", "CSKH"),
        "gv": make_staff("gv", "TEACHER", "TEACHER"),
        "ta": make_staff("ta", "TA", "TEACHING_ASSISTANT"),
    }


def make_course(name="IPA", fee="3900000"):
    from apps.training.models import Course
    return Course.objects.create(course_name=name, duration=24, tuition_fee=Decimal(fee))


def make_class(course, name="IPA-01", min_c=5, max_c=10, start_offset=-7, length=60):
    from apps.training.models import Class
    today = timezone.localdate()
    return Class.objects.create(course=course, class_name=name, start_date=today + timedelta(days=start_offset),
                                end_date=today + timedelta(days=start_offset + length), min_capacity=min_c, max_capacity=max_c)


def make_student(name="Học viên A", phone="0911000001", with_user=None):
    from apps.students.models import Student
    s = Student.objects.create(full_name=name, phone=phone)
    if with_user:
        u = User.objects.create_user(username=with_user, password=PWD)
        u.groups.add(Group.objects.get(name="STUDENT"))
        s.user = u
        s.save()
    return s


def confirmed_enrollment(student, course, team):
    from apps.training import services as t
    e = t.create_enrollment(student=student, course=course, performed_by=team["cskh"].user)
    t.confirm_payment(enrollment=e, performed_by=team["cskh"].user)
    return t.confirm_enrollment(enrollment=e, performed_by=team["cskh"].user)


def running_class(team, course=None, students=1, name="IPA-01"):
    """Lớp đã mở có GV/TA, 1 buổi học và `students` học viên ACTIVE. Trả về (class, [enrollments])."""
    from apps.training import services as t
    from apps.training.models import Session
    course = course or make_course()
    cls = make_class(course, name=name)
    A = team["admin"].user
    t.assign_staff(class_obj=cls, staff=team["gv"], assignment_role="TEACHER", performed_by=A)
    t.assign_staff(class_obj=cls, staff=team["ta"], assignment_role="TEACHING_ASSISTANT", performed_by=A)
    t.save_session(session=Session(class_obj=cls, session_number=1, session_date=timezone.localdate(),
                                   start_time=time(19), end_time=time(20, 30)), performed_by=A)
    ens = []
    for i in range(students):
        s = make_student(f"HV {name} {i}", f"09{abs(hash(name)) % 10**6:06d}{i:02d}", with_user=f"hv_{name}_{i}".lower().replace("-", ""))
        e = confirmed_enrollment(s, course, team)
        t.place_in_class(enrollment=e, class_obj=cls, performed_by=team["cskh"].user)
        ens.append(e)
    # Test fixture: mark the class operational without exercising the production
    # open-class rule (which is covered by EnrollmentTests and requires >=5).
    from apps.training.models import EnrollmentStatus, ClassStatus
    cls.enrollments.filter(pk__in=[e.pk for e in ens]).update(enrollment_status=EnrollmentStatus.ACTIVE)
    cls.class_status = ClassStatus.IN_PROGRESS
    cls.save(update_fields=["class_status", "updated_at"])
    for e in ens:
        e.refresh_from_db()
    cls.refresh_from_db()
    return cls, ens
