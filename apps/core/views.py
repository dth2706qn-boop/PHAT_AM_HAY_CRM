"""Danh sách dùng chung cho giao diện Quản lý/Nhân viên: tìm kiếm, bộ lọc, sắp xếp và phân trang ở tầng QuerySet."""
import datetime
from decimal import Decimal
from urllib.parse import urlencode

from django.core.exceptions import FieldDoesNotExist
from django.utils import timezone
from django.views.generic import ListView

from .rbac import RoleRequiredMixin, has_role
from .templatetags.pah_tags import status_badge, vnd

PAGE_SIZE_CHOICES = (10, 20, 50, 100)


def _resolve_order_field(model, attr):
    """Chuyển đường dẫn thuộc tính hiển thị ('student.full_name', 'get_x_status_display') thành trường ORDER BY.

    Trả None nếu cột là thuộc tính tính toán (không sắp xếp được ở database).
    """
    path = attr
    if path.startswith("get_") and path.endswith("_display"):
        path = path[4:-8]
    parts = path.split(".")
    current = model
    resolved = []
    for i, part in enumerate(parts):
        try:
            field = current._meta.get_field(part)
        except FieldDoesNotExist:
            return None
        resolved.append(part)
        if field.is_relation:
            if i == len(parts) - 1:
                # Sắp xếp theo khóa ngoại → dùng tên hiển thị nếu có, nếu không dùng khóa.
                return "__".join(resolved)
            current = field.related_model
    return "__".join(resolved)


def _format_cell(value, attr):
    if value in (None, ""):
        return "–"
    if isinstance(value, datetime.datetime):
        return timezone.localtime(value).strftime("%d/%m/%Y %H:%M") if timezone.is_aware(value) else value.strftime("%d/%m/%Y %H:%M")
    if isinstance(value, datetime.date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal) and ("fee" in attr or "tuition" in attr or "amount" in attr):
        return vnd(value)
    if isinstance(value, bool):
        return "Có" if value else "Không"
    return value


def _column_class(attr, value):
    if attr.endswith("_status_display") or attr in ("get_priority_display",):
        return "col-status"
    if attr.endswith("_id") or attr in ("pk", "code"):
        return "col-id"
    if isinstance(value, (datetime.date, datetime.datetime)) or attr.endswith(("_at", "_date")):
        return "col-date"
    if "fee" in attr or "tuition" in attr:
        return "col-money"
    return ""


