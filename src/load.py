"""Đẩy dữ liệu vào PostgreSQL."""
import io

import pandas as pd
import psycopg2
from psycopg2 import sql

from .config import DB_SCHEMA, SCHEMA_FILE, TABLES


def create_database(params: dict) -> bool:
    """Tạo database nếu chưa có. Trả về True nếu vừa tạo mới."""
    conn = psycopg2.connect(**{**params, "dbname": "postgres"})
    try:
        conn.autocommit = True  # CREATE DATABASE không chạy được trong transaction
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (params["dbname"],))
            if cur.fetchone():
                return False
            cur.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0")
                        .format(sql.Identifier(params["dbname"])))
            return True
    finally:
        conn.close()


def load(frames: dict[str, pd.DataFrame], params: dict) -> dict[str, int]:
    """Thay toàn bộ dữ liệu trong MỘT transaction: có lỗi thì dữ liệu cũ giữ nguyên."""
    conn = psycopg2.connect(**params)
    try:
        conn.set_client_encoding("UTF8")
        with conn, conn.cursor() as cur:
            cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
            cur.execute(sql.SQL("TRUNCATE {}").format(
                sql.SQL(", ").join(sql.Identifier(DB_SCHEMA, name) for name in TABLES)))
            return {name: _copy(cur, name, frames[name]) for name in TABLES}
    finally:
        conn.close()


def _copy(cur, name: str, df: pd.DataFrame) -> int:
    buffer = io.StringIO()
    df.to_csv(buffer, index=False, header=False)
    buffer.seek(0)
    table = sql.Identifier(DB_SCHEMA, name)
    columns = sql.SQL(", ").join(map(sql.Identifier, df.columns))
    cur.copy_expert(sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT csv)").format(table, columns), buffer)

    cur.execute(sql.SQL("SELECT count(*) FROM {}").format(table))
    count = cur.fetchone()[0]
    if count != len(df):
        raise RuntimeError(f"{name}: Excel có {len(df)} dòng nhưng database có {count}")
    return count
