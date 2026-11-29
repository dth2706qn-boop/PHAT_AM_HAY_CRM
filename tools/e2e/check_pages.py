"""Kiểm tra mọi trang theo 5 vai trò demo: mã HTTP, chặn truy cập trái quyền, tràn ngang ở desktop/tablet/mobile, lỗi JS.

Chạy: (1) python manage.py migrate && python manage.py seed_demo  (2) python manage.py runserver 127.0.0.1:8765
      (3) pip install playwright && playwright install chromium  (4) python tools/e2e/check_pages.py
"""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:8765")
import json
from playwright.sync_api import sync_playwright
OUT = str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/screenshots"); os.makedirs(OUT, exist_ok=True)
ROLES = {
  "demo_admin": ["/dashboard/", "/staff/", "/crm/", "/crm/facebook/", "/students/", "/training/", "/training/courses/", "/training/enrollments/", "/learning/", "/feedback/", "/pronunciation/", "/care/", "/care/conversations/", "/care/activities/", "/dashboard/reports/"],
  "demo_cskh": ["/dashboard/", "/crm/", "/crm/facebook/", "/students/", "/training/enrollments/", "/care/", "/care/conversations/"],
  "demo_gv": ["/dashboard/", "/crm/", "/training/", "/learning/", "/feedback/", "/pronunciation/"],
  "demo_ta": ["/dashboard/", "/training/", "/feedback/", "/care/", "/care/conversations/"],
  "demo_hv": ["/hoc-vien/", "/hoc-vien/lop-hoc/", "/hoc-vien/bai-tap/", "/hoc-vien/feedback/", "/hoc-vien/phat-am/", "/hoc-vien/ho-tro/", "/hoc-vien/tin-nhan/", "/hoc-vien/ho-so/"],
}
FORBID = {"demo_hv": ["/dashboard/", "/crm/", "/staff/"], "demo_gv": ["/crm/facebook/", "/staff/"], "demo_ta": ["/crm/", "/staff/"], "demo_cskh": ["/staff/", "/dashboard/reports/"]}
VIEWPORTS = {"desktop": (1440, 900), "tablet": (820, 1180), "mobile": (390, 844)}
results = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for user, pages in ROLES.items():
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(BASE + "/accounts/login/")
        pg.fill("input[name=username]", user); pg.fill("input[name=password]", "Demo@12345")
        pg.click("button[type=submit]")
        pg.wait_for_load_state("networkidle")
        landing = pg.url.replace(BASE, "")
        for url in pages:
            r = pg.goto(BASE + url)
            overflow = pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
            results.append({"user": user, "url": url, "status": r.status, "overflow": overflow})
        for url in FORBID.get(user, []):
            r = pg.goto(BASE + url)
            results.append({"user": user, "url": url, "status": r.status, "expect_block": True, "final": pg.url.replace(BASE, "")})
        # responsive screenshots of the home page + one detail page
        home = pages[0]
        for vp, (w, h) in VIEWPORTS.items():
            pg.set_viewport_size({"width": w, "height": h})
            pg.goto(BASE + home)
            ov = pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
            results.append({"user": user, "url": home, "viewport": vp, "overflow": ov})
            pg.screenshot(path=f"{OUT}/{user}_{vp}.png", full_page=(vp != "desktop"))
        pg.set_viewport_size({"width": 1440, "height": 900})
        results.append({"user": user, "landing": landing, "js_errors": errors})
        ctx.close()
    b.close()
json.dump(results, open(str(ROOT / "docs/EVIDENCE/2026-11_dong_bo/e2e_pages_results.json"), "w"), ensure_ascii=False, indent=1)
bad = [r for r in results if (r.get("status") and not r.get("expect_block") and r["status"] != 200) or r.get("overflow") or r.get("js_errors")]
blocked_ok = [r for r in results if r.get("expect_block") and (r["status"] == 403 or "/hoc-vien" in r.get("final", "") or "login" in r.get("final", ""))]
print("checks:", len(results), "problems:", len(bad)); [print(x) for x in bad]
print("blocked as expected:", len(blocked_ok), "/", sum(1 for r in results if r.get("expect_block")))
for r in results:
    if "landing" in r: print(r["user"], "→", r["landing"])
