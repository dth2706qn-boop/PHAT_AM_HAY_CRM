"""E2E nghiệp vụ qua giao diện (dữ liệu demo mới tạo): HV nộp bài + gửi yêu cầu; CSKH tạo Lead; TA soạn feedback; GV duyệt; HV thấy feedback.

Chạy: (1) python manage.py migrate && python manage.py seed_demo  (2) python manage.py runserver 127.0.0.1:8765
      (3) pip install playwright && playwright install chromium  (4) python tools/e2e/business_flow.py
"""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:8765")

import sqlite3
from playwright.sync_api import sync_playwright
DB = str(ROOT / "db.sqlite3")
log = []
def ok(name, cond): log.append(("PASS" if cond else "FAIL", name)); 
def q(sql): return sqlite3.connect(DB).execute(sql).fetchall()
with sync_playwright() as p:
    b = p.chromium.launch()
    def login(u):
        ctx = b.new_context(viewport={"width": 1280, "height": 900}); pg = ctx.new_page()
        pg.goto(BASE + "/accounts/login/"); pg.fill("input[name=username]", u); pg.fill("input[name=password]", "Demo@12345")
        pg.click("button[type=submit]"); pg.wait_for_load_state("networkidle"); return ctx, pg
    # 1. Học viên nộp bài
    ctx, pg = login("demo_hv")
    pg.goto(BASE + "/hoc-vien/bai-tap/")
    pending = [r for r in q("""select r.recipient_id from assignment_recipient r join enrollment e on e.enrollment_id=r.enrollment_id
        join student s on s.student_id=e.student_id join auth_user u on u.id=s.user_id
        where u.username='demo_hv' and not exists(select 1 from submission x where x.recipient_id=r.recipient_id)""")]
    rid = pending[0][0]
    pg.goto(f"{BASE}/hoc-vien/bai-tap/{rid}/")
    pg.fill("input[name=file_url]", "https://evil.example.com/x.mp3"); pg.locator("form button.btn-primary.w-100").click()
    ok("HV: link ngoài danh sách cho phép bị từ chối", pg.locator("form .text-danger.small, form .alert-danger").count() > 0 and "evil" not in str(q("select file_url from submission")))
    pg.fill("input[name=file_url]", "https://drive.google.com/file/d/e2e-demo"); pg.fill("textarea[name=submission_content]", "Bài E2E"); pg.locator("form button.btn-primary.w-100").click()
    pg.wait_for_load_state("networkidle")
    ok("HV: nộp bài tạo SUBMISSION is_final", q(f"select count(*) from submission where recipient_id={rid} and is_final=1")[0][0] == 1)
    pg.screenshot(path=str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/screenshots") + "/flow_hv_submitted.png")
    # 2. Học viên gửi yêu cầu hỗ trợ
    pg.goto(BASE + "/hoc-vien/ho-tro/")
    pg.select_option("select[name=ticket_category]", "PRONUNCIATION_PRACTICE"); pg.fill("input[name=title]", "E2E cần luyện /r/"); pg.fill("textarea[name=description]", "Em chưa phát âm được /r/")
    pg.locator("form button.btn-primary.w-100").click(); pg.wait_for_load_state("networkidle")
    ok("HV: tạo CARE_TICKET trạng thái NEW", q("select ticket_status from care_ticket where title='E2E cần luyện /r/'") == [("NEW",)])
    pg.screenshot(path=str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/screenshots") + "/flow_hv_support.png", full_page=True)
    ctx.close()
    # 3. CSKH tạo Lead + cảnh báo trùng
    ctx, pg = login("demo_cskh")
    pg.goto(BASE + "/crm/new/")
    pg.fill("input[name=full_name]", "Khách E2E"); pg.fill("input[name=phone]", "0987 000 111"); pg.select_option("select[name=lead_source]", "WEBSITE")
    pg.locator("form button[type=submit]").last.click(); pg.wait_for_load_state("networkidle")
    ok("CSKH: tạo Lead mới (NEW)", q("select lead_status from lead where full_name='Khách E2E'") == [("NEW",)])
    pg.screenshot(path=str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/screenshots") + "/flow_cskh_lead.png", full_page=True)
    pg.goto(BASE + "/crm/new/")
    pg.fill("input[name=full_name]", "Khách E2E 2"); pg.fill("input[name=phone]", "+84987000111"); pg.select_option("select[name=lead_source]", "WEBSITE")
    pg.locator("form button[type=submit]").last.click(); pg.wait_for_load_state("networkidle")
    ok("CSKH: SĐT trùng (khác định dạng) bị phát hiện", q("select count(*) from lead where full_name='Khách E2E 2'")[0][0] == 0 or "trùng" in pg.content().lower())
    ctx.close()
    # 4. TA soạn phản hồi gửi duyệt cho bài nộp

    sid = q(f"select submission_id from submission where recipient_id={rid}")[0][0]
    ctx, pg = login("demo_ta")
    pg.goto(f"{BASE}/feedback/submissions/{sid}/")
    pg.fill("textarea[name=fb-content]", "E2E: âm cuối /d/ rõ hơn"); 
    pg.locator("button[name=save_feedback][value=review]").click(); pg.wait_for_load_state("networkidle")
    st = q(f"select feedback_status from feedback where submission_id={sid}")
    ok("TA: phản hồi PENDING_REVIEW", st == [("PENDING_REVIEW",)])
    ok("TA: không có nút duyệt", pg.locator("button[value=approve]").count() == 0)
    # CSKH nhập trùng SĐT → cảnh báo trùng
    ctx.close()
    # 5. GV duyệt
    ctx, pg = login("demo_gv")
    fid = q(f"select feedback_id from feedback where submission_id={sid}")[0][0]
    pg.goto(f"{BASE}/feedback/{fid}/")
    pg.screenshot(path=str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/screenshots") + "/flow_gv_review.png", full_page=True)
    pg.locator("button[name=approve]").click(); pg.wait_for_load_state("networkidle")
    ok("GV: duyệt → APPROVED, bài nộp REVIEWED", q(f"select f.feedback_status, s.submission_status from feedback f join submission s on s.submission_id=f.submission_id where f.submission_id={sid}") == [("APPROVED", "REVIEWED")])
    ctx.close()
    # 6. HV thấy phản hồi
    ctx, pg = login("demo_hv")
    pg.goto(BASE + "/hoc-vien/feedback/")
    ok("HV: thấy phản hồi đã duyệt", "âm cuối /d/ rõ hơn" in pg.content())
    pg.screenshot(path=str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/screenshots") + "/flow_hv_feedback.png", full_page=True)
    ctx.close(); b.close()
for s, n in log: print(s, n)
