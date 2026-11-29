"""Chụp màn hình thật các trang chính theo vai trò (desktop 1440px và mobile 390px) + đo tràn ngang/đè chữ.

Chạy: (1) python manage.py migrate && python manage.py seed_demo
      (2) python manage.py runserver 127.0.0.1:8765
      (3) pip install playwright && playwright install chromium
      (4) python tools/e2e/capture_screens.py   → docs/UI/screens/*.png + docs/UI/screens/layout_check.txt
Biến môi trường: E2E_BASE (mặc định http://127.0.0.1:8765), E2E_DB (mặc định db.sqlite3), CHROME_PATH (tùy chọn),
E2E_OUT (thư mục ảnh, mặc định docs/UI/screens), E2E_ALL_MOBILE=1 (chụp mobile cho mọi trang).
"""
import os
import sqlite3
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:8765")
DB = sqlite3.connect(os.environ.get("E2E_DB", str(ROOT / "db.sqlite3")))
OUT = Path(os.environ.get("E2E_OUT") or ROOT / "docs/UI/screens")
OUT.mkdir(parents=True, exist_ok=True)


def one(sql):
    row = DB.execute(sql).fetchone()
    return row[0] if row else None


HV = "(select s.student_id from student s join auth_user u on u.id=s.user_id where u.username='demo_hv')"
I = {
    "lead": one("select lead_id from placement_assessment where assessment_status='COMPLETED' limit 1"),
    "assess": one("select assessment_id from placement_assessment where assessment_status='IN_PROGRESS' limit 1"),
    "fb": one("select min(facebook_message_id) from facebook_inbound_message"),
    "student": one(f"select {HV}"),
    "course": one("select course_id from course where course_name='Phát Âm Nền Tảng'"),
    "cls": one(f"select class_id from enrollment where student_id={HV} and class_id is not null limit 1"),
    "enr": one("select min(enrollment_id) from enrollment"),
    "ticket": one("select care_ticket_id from care_ticket where due_at is not null order by 1 limit 1"),
    "conv": one("select max(conversation_id) from conversation"),
    "sub": one("select submission_id from submission where submission_status='LATE' limit 1"),
    "rec": one(f"select r.recipient_id from assignment_recipient r join assignment a on a.assignment_id=r.assignment_id "
               f"join enrollment e on e.enrollment_id=r.enrollment_id where e.student_id={HV} and a.title like '%Shadowing%' "
               f"and a.assignment_status='PUBLISHED' limit 1"),
}
PAGES = [
    ("demo_cskh", "/crm/", "01_crm_lead_list"),
    ("demo_cskh", f"/crm/{I['lead']}/", "02_crm_lead_detail"),
    ("demo_cskh", "/crm/assessments/", "03_assessment_list_cskh"),
    ("demo_gv", f"/crm/assessments/{I['assess']}/", "04_assessment_detail_teacher"),
    ("demo_cskh", "/crm/facebook/", "05_facebook_inbox"),
    ("demo_cskh", f"/crm/facebook/{I['fb']}/", "06_facebook_thread"),
    ("demo_cskh", "/students/", "07_student_list"),
    ("demo_cskh", f"/students/{I['student']}/", "08_student_detail"),
    ("demo_admin", "/training/courses/", "09_course_list"),
    ("demo_admin", f"/training/courses/{I['course']}/", "10_course_detail"),
    ("demo_cskh", "/training/enrollments/", "11_enrollment_list"),
    ("demo_cskh", f"/training/enrollments/{I['enr']}/", "12_enrollment_detail"),
    ("demo_admin", "/training/", "13_training_overview"),
    ("demo_gv", f"/training/{I['cls']}/", "14_class_detail_teacher"),
    ("demo_gv", f"/training/{I['cls']}/sessions/new/", "15_session_form"),
    ("demo_cskh", "/care/", "16_ticket_list"),
    ("demo_cskh", f"/care/tickets/{I['ticket']}/", "17_ticket_detail"),
    ("demo_cskh", "/care/conversations/", "18_conversation_list"),
    ("demo_cskh", f"/care/conversations/{I['conv']}/", "19_conversation_detail"),
    ("demo_gv", f"/feedback/submissions/{I['sub']}/", "20_grading"),
    ("demo_cskh", "/crm/new/", "21_form_lead_create"),
    ("demo_hv", "/hoc-vien/khoa-hoc/", "22_portal_courses"),
    ("demo_hv", f"/hoc-vien/lop-hoc/{I['cls']}/", "23_portal_class_sessions"),
    ("demo_hv", f"/hoc-vien/bai-tap/{I['rec']}/", "24_portal_assignment_shadowing"),
    ("demo_hv", "/hoc-vien/ho-so/", "25_portal_profile"),
    ("demo_admin", "/dashboard/", "26_dashboard_admin"),
    ("demo_hv", "/hoc-vien/", "27_portal_home"),
    ("demo_hv", "/hoc-vien/phat-am/", "28_portal_pronunciation"),
    ("demo_hv", f"/hoc-vien/tin-nhan/{I['conv']}/", "29_portal_conversation"),
    ("demo_admin", "/dashboard/reports/", "30_reports"),
    (None, "/accounts/login/", "00_login"),
]
# Bỏ trang cần ID mà dữ liệu hiện tại không có (VD: chưa có tin Facebook thật).
PAGES = [row for row in PAGES if "/None/" not in row[1]]
ALL_MOBILE = os.environ.get("E2E_ALL_MOBILE") == "1"
CHECK_JS = """() => {
  const doc = document.documentElement;
  const overflowX = doc.scrollWidth - doc.clientWidth;
  let overlaps = 0;
  document.querySelectorAll('table.data-table td, table.mini-table td').forEach(td => {
    if (td.scrollWidth - td.clientWidth > 2 && getComputedStyle(td).overflow !== 'visible') overlaps++;
  });
  const badges = [...document.querySelectorAll('td .status-badge')].filter(b => {
    const r = b.getBoundingClientRect(), p = b.closest('td').getBoundingClientRect();
    return r.right > p.right + 1;
  }).length;
  return {overflowX, overlaps, badges};
}"""

lines = []
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None)
    sessions = {}
    for user, url, name in PAGES:
        for label, size in (("desktop", (1440, 900)), ("mobile", (390, 844))):
            key = (user, label)
            if key not in sessions:
                ctx = browser.new_context(viewport={"width": size[0], "height": size[1]})
                page = ctx.new_page()
                if user:
                    page.goto(BASE + "/accounts/login/")
                    page.fill("input[name=username]", user)
                    page.fill("input[name=password]", "Demo@12345")
                    page.click("button[type=submit]")
                    page.wait_for_load_state("networkidle")
                sessions[key] = page
            page = sessions[key]
            resp = page.goto(BASE + url)
            page.wait_for_load_state("networkidle")
            m = page.evaluate(CHECK_JS)
            lines.append(f"{label:7} {user or '-':10} {resp.status} {url:42} tràn ngang={m['overflowX']}px ô bị cắt={m['overlaps']} badge tràn={m['badges']}")
            if label == "desktop" or ALL_MOBILE or name in ("06_facebook_thread", "23_portal_class_sessions", "09_course_list", "11_enrollment_list"):
                page.screenshot(path=str(OUT / f"{name}_{label}.png"), full_page=True)
    browser.close()
(OUT / "layout_check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
