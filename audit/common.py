"""Hàm dùng chung cho audit. Chỉ ĐỌC 4 sheet gốc; không dùng warehouse.sql hay công thức trong workbook.

Workbook được sao ra audit/_tmp/wb.xlsx (bản sao) trước khi đọc, vì file gốc có thể đang bị Excel khóa.
"""
import math
import shutil
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / "audit" / "_tmp"
SRC = ROOT / "data" / "raw" / "DUA_Data_Challenge_01_User_Growth.xlsx"
WB = TMP / "wb.xlsx"
AS_OF = pd.Timestamp("2026-11-30")
START = pd.Timestamp("2026-10-01")


def workbook_copy() -> Path:
    TMP.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SRC, WB)
    return WB


def load_raw():
    """4 sheet gốc, đúng các cột nguồn. Ô trống = NULL; chữ 'NA' giữ nguyên."""
    wb = workbook_copy()
    kw = dict(keep_default_na=False, na_values=[""])
    users = pd.read_excel(wb, "users", usecols=["user_id", "registered_at", "acquisition_source",
                          "registration_device", "user_segment", "region", "experience_level"], **kw)
    att = pd.read_excel(wb, "daily_attendance", usecols=["user_id", "activity_date", "learning_minutes",
                        "lessons_completed", "exercises_completed", "activity_device", "main_topic"], **kw)
    acq = pd.read_excel(wb, "acquisition_daily", usecols=["date", "source", "device", "visit_sessions",
                        "signup_started_sessions"], **kw)
    ev = pd.read_excel(wb, "event_log", usecols=["event_date", "event_area", "description"], **kw)
    for df in (users, att, acq, ev):
        df.dropna(how="all", inplace=True)
    return users, att, acq, ev


def build_user_table(users, att):
    """Bảng 1 dòng/user, tự dựng bằng pandas."""
    u = users.copy()
    u["reg_date"] = u["registered_at"].dt.normalize()
    u["reg_month"] = u["reg_date"].dt.to_period("M").astype(str)
    u["segment"] = u["user_segment"].fillna("(Không khai báo)")
    u["experience"] = u["experience_level"].fillna("(Không khai báo)")
    a = att[["user_id", "activity_date"]].drop_duplicates()
    first = a.groupby("user_id")["activity_date"].min().rename("first_date")
    u = u.merge(first, on="user_id", how="left")
    # số ngày học theo độ lệch so với ngày học đầu
    m = a.merge(first.reset_index(), on="user_id")
    m["off"] = (m["activity_date"] - m["first_date"]).dt.days
    for lo, hi, name in [(1, 6, "d1_6"), (7, 13, "d7_13")]:
        c = m[(m.off >= lo) & (m.off <= hi)].groupby("user_id").size().rename(name)
        u = u.merge(c, on="user_id", how="left")
        u[name] = u[name].fillna(0).astype(int)
    u["days_to_first"] = (u["first_date"] - u["reg_date"]).dt.days
    return u


def flags(u, d7_max_lag=7, as_of=AS_OF, start=START):
    """3 cờ theo đề bài; NaN nếu chưa đủ điều kiện quan sát."""
    f = u.copy()
    elig7 = (f.reg_date >= start) & (f.reg_date <= as_of - pd.Timedelta(days=7))
    act = f.first_date.notna() & (f.days_to_first <= d7_max_lag)
    f["d7"] = np.where(elig7, act.astype(float), np.nan)
    e16 = f.first_date.notna() & (f.first_date <= as_of - pd.Timedelta(days=6))
    f["r16"] = np.where(e16, (f.d1_6 > 0).astype(float), np.nan)
    e713 = f.first_date.notna() & (f.first_date <= as_of - pd.Timedelta(days=13))
    f["r713"] = np.where(e713, (f.d7_13 > 0).astype(float), np.nan)
    return f


# ----------------------------------------------------------------------------- thống kê
def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def norm_sf2(z):  # p hai phía
    return math.erfc(abs(z) / math.sqrt(2))


def two_prop(k1, n1, k2, n2):
    """z-test hai tỷ lệ (gộp). Trả (diff = p1-p2, z, p)."""
    p1, p2 = k1 / n1, k2 / n2
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    z = (p1 - p2) / se if se else float("nan")
    return p1 - p2, z, norm_sf2(z)


def diff_ci(k1, n1, k2, n2, z=1.96):
    p1, p2 = k1 / n1, k2 / n2
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return (p1 - p2 - z * se, p1 - p2 + z * se)


def _gammainc_lower_reg(s, x):
    if x <= 0:
        return 0.0
    if x < s + 1:
        term = total = 1.0 / s
        a = s
        for _ in range(1000):
            a += 1
            term *= x / a
            total += term
            if abs(term) < abs(total) * 1e-14:
                break
        return total * math.exp(-x + s * math.log(x) - math.lgamma(s))
    # phân số liên tục
    b = x + 1 - s
    c = 1e300
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - s)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-14:
            break
    return 1 - math.exp(-x + s * math.log(x) - math.lgamma(s)) * h


def chi2_sf(x, df):
    return 1 - _gammainc_lower_reg(df / 2, x / 2) if x > 0 else 1.0


def logit_fit(X, y, iters=50, ridge=1e-8):
    """Hồi quy logistic bằng IRLS. Trả (beta, loglik)."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        eta = np.clip(X @ beta, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1])
        g = X.T @ (y - p)
        step = np.linalg.solve(H, g)
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    eta = np.clip(X @ beta, -30, 30)
    p = 1 / (1 + np.exp(-eta))
    ll = float(np.sum(y * np.log(p + 1e-300) + (1 - y) * np.log(1 - p + 1e-300)))
    cov = np.linalg.inv(H)
    return beta, ll, cov


def design(df, cols, interactions=()):
    """Ma trận thiết kế: hằng số + dummy (bỏ mức đầu tiên theo thứ tự chữ) + tích dummy cho interactions."""
    parts = [np.ones((len(df), 1))]
    names = ["const"]
    dummies = {}
    for c in cols:
        d = pd.get_dummies(df[c].astype(str), prefix=c, drop_first=True).astype(float)
        dummies[c] = d
        parts.append(d.values)
        names += list(d.columns)
    for a, b in interactions:
        for ca in dummies[a].columns:
            for cb in dummies[b].columns:
                parts.append((dummies[a][ca] * dummies[b][cb]).values[:, None])
                names.append(f"{ca}*{cb}")
    return np.hstack(parts), names


def holm(pvals):
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * pvals[i])
        adj[i] = min(1.0, running)
    return adj


def pct(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.{d}f}%"
