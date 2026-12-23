"""Dựng data warehouse DuckDB (stg -> core -> mart) từ file Excel DUA Data Challenge #01.

Chạy (từ thư mục gốc dự án):  python src/build_dwh.py DUA_Data_Challenge_01_User_Growth.xlsx
Kết quả: dua_edu.duckdb ở thư mục gốc dự án. Thoát mã 1 nếu có kiểm tra không đạt, mã 2 nếu lỗi khác.
Nếu mọi kiểm tra đạt, xuất các bảng mart ra powerbi/data/*.parquet cho Power BI (--no-export để bỏ qua).
Không sửa file Excel; chỉ xóa và tạo lại dua_edu.duckdb (và file .wal của nó).
"""
import argparse
import io
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

import duckdb
import pandas as pd

# openpyxl cảnh báo về định dạng có điều kiện của sheet phụ; không ảnh hưởng 4 sheet nguồn.
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

ROOT = Path(__file__).resolve().parent.parent   # thư mục gốc dự án (cha của src/)
DB_FILE = ROOT / "dua_edu.duckdb"
SQL_FILE = ROOT / "sql" / "warehouse.sql"
EXPORT_DIR = ROOT / "powerbi" / "data"   # Power BI đọc Parquet từ đây

# Chỉ lấy đúng các cột này; các cột công thức phụ trong Excel bị bỏ.
SOURCES = {
    "users": ["user_id", "registered_at", "acquisition_source", "registration_device",
              "user_segment", "region", "experience_level"],
    "daily_attendance": ["user_id", "activity_date", "learning_minutes", "lessons_completed",
                         "exercises_completed", "activity_device", "main_topic"],
    "acquisition_daily": ["date", "source", "device", "visit_sessions", "signup_started_sessions"],
    "event_log": ["event_date", "event_area", "description"],
}
# Bảng/view xuất cho Power BI: tên file = tên bảng, ORDER BY để file ổn định giữa các lần build.
EXPORTS = {
    "kpi_monthly": "mart.kpi_monthly ORDER BY month",
    "daily_trend": "mart.daily_trend ORDER BY date",
    "quality": "mart.quality ORDER BY reg_month, source, device, segment, experience, region",
    "first_week_behaviour": "mart.first_week_behaviour ORDER BY first_week_days",
    "learner_mix": "mart.learner_mix",
    "signup_funnel_daily": "mart.signup_funnel_daily ORDER BY date, device",
    "dim_date": "mart.dim_date ORDER BY date_key",
    "cohort_daily": "mart.cohort_daily ORDER BY reg_date, source, device",
    "acquisition_source_daily": "mart.acquisition_source_daily ORDER BY date, source, device",
    "first_learning_daily": "mart.first_learning_daily ORDER BY first_date, reg_month",
    "learning_frequency": "mart.learning_frequency ORDER BY month, bucket_order",
    "d7_incident": "mart.d7_incident ORDER BY label_order",
    "d7_spread": "mart.d7_spread ORDER BY spread_points DESC",
    "start_delay": "mart.start_delay ORDER BY source, device, delay_days",
    "first_topic": "mart.first_topic ORDER BY experience, topic_order",
    "month_retention": "mart.month_retention ORDER BY source",
}
TOLERANCE = 0.05  # điểm phần trăm, sai số làm tròn


def find_excel(arg: str) -> Path:
    """Thử đường dẫn như đã gõ, rồi thư mục gốc dự án, rồi data/raw/."""
    p = Path(arg)
    for cand in (p, ROOT / p.name, ROOT / "data" / "raw" / p.name):
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"Không tìm thấy file Excel: {arg}")


def read_bytes(path: Path) -> bytes:
    """Chỉ đọc. Nếu Excel đang khóa file thì đọc bản sao tạm của bản đã lưu."""
    try:
        return path.read_bytes()
    except PermissionError:
        with tempfile.TemporaryDirectory() as tmp:
            return Path(shutil.copy2(path, tmp)).read_bytes()


def read_sources(path: Path) -> dict[str, pd.DataFrame]:
    book = pd.ExcelFile(io.BytesIO(read_bytes(path)))
    frames = {}
    for sheet, cols in SOURCES.items():
        if sheet not in book.sheet_names:
            raise ValueError(f"File Excel thiếu sheet: {sheet}")
        # usecols theo tên -> bỏ cột công thức phụ. Chỉ ô trống mới là NULL ("NA" giữ nguyên chữ).
        df = pd.read_excel(book, sheet_name=sheet, usecols=cols, keep_default_na=False, na_values=[""])
        df = df[cols].dropna(how="all")
        for c in df.select_dtypes(include=["object", "string"]).columns:
            df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
        frames[sheet] = df
    return frames


