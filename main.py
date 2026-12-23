"""Chuyển dữ liệu DUA Data Challenge #01 từ Excel sang PostgreSQL."""
import argparse
import sys
from pathlib import Path

import psycopg2

from src.config import EXCEL_FILE, db_params
from src.extract import read_excel
from src.load import create_database, load


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=EXCEL_FILE, help="đường dẫn file Excel")
    parser.add_argument("--check", action="store_true", help="chỉ đọc và kiểm tra Excel, không kết nối database")
    parser.add_argument("--create-db", action="store_true", help="tạo database nếu chưa có")
    args = parser.parse_args()

    try:
        print(f"Đọc {args.file.name}")
        frames = read_excel(args.file)
        if args.check:
            for name, df in frames.items():
                print(f"  {name:<18} {len(df):>7,} dòng hợp lệ")
            return 0

        params = db_params()
        if args.create_db and create_database(params):
            print(f"Đã tạo database {params['dbname']}")
        for name, count in load(frames, params).items():
            print(f"  {name:<18} {count:>7,} dòng đã nạp")
        print(f"Hoàn tất: {params['dbname']} tại {params['host']}:{params['port']}")
        return 0
    except (ValueError, OSError, RuntimeError, psycopg2.Error) as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
