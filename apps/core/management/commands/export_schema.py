"""
Sinh tài liệu database trực tiếp từ Django Models để bảo đảm tài liệu luôn khớp code:

    python manage.py export_schema

Tạo/cập nhật:
- docs/ERD/data_dictionary.md   – Data Dictionary (bảng, cột, kiểu, NULL, khóa, ý nghĩa)
- docs/ERD/erd.mmd              – ERD dạng Mermaid
- database/schema.sql           – DDL SQLite thực tế sau migration
- database/constraints.md       – Danh sách PK/FK/UNIQUE/CHECK
"""
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection, models

STORE = {
    "crm": "D1", "students": "D2", "training": "D3", "learning": "D4",
    "feedback": "D5", "pronunciation": "D6", "care": "D7", "accounts": "Dữ liệu nền",
}
APP_ORDER = ["crm", "students", "training", "learning", "feedback", "pronunciation", "care", "accounts"]
SKIP_FIELDS = {"groups", "user_permissions", "last_login", "is_superuser", "is_staff"}


def _type(field, conn):
    if isinstance(field, models.CompositePrimaryKey):
        return "COMPOSITE PK"
    if field.is_relation:
        return "bigint"
    t = field.db_type(conn) or ""
    return t.split(" ")[0]


def _models():
    for label in APP_ORDER:
        for m in apps.get_app_config(label).get_models():
            yield label, m


def _fields(model):
    for f in model._meta.get_fields():
        if f.auto_created and not f.concrete:
            continue
        if not getattr(f, "concrete", False) and not isinstance(f, models.CompositePrimaryKey):
            continue
        if f.name in SKIP_FIELDS or f.many_to_many:
            continue
        if isinstance(f, models.CompositePrimaryKey):
            continue
        yield f


