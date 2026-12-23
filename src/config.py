"""Đường dẫn, mô tả các bảng và cấu hình kết nối."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCEL_FILE = ROOT / "data" / "raw" / "DUA_Data_Challenge_01_User_Growth.xlsx"
SCHEMA_FILE = ROOT / "sql" / "schema.sql"
DB_SCHEMA = "dua_growth"


@dataclass(frozen=True)
class Table:
    """Một sheet Excel, đồng thời là một bảng PostgreSQL cùng tên."""
    key: tuple[str, ...]
    columns: tuple[str, ...]
    dates: tuple[str, ...] = ()
    datetimes: tuple[str, ...] = ()
    integers: tuple[str, ...] = ()
    nullable: tuple[str, ...] = ()


# Thứ tự quan trọng: users phải nạp trước daily_attendance (khóa ngoại).
TABLES = {
    "users": Table(
        key=("user_id",),
        columns=("user_id", "registered_at", "acquisition_source", "registration_device",
                 "user_segment", "region", "experience_level"),
        datetimes=("registered_at",),
        nullable=("user_segment", "region", "experience_level"),
    ),
    "daily_attendance": Table(
        key=("user_id", "activity_date"),
        columns=("user_id", "activity_date", "learning_minutes", "lessons_completed",
                 "exercises_completed", "activity_device", "main_topic"),
        dates=("activity_date",),
        integers=("learning_minutes", "lessons_completed", "exercises_completed"),
    ),
    "acquisition_daily": Table(
        key=("date", "source", "device"),
        columns=("date", "source", "device", "visit_sessions", "signup_started_sessions"),
        dates=("date",),
        integers=("visit_sessions", "signup_started_sessions"),
    ),
    "event_log": Table(
        key=("event_date",),
        columns=("event_date", "event_area", "description"),
        dates=("event_date",),
    ),
}


def db_params() -> dict:
    """Đọc .env; biến môi trường có sẵn được ưu tiên hơn."""
    env_file = ROOT / ".env"
    values = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and not name.lstrip().startswith("#"):
                values[name.strip()] = value.strip().strip("\"'")
    values.update({k: v for k, v in os.environ.items() if k.startswith("PG")})

    if not values.get("PGPASSWORD"):
        raise ValueError("Chưa có PGPASSWORD. Sao chép .env.example thành .env rồi điền mật khẩu.")
    return {
        "host": values.get("PGHOST", "localhost"),
        "port": values.get("PGPORT", "5432"),
        "dbname": values.get("PGDATABASE", "dua_challenge"),
        "user": values.get("PGUSER", "postgres"),
        "password": values["PGPASSWORD"],
    }
