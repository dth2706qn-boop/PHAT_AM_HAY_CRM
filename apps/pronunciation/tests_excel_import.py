from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from apps.core.testing import make_team
from .excel_import import HEADERS
from .models import PronunciationError


def upload(rows):
    wb = Workbook()
    wb.active.append(HEADERS)
    for row in rows:
        wb.active.append(row)
    buffer = BytesIO()
    wb.save(buffer)
    return SimpleUploadedFile("loi.xlsx", buffer.getvalue())


class CatalogExcelTests(TestCase):
    def setUp(self):
        self.team = make_team()
        self.url = reverse("pronunciation:catalog_import")
        self.client.force_login(self.team["admin"].user)

    def test_import_and_skip_existing(self):
        response = self.client.post(self.url, {"excel_file": upload([
            ["end-01", "Bỏ âm cuối", "Âm cuối", "", "cat", "Luyện âm cuối", ""],
            ["v-01", "Nhầm nguyên âm", "VOWEL", "", "", "", "Ngừng sử dụng"],
        ])})
        self.assertRedirects(response, reverse("pronunciation:catalog"), fetch_redirect_response=False)
        error = PronunciationError.objects.get(error_code="END-01")
        self.assertEqual(error.error_category, "FINAL_SOUND")
        self.assertEqual(error.error_status, "ACTIVE")
        self.assertEqual(error.created_by, self.team["admin"])
        self.assertEqual(PronunciationError.objects.get(error_code="V-01").error_status, "INACTIVE")
        self.client.post(self.url, {"excel_file": upload([
            ["END-01", "Không ghi đè", "OTHER", "", "", "", ""],
        ])})
        error.refresh_from_db()
        self.assertEqual(error.error_name, "Bỏ âm cuối")

    def test_invalid_row_rolls_back_all(self):
        response = self.client.post(self.url, {"excel_file": upload([
            ["NEW-01", "Lỗi mới", "OTHER"], ["NEW-02", "", "OTHER"],
        ])})
        self.assertContains(response, "Dòng 3")
        self.assertFalse(PronunciationError.objects.filter(error_code__startswith="NEW-").exists())

    def test_duplicate_in_file_rejected(self):
        response = self.client.post(self.url, {"excel_file": upload([
            ["dup", "Lỗi 1"], ["DUP", "Lỗi 2"],
        ])})
        self.assertContains(response, "bị trùng")
        self.assertFalse(PronunciationError.objects.filter(error_code="DUP").exists())

    def test_teacher_cannot_import_or_download_template(self):
        self.client.force_login(self.team["gv"].user)
        self.assertEqual(self.client.post(self.url, {"excel_file": upload([["X", "X"]])}).status_code, 403)
        self.assertEqual(self.client.get(reverse("pronunciation:catalog_template")).status_code, 403)

    def test_template_headers(self):
        response = self.client.get(reverse("pronunciation:catalog_template"))
        self.assertEqual(response.status_code, 200)
        wb = load_workbook(BytesIO(response.content), read_only=True)
        self.assertEqual(tuple(next(wb.active.values)), HEADERS)
        wb.close()
