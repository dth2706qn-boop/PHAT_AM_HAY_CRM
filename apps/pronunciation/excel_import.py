"""Nhập danh mục lỗi phát âm từ Excel; không ghi đè mã đã tồn tại."""
from io import BytesIO
from zipfile import BadZipFile, ZipFile

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from apps.core.rbac import RoleCode, get_staff, role_required
from .models import ErrorCategory, ErrorStatus, PronunciationError

HEADERS = ("Mã lỗi", "Tên lỗi", "Nhóm lỗi", "Mô tả", "Ví dụ",
           "Hướng dẫn sửa lỗi", "Trạng thái")
MAX_ROWS = 1000
MAX_SIZE = 2 * 1024 * 1024


def _choice(value, choices, default=None):
    if not value:
        return default
    for code, label in choices:
        if value.casefold() in (code.casefold(), label.casefold()):
            return code
    raise ValidationError(f"Giá trị không hợp lệ: {value}")


def parse_catalog(file):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    if not file.name.lower().endswith(".xlsx") or file.size > MAX_SIZE:
        raise ValidationError("Chỉ nhận file .xlsx tối đa 2 MB.")
    file.seek(0)
    data = file.read()
    try:
        with ZipFile(BytesIO(data)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 20 * 1024 * 1024:
                raise ValidationError("Nội dung Excel quá lớn.")
        workbook = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    except (BadZipFile, InvalidFileException, OSError, ValueError, KeyError, SyntaxError) as exc:
        raise ValidationError("Không đọc được file Excel. Hãy sử dụng file mẫu.") from exc

    result, errors, seen = [], [], set()
    try:
        sheet = workbook.worksheets[0]
        if sheet.max_row and sheet.max_row > MAX_ROWS + 1:
            raise ValidationError("Mỗi lần nhập tối đa 1.000 dòng dữ liệu.")
        rows = sheet.iter_rows(min_row=1, max_col=7)
        first = next(rows, ())
        if tuple(str(cell.value or "").strip() for cell in first) != HEADERS:
            raise ValidationError("Tiêu đề cột không đúng. Hãy tải file mẫu và giữ nguyên hàng đầu tiên.")
        for number, row in enumerate(rows, 2):
            if number > MAX_ROWS + 1:
                raise ValidationError("Mỗi lần nhập tối đa 1.000 dòng dữ liệu.")
            if all(cell.value is None or str(cell.value).strip() == "" for cell in row):
                continue
            try:
                if any(cell.data_type == "f" for cell in row):
                    raise ValidationError("Không sử dụng công thức Excel; hãy dán giá trị.")
                code, name, category, description, example, correction, status = [
                    str(cell.value).strip() if cell.value is not None else "" for cell in row
                ]
                code = code.upper()
                if not code or not name:
                    raise ValidationError("Mã lỗi và tên lỗi là bắt buộc.")
                if code in seen:
                    raise ValidationError(f"Mã lỗi {code} bị trùng trong file.")
                obj = PronunciationError(
                    error_code=code, error_name=name,
                    error_category=_choice(category, ErrorCategory.choices),
                    description=description or None, example=example or None,
                    suggested_correction=correction or None,
                    error_status=_choice(status, ErrorStatus.choices, ErrorStatus.ACTIVE),
                )
                # Validate field types and choices without requiring the creator yet.
                obj.clean_fields(exclude={"created_by"})
                seen.add(code)
                result.append(obj)
            except ValidationError as exc:
                errors.append(f"Dòng {number}: " + "; ".join(exc.messages))
        if errors:
            raise ValidationError(errors)
        if not result:
            raise ValidationError("File chưa có dữ liệu lỗi phát âm.")
        return result
    finally:
        workbook.close()


@role_required(RoleCode.ADMIN)
@require_GET
def catalog_template(request):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Danh muc loi"
    ws.append(HEADERS)
    ws.freeze_panes = "A2"
    for index, width in enumerate((18, 34, 23, 45, 30, 50, 22), 1):
        ws.column_dimensions[get_column_letter(index)].width = width
        ws.cell(1, index).font = Font(bold=True)
    ws.column_dimensions["A"].number_format = "@"
    guide = wb.create_sheet("Huong dan")
    guide.append(["Mã lỗi và tên lỗi là bắt buộc. Mã đã tồn tại sẽ được bỏ qua."])
    guide.append(["Nhóm lỗi (mã hoặc tên tiếng Việt)"])
    for code, label in ErrorCategory.choices:
        guide.append([code, label])
    guide.append(["Trạng thái (để trống mặc định Đang sử dụng)"])
    for code, label in ErrorStatus.choices:
        guide.append([code, label])
    stream = BytesIO()
    wb.save(stream)
    response = HttpResponse(stream.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="Mau_danh_muc_loi_phat_am.xlsx"'
    return response


@role_required(RoleCode.ADMIN)
@require_http_methods(["GET", "POST"])
def catalog_import(request):
    errors = []
    if request.method == "POST":
        file = request.FILES.get("excel_file")
        if not file:
            errors = ["Vui lòng chọn file Excel."]
        else:
            try:
                rows = parse_catalog(file)
                staff = get_staff(request.user, required=True)
                created = skipped = 0
                with transaction.atomic():
                    for obj in rows:
                        if PronunciationError.objects.filter(error_code=obj.error_code).exists():
                            skipped += 1
                            continue
                        obj.created_by = staff
                        obj.full_clean()
                        obj.save()
                        created += 1
                messages.success(request, f"Đã nhập {created} lỗi mới; bỏ qua {skipped} mã đã tồn tại.")
                return redirect("pronunciation:catalog")
            except ValidationError as exc:
                errors = exc.messages
            except IntegrityError:
                errors = ["Dữ liệu thay đổi trong lúc nhập. Không có dòng nào được lưu; vui lòng thử lại."]
            except ImportError:
                errors = ["Máy chủ chưa cài openpyxl. Hãy liên hệ quản trị viên."]
    return render(request, "pronunciation/catalog_import.html", {"errors": errors})