class Command(BaseCommand):
    help = "Xuất Data Dictionary, ERD Mermaid và DDL SQLite từ Models."

    def handle(self, *args, **opts):
        base = Path(settings.BASE_DIR)
        (base / "docs/ERD").mkdir(parents=True, exist_ok=True)
        (base / "database").mkdir(parents=True, exist_ok=True)
        self._data_dictionary(base / "docs/ERD/data_dictionary.md")
        self._mermaid(base / "docs/ERD/erd.mmd")
        self._ddl(base / "database/schema.sql")
        self._constraints(base / "database/constraints.md")
        self.stdout.write(self.style.SUCCESS("Đã xuất data_dictionary.md, erd.mmd, schema.sql, constraints.md"))

    # ------------------------------------------------------------------
    def _key(self, model, f):
        keys = []
        pk = model._meta.pk
        if isinstance(pk, models.CompositePrimaryKey):
            if f.name in pk.field_names:
                keys.append("PK")
        elif f.primary_key:
            keys.append("PK")
        if f.is_relation:
            keys.append(f"FK → {f.related_model._meta.db_table.upper()}.{f.related_model._meta.pk.column}")
        if f.unique and not f.primary_key:
            keys.append("UQ")
        return ", ".join(keys)

    def _data_dictionary(self, path):
        out = ["# Data Dictionary – Phát Âm Hay CRM", "",
               "> Tự sinh từ Django Models bằng `python manage.py export_schema` – không sửa tay.",
               "> NN = NOT NULL; NULL = cho phép rỗng; PK/FK/UQ = khóa chính/khóa ngoại/duy nhất.", ""]
        n = 0
        for label, m in _models():
            n += 1
            meta = m._meta
            doc = (m.__doc__ or "").strip().splitlines()[0]
            out += [f"## {n}. {meta.db_table.upper()} ({STORE[label]}) – {meta.verbose_name}", "",
                    f"_{doc}_  ·  Model Django: `apps.{label}.models.{m.__name__}`", "",
                    "| Cột (DB) | Kiểu SQLite | NULL | Khóa | Mặc định | Giá trị cho phép | Ý nghĩa |",
                    "|---|---|---|---|---|---|---|"]
            for f in _fields(m):
                default = ""
                if f.has_default():
                    d = f.default
                    default = "now()" if callable(d) else str(d)
                if getattr(f, "auto_now", False) or getattr(f, "auto_now_add", False):
                    default = "now() (tự động)"
                choices = ", ".join(str(c[0]) for c in f.choices) if f.choices else ""
                meaning = f.verbose_name
                if f.primary_key:
                    meaning = f"Mã {meta.verbose_name.lower()} (khóa chính, tự tăng)"
                out.append(
                    f"| `{f.column}` | {_type(f, connection)} | {'NULL' if f.null else 'NN'} | "
                    f"{self._key(m, f)} | {default} | {choices} | {meaning} |"
                )
            if isinstance(meta.pk, models.CompositePrimaryKey):
                out.append(f"\n**Khóa chính ghép:** PK({', '.join(meta.pk.columns)})")
            cons = [c.name for c in meta.constraints]
            if cons:
                out.append("\n**Ràng buộc:** " + ", ".join(f"`{c}`" for c in cons))
            out.append("")
        path.write_text("\n".join(out), encoding="utf-8")

    def _mermaid(self, path):
        # "CLASS" là từ khóa của Mermaid → dùng mã định danh CLASS_TBL và hiển thị nhãn "CLASS"
        def ent(table):
            return "CLASS_TBL" if table == "CLASS" else table

        lines = ["erDiagram"]
        rels = []
        for label, m in _models():
            t = m._meta.db_table.upper()
            lines.append(f'    {ent(t)}["{t}"] {{' if ent(t) != t else f"    {t} {{")
            for f in _fields(m):
                key = []
                if "PK" in self._key(m, f).split(", "):
                    key.append("PK")
                if f.is_relation:
                    key.append("FK")
                if f.unique and not f.primary_key:
                    key.append("UK")
                ktxt = (" " + ",".join(key)) if key else ""
                lines.append(f"        {_type(f, connection).replace('(', '_').replace(')', '')} {f.column}{ktxt}")
                if f.is_relation:
                    parent = f.related_model._meta.db_table.upper()
                    if f.one_to_one:
                        card = "|o--o|" if f.null else "||--o|"
                    else:
                        card = "|o--o{" if f.null else "||--o{"
                    rels.append(f'    {ent(parent)} {card} {ent(t)} : "{f.column}"')
            lines.append("    }")
        path.write_text("\n".join(lines + rels) + "\n", encoding="utf-8")

    def _ddl(self, path):
        with connection.cursor() as cur:
            cur.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' "
                        "ORDER BY type DESC, name")
            rows = cur.fetchall()
        body = ["-- DDL SQLite thực tế sau khi chạy `python manage.py migrate`",
                "-- Tự sinh bằng `python manage.py export_schema`", ""]
        body += [f"{sql};\n" for _name, sql in rows]
        path.write_text("\n".join(body), encoding="utf-8")

    def _constraints(self, path):
        out = ["# Danh sách PK / FK / UNIQUE / CHECK (đọc từ SQLite sau migration)", "",
               "| Bảng | Loại | Tên ràng buộc | Cột | Tham chiếu / Điều kiện |", "|---|---|---|---|---|"]
        with connection.cursor() as cur:
            for label, m in _models():
                table = m._meta.db_table
                cons = connection.introspection.get_constraints(cur, table)
                for name, c in sorted(cons.items(), key=lambda kv: (not kv[1]["primary_key"], kv[0])):
                    cols = ", ".join(c["columns"] or [])
                    if c["primary_key"]:
                        out.append(f"| {table} | PK | {name} | {cols} | |")
                    elif c["foreign_key"]:
                        rt, rc = c["foreign_key"]
                        out.append(f"| {table} | FK | {name} | {cols} | {rt}.{rc} |")
                    elif c["unique"] and not c["index"]:
                        out.append(f"| {table} | UNIQUE | {name} | {cols} | |")
                    elif c["unique"] and c["index"]:
                        out.append(f"| {table} | UNIQUE INDEX | {name} | {cols} | |")
                    elif c["check"]:
                        out.append(f"| {table} | CHECK | {name} | {cols} | xem schema.sql |")
                for con in m._meta.constraints:
                    if isinstance(con, models.UniqueConstraint) and con.condition is not None:
                        out.append(f"| {table} | PARTIAL UNIQUE | {con.name} | {', '.join(con.fields)} | WHERE {con.condition} |")
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