def build(con: duckdb.DuckDBPyConnection, frames: dict[str, pd.DataFrame]) -> None:
    for name, df in frames.items():
        con.register(f"src_{name}", df)
    con.execute(SQL_FILE.read_text(encoding="utf-8"))
    for name in frames:
        con.unregister(f"src_{name}")


# ----------------------------------------------------------------------------- kiểm tra
def scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def run_checks(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, str, bool]]:
    results = []

    def eq(name, actual, expected):
        results.append((name, str(expected), str(actual), actual == expected))

    def pct(name, actual, expected):
        shown = "NULL" if actual is None else f"{actual * 100:.2f}%"
        ok = actual is not None and abs(actual * 100 - expected) <= TOLERANCE + 1e-9
        results.append((name, f"{expected}% ±{TOLERANCE}", shown, ok))

    # Số dòng
    for name, table, expected in [
        ("Số dòng users", "stg.users", 3887),
        ("Số dòng learning", "stg.daily_attendance", 10938),
        ("Số dòng acquisition", "stg.acquisition_daily", 1098),
        ("Số dòng event", "stg.event_log", 14),
    ]:
        eq(name, scalar(con, f"SELECT COUNT(*) FROM {table}"), expected)

    # Toàn vẹn
    eq("Dòng học trước ngày đăng ký", scalar(con, """
        SELECT COUNT(*) FROM core.fact_learning_day f
        JOIN core.dim_user u USING (user_id) WHERE f.activity_date < u.reg_date"""), 0)

    # kpi_monthly
    kpi = {r[0].strftime("%Y-%m"): r for r in con.execute(
        "SELECT month, signups, d7_rate, learners, r1_6_rate FROM mart.kpi_monthly").fetchall()}
    eq("Đăng ký T10", kpi["2026-10"][1], 1384)
    eq("Đăng ký T11", kpi["2026-11"][1], 1995)
    eq("MAU T11", kpi["2026-11"][3], 1923)
    pct("D7 T10", kpi["2026-10"][2], 56.9)
    pct("D7 T11", kpi["2026-11"][2], 51.7)
    pct("Quay lại D1-6 T10", kpi["2026-10"][4], 73.2)
    pct("Quay lại D1-6 T11", kpi["2026-11"][4], 67.6)

    # learner_mix, daily_trend, funnel
    eq("Tổng learner_mix T11", scalar(con, "SELECT SUM(learners) FROM mart.learner_mix WHERE month = DATE '2026-11-01'"), 1923)
    eq("daily_trend số dòng", scalar(con, "SELECT COUNT(*) FROM mart.daily_trend"), 91)
    eq("Tổng signups signup_funnel_daily", scalar(con, "SELECT SUM(signups) FROM mart.signup_funnel_daily"), 3379)

    # bảng cho dashboard: tổng phải khớp kpi_monthly
    for m, tag in (("2026-10-01", "T10"), ("2026-11-01", "T11")):
        got = con.execute(f"""SELECT SUM(users), SUM(d7_eligible), SUM(d7_activated), SUM(r1_6_eligible),
            SUM(r1_6_returned), SUM(r7_13_eligible), SUM(r7_13_returned) FROM mart.cohort_daily
            WHERE date_trunc('month', reg_date) = DATE '{m}'""").fetchone()
        want = con.execute(f"""SELECT signups, d7_eligible, d7_activated, r1_6_eligible, r1_6_returned,
            r7_13_eligible, r7_13_returned FROM mart.kpi_monthly WHERE month = DATE '{m}'""").fetchone()
        eq(f"cohort_daily khớp kpi_monthly {tag}", tuple(map(int, got)), tuple(map(int, want)))
        eq(f"learning_frequency khớp người học {tag}",
           scalar(con, f"SELECT SUM(learners) FROM mart.learning_frequency WHERE month = DATE '{m}'"),
           scalar(con, f"SELECT learners FROM mart.kpi_monthly WHERE month = DATE '{m}'"))
    eq("acquisition_source_daily khớp phễu", con.execute(
        "SELECT SUM(visits), SUM(started), SUM(signups) FROM mart.acquisition_source_daily").fetchone(),
       con.execute("SELECT SUM(visits), SUM(started), SUM(signups) FROM mart.signup_funnel_daily").fetchone())

    # bảng bổ sung (mục 5 trong warehouse.sql): tổng phải khớp bảng chính
    d7 = tuple(map(int, con.execute("SELECT SUM(d7_eligible), SUM(d7_activated) FROM mart.kpi_monthly").fetchone()))
    eq("d7_incident khớp kpi_monthly", tuple(map(int, con.execute(
        "SELECT SUM(d7_eligible), SUM(d7_activated) FROM mart.d7_incident").fetchone())), d7)
    eq("start_delay khớp kpi_monthly", tuple(map(int, con.execute(
        "SELECT SUM(users), SUM(users) FILTER (WHERE delay_days >= 0) FROM mart.start_delay").fetchone())), d7)
    eq("first_topic khớp số người từng học", scalar(con, "SELECT SUM(learners) FROM mart.first_topic"),
       scalar(con, "SELECT COUNT(DISTINCT user_id) FROM stg.daily_attendance"))
    eq("month_retention khớp learner_mix", tuple(map(int, con.execute(
        "SELECT SUM(learners_t10), SUM(still_t11) FROM mart.month_retention").fetchone())),
       (scalar(con, "SELECT learners FROM mart.kpi_monthly WHERE month = DATE '2026-10-01'"),
        scalar(con, """SELECT learners FROM mart.learner_mix
            WHERE month = DATE '2026-11-01' AND learner_type = 'Học tiếp từ tháng trước'""")))

    # first_week_behaviour
    fw = dict(con.execute("SELECT first_week_days, r7_13_rate FROM mart.first_week_behaviour").fetchall())
    pct("first_week nhóm 0", fw.get(0), 38.0)
    pct("first_week nhóm 4", fw.get(4), 83.5)
    return results


