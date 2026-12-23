"""Đọc các sheet Excel và kiểm tra dữ liệu trước khi nạp."""
import io
import shutil
import tempfile
from pathlib import Path

import pandas as pd

from .config import TABLES, Table


def _read_bytes(path: Path) -> bytes:
    """Đọc được cả khi file đang mở trong Excel (lấy bản đã lưu gần nhất)."""
    try:
        return path.read_bytes()
    except PermissionError:
        # Excel khóa file với open() nhưng vẫn cho Windows sao chép (copy2, Python 3.12+).
        with tempfile.TemporaryDirectory() as tmp:
            try:
                return Path(shutil.copy2(path, tmp)).read_bytes()
            except PermissionError as exc:
                raise PermissionError(f"{path.name} đang bị khóa. Hãy đóng Excel rồi chạy lại.") from exc


def read_excel(path: Path) -> dict[str, pd.DataFrame]:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file Excel: {path}")
    with pd.ExcelFile(io.BytesIO(_read_bytes(path))) as book:
        missing = set(TABLES) - set(book.sheet_names)
        if missing:
            raise ValueError(f"File Excel thiếu sheet: {sorted(missing)}")
        # Chỉ ô trống mới là NULL; chữ như "NA" hay "None" được giữ nguyên.
        sheets = pd.read_excel(book, sheet_name=list(TABLES),
                               keep_default_na=False, na_values=[""])

    frames = {name: _clean(name, sheets[name], table) for name, table in TABLES.items()}
    _validate(frames)
    return frames


def _clean(name: str, df: pd.DataFrame, table: Table) -> pd.DataFrame:
    missing = [c for c in table.columns if c not in df.columns]
    if missing:
        raise ValueError(f"Sheet {name} thiếu cột: {missing}")
    df = df[list(table.columns)].dropna(how="all").copy()

    for col in table.columns:
        try:
            if col in table.integers:
                df[col] = pd.to_numeric(df[col]).astype("Int64")
            elif col in table.dates or col in table.datetimes:
                df[col] = pd.to_datetime(df[col])
                if col in table.dates and (df[col].dropna() != df[col].dropna().dt.normalize()).any():
                    raise ValueError("cột ngày có chứa giờ")
            else:
                df[col] = df[col].astype("string").str.strip().replace("", pd.NA)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Sheet {name}, cột {col}: sai kiểu dữ liệu ({exc})") from exc
    return df


def _validate(frames: dict[str, pd.DataFrame]) -> None:
    """Gom mọi lỗi rồi báo một lần. Miền giá trị do CHECK trong schema.sql đảm nhận."""
    errors = []
    for name, table in TABLES.items():
        df = frames[name]
        if df.empty:
            errors.append(f"{name}: không có dữ liệu")
        for col in table.columns:
            if col not in table.nullable and (n := int(df[col].isna().sum())):
                errors.append(f"{name}.{col}: {n} ô trống ở cột bắt buộc")
        if n := int(df.duplicated(list(table.key)).sum()):
            errors.append(f"{name}: {n} dòng trùng khóa {table.key}")

    orphans = ~frames["daily_attendance"]["user_id"].isin(frames["users"]["user_id"])
    if n := int(orphans.sum()):
        errors.append(f"daily_attendance: {n} dòng có user_id không tồn tại trong users")
    if errors:
        raise ValueError("Dữ liệu không hợp lệ:\n  - " + "\n  - ".join(errors))
