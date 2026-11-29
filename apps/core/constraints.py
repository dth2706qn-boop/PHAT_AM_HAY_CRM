"""Tiện ích tạo ràng buộc dữ liệu dùng chung cho các model."""
from django.db import models


def choices_check(field_name: str, choices, table: str) -> models.CheckConstraint:
    """Tạo CHECK bảo đảm giá trị trạng thái thuộc tập được hệ thống định nghĩa.

    Ví dụ: CHECK (lead_status IN ('NEW', 'CONSULTING', ...)).
    """
    values = [value for value, _label in choices]
    return models.CheckConstraint(
        condition=models.Q(**{f"{field_name}__in": values}),
        name=f"ck_{table}_{field_name}_valid",
    )