def export_parquet(con: duckdb.DuckDBPyConnection) -> None:
    """Ghi đè các file .parquet của chính script; không xóa file nào khác."""
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    for name, source in EXPORTS.items():
        target = (EXPORT_DIR / f"{name}.parquet").as_posix()
        con.execute(f"COPY (SELECT * FROM {source}) TO '{target}' (FORMAT parquet, COMPRESSION zstd)")
    print(f"\nĐã xuất {len(EXPORTS)} file Parquet -> {EXPORT_DIR}")


def print_report(con, results) -> None:
    w = max(len(r[0]) for r in results)
    print("\nKIỂM TRA")
    for name, expected, actual, ok in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<{w}}  kỳ vọng {expected:<14} thực tế {actual}")
    print("\nmart.kpi_monthly")
    print(con.execute("SELECT * FROM mart.kpi_monthly ORDER BY month").df().to_string(index=False))
    print("\nmart.first_week_behaviour")
    print(con.execute("SELECT * FROM mart.first_week_behaviour ORDER BY 1").df().to_string(index=False))
    print("\nmart.learner_mix")
    print(con.execute("SELECT * FROM mart.learner_mix").df().to_string(index=False))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("excel", help="đường dẫn file Excel nguồn")
    ap.add_argument("--no-export", action="store_true", help="không xuất Parquet cho Power BI")
    args = ap.parse_args()

    excel = find_excel(args.excel)
    print(f"Nguồn : {excel}")
    frames = read_sources(excel)
    for name, df in frames.items():
        print(f"  {name:<18} {len(df):>7,} dòng")

    for f in (DB_FILE, DB_FILE.with_name(DB_FILE.name + ".wal")):
        f.unlink(missing_ok=True)

    con = duckdb.connect(str(DB_FILE))
    try:
        build(con, frames)
        results = run_checks(con)
        print_report(con, results)
        if all(r[3] for r in results) and not args.no_export:  # chỉ xuất khi mọi kiểm tra đạt
            export_parquet(con)
    finally:
        con.close()

    failed = [r for r in results if not r[3]]
    print(f"\nĐích  : {DB_FILE}")
    print(f"KẾT QUẢ: {'PASS' if not failed else 'FAIL'}  ({len(results) - len(failed)}/{len(results)} kiểm tra đạt)")
    return 1 if failed else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except Exception as exc:  # lỗi đọc file/SQL cũng phải ra mã khác 0
        print(f"LỖI: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(2)