class SkeletonListView(RoleRequiredMixin, ListView):
    """Danh sách có tìm kiếm, bộ lọc trạng thái, sắp xếp tăng/giảm theo cột và phân trang.

    columns = [(tiêu đề, đường dẫn thuộc tính)]; filters = [(tham số GET, nhãn, choices)].
    default_sort: trường sắp xếp mặc định (ví dụ "lead_id"); None = giữ thứ tự nghiệp vụ của get_queryset().
    sortable: dict {đường dẫn thuộc tính: trường ORDER BY} để bổ sung/ghi đè cột sắp xếp được.
    """

    template_name = "core/skeleton_list.html"
    paginate_by = 10
    page_title = ""
    page_eyebrow = "Danh sách"
    page_description = ""
    module_code = ""
    columns: list = []
    filters: list = []
    detail_url_name = None
    detail_label = "Chi tiết"
    create_url_name = None
    create_label = "Thêm mới"
    create_allowed_roles = ()
    search_placeholder = "Tìm theo tên, mã hoặc thông tin liên quan..."
    extra_links: list = []
    default_sort = None
    priority_sort = ()
    sortable: dict = {}
    table_class = ""

    # ---- phân trang -------------------------------------------------------
    def get_paginate_by(self, queryset):
        try:
            size = int(self.request.GET.get("per_page", self.paginate_by))
        except (TypeError, ValueError):
            size = self.paginate_by
        return size if size in PAGE_SIZE_CHOICES else self.paginate_by

    # ---- sắp xếp ----------------------------------------------------------
    def sort_fields(self):
        model = getattr(self, "model", None) or self._model_for_sort
        fields = {}
        for index, (_label, attr) in enumerate(self.columns):
            order = self.sortable.get(attr) if attr in self.sortable else (
                _resolve_order_field(model, attr) if model is not None else None)
            if order:
                fields[str(index)] = order
        return fields

    def current_sort(self):
        key = self.request.GET.get("sort", "")
        direction = "desc" if self.request.GET.get("dir") == "desc" else "asc"
        return key, direction

    def paginate_queryset(self, queryset, page_size):
        self._model_for_sort = getattr(queryset, "model", None)
        key, direction = self.current_sort()
        fields = self.sort_fields()
        pk_name = queryset.model._meta.pk.name if hasattr(queryset, "model") else "pk"
        if key in fields:
            order = fields[key]
            queryset = queryset.order_by(*self.priority_sort, ("-" if direction == "desc" else "") + order,
                                         ("-" if direction == "desc" else "") + pk_name)
        elif self.default_sort:
            queryset = queryset.order_by(self.default_sort)
        return super().paginate_queryset(queryset, page_size)

    def apply_filters(self, qs):
        for param, _label, _choices in self.filters:
            value = self.request.GET.get(param)
            if value:
                qs = qs.filter(**{param: value})
        return qs

    def _query(self, **overrides):
        params = {k: v for k, v in self.request.GET.items() if v != ""}
        for k, v in overrides.items():
            if v is None:
                params.pop(k, None)
            else:
                params[k] = v
        return urlencode(params)

    def decorate_objects(self, objects):
        """Hook: bổ sung thuộc tính tính toán cho các bản ghi của trang hiện tại (chỉ 1 trang, không cả bảng)."""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        self.decorate_objects(ctx["object_list"])
        rows = []
        col_classes = [""] * len(self.columns)
        for obj in ctx["object_list"]:
            cells = []
            for i, (_label, attr) in enumerate(self.columns):
                value = obj
                for part in attr.split("."):
                    value = getattr(value, part, None) if value is not None else None
                    if callable(value):
                        value = value()
                if not col_classes[i]:
                    col_classes[i] = _column_class(attr, value)
                if attr.startswith("get_") and attr.endswith("_status_display") or attr == "get_priority_display":
                    field_name = attr[4:-8]
                    raw_value = getattr(obj, field_name, None)
                    cells.append(status_badge(raw_value, value) if raw_value not in (None, "") else "–")
                else:
                    cells.append(_format_cell(value, attr))
            rows.append({"obj": obj, "cells": cells})
        for row in rows:
            row["cells"] = list(zip(row["cells"], col_classes))
        key, direction = self.current_sort()
        sortable = self.sort_fields() if hasattr(self, "_model_for_sort") or getattr(self, "model", None) else {}
        headers = []
        for i, (label, _attr) in enumerate(self.columns):
            idx = str(i)
            active = key == idx
            next_dir = "desc" if active and direction == "asc" else "asc"
            headers.append({
                "label": label, "sortable": idx in sortable, "active": active, "dir": direction if active else "",
                "url": "?" + self._query(sort=idx, dir=next_dir, page=None), "css": col_classes[i],
            })
        per_page = self.get_paginate_by(None)
        ctx.update(
            page_title=self.page_title, page_description=self.page_description, page_eyebrow=self.page_eyebrow,
            module_code=self.module_code, table_class=self.table_class,
            headers=headers, rows=rows, col_classes=col_classes, detail_url_name=self.detail_url_name,
            detail_label=self.detail_label, search_placeholder=self.search_placeholder,
            filter_controls=[(p, l, c, self.request.GET.get(p, "")) for p, l, c in self.filters],
            create_url_name=self.create_url_name if (not self.create_allowed_roles or has_role(self.request.user, *self.create_allowed_roles)) else None,
            create_label=self.create_label,
            extra_links=[(n, l) for n, l, roles in self.extra_links if not roles or has_role(self.request.user, *roles)],
            per_page=per_page, page_size_choices=PAGE_SIZE_CHOICES,
            page_query=self._query(page=None),
            hidden_params=[(k, v) for k, v in self.request.GET.items()
                           if k in ("sort", "dir", "per_page") and v],
        )
        return ctx

