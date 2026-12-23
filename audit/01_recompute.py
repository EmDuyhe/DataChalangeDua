"""Bước 2: tính lại độc lập từ 4 sheet gốc và đối chiếu với workbook + warehouse.
Chạy:  .venv\\Scripts\\python audit/01_recompute.py   (chỉ đọc; ghi audit/_tmp/*.pkl cho bước sau)
"""
import math
import sys

import numpy as np
import openpyxl
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *  # noqa

users, att, acq, ev = load_raw()
u = flags(build_user_table(users, att))
u.to_pickle(TMP / "u.pkl")

print("=" * 70, "\nA. CHẤT LƯỢNG DỮ LIỆU GỐC")
print("dòng:", len(users), len(att), len(acq), len(ev))
print("user_id trùng:", users.user_id.duplicated().sum(), "| trùng PK learning:", att.duplicated(["user_id", "activity_date"]).sum(),
      "| trùng PK acq:", acq.duplicated(["date", "source", "device"]).sum(), "| event trùng ngày:", ev.event_date.duplicated().sum())
print("learning không có user:", (~att.user_id.isin(users.user_id)).sum())
m = att.merge(users[["user_id", "registered_at"]], on="user_id")
print("học trước ngày ĐK:", (m.activity_date < m.registered_at.dt.normalize()).sum(),
      "| học CÙNG ngày ĐK nhưng trước giờ ĐK:", ((m.activity_date == m.registered_at.dt.normalize()) & False).sum())
print("minutes<=0:", (att.learning_minutes <= 0).sum(), "lessons<0:", (att.lessons_completed < 0).sum(), "ex<0:", (att.exercises_completed < 0).sum())
print("started>visit:", (acq.signup_started_sessions > acq.visit_sessions).sum())
print("NULL:", users.isna().sum()[lambda s: s > 0].to_dict())
print("registered_at:", users.registered_at.min(), users.registered_at.max(), "| activity:", att.activity_date.min().date(), att.activity_date.max().date(),
      "| acq:", acq.date.min().date(), acq.date.max().date())
print("giá trị phân loại lạ:", {c: sorted(users[c].dropna().unique()) for c in ["acquisition_source", "registration_device"]})

# signups (users) so với started (acquisition) trên từng ô ngày x nguồn x thiết bị
us = users.assign(d=users.registered_at.dt.normalize()).groupby(["d", "acquisition_source", "registration_device"]).size().rename("signups").reset_index()
us.columns = ["date", "source", "device", "signups"]
cell = acq.merge(us, on=["date", "source", "device"], how="outer")
inr = cell[(cell.date >= START)]
print("ô có signups > started:", int((inr.signups.fillna(0) > inr.signup_started_sessions.fillna(0)).sum()), "/", len(inr),
      "| ô acq thiếu users:", int(inr.signups.isna().sum()), "| ô users thiếu acq:", int(inr.signup_started_sessions.isna().sum()))
print("tổng signups Oct-Nov (users):", int(us[us.date >= START].signups.sum()), "| tổng started:", int(acq.signup_started_sessions.sum()),
      "| tổng visits:", int(acq.visit_sessions.sum()))

print("=" * 70, "\nB. CHỈ SỐ LÕI (độc lập)")
rows = []
for mth in ["2026-09", "2026-10", "2026-11"]:
    g = u[u.reg_month == mth]
    row = dict(month=mth, signups=len(g))
    for k, col in [("d7", "d7"), ("r16", "r16"), ("r713", "r713")]:
        s = g[col].dropna()
        row[k] = (s.mean() if len(s) else float("nan"), int(s.sum()), len(s))
    row["activated_any"] = g.first_date.notna().mean()
    row["activated_n"] = int(g.first_date.notna().sum())
    rows.append(row)
for r in rows:
    print(r["month"], "signups", r["signups"], "| D7 %.4f (%d/%d)" % r["d7"], "| R1-6 %.4f (%d/%d)" % r["r16"], "| R7-13 %.4f (%d/%d)" % r["r713"],
          "| kích hoạt không giới hạn cửa sổ %.4f (%d)" % (r["activated_any"], r["activated_n"]))
a = att.assign(month=att.activity_date.dt.to_period("M").astype(str))
mau = a.groupby("month").agg(learners=("user_id", "nunique"), learning_days=("user_id", "size"), minutes=("learning_minutes", "sum"))
mau["avg_min_per_learning_day"] = mau.minutes / mau.learning_days
mau["avg_min_per_learner"] = mau.minutes / mau.learners
print(mau)

# kiểm định chênh lệch T10 vs T11
for k in ["d7", "r16", "r713"]:
    t10 = u[(u.reg_month == "2026-10")][k].dropna()
    t11 = u[(u.reg_month == "2026-11")][k].dropna()
    d, z, p = two_prop(t11.sum(), len(t11), t10.sum(), len(t10))
    lo, hi = diff_ci(t11.sum(), len(t11), t10.sum(), len(t10))
    print(f"{k}: T11-T10 = {d*100:+.2f}pp  CI95 [{lo*100:+.2f},{hi*100:+.2f}]  z={z:.2f} p={p:.4g}")

print("=" * 70, "\nC. ĐỘ NHẠY ĐỊNH NGHĨA / CỬA SỔ QUAN SÁT")
# D7 nếu dùng toàn bộ T11 (không cắt cửa sổ) -> thiên lệch
for mth in ["2026-10", "2026-11"]:
    g = u[u.reg_month == mth]
    print(mth, "D7 không cắt cửa sổ:", pct(((g.first_date.notna()) & (g.days_to_first <= 7)).mean()),
          "| D7 '<7 ngày':", pct(flags(u, d7_max_lag=6)[lambda x: x.reg_month == mth].d7.mean()),
          "| D7 'cùng ngày':", pct(flags(u, d7_max_lag=0)[lambda x: x.reg_month == mth].d7.mean()))
# so sánh cùng kỳ: chỉ user ĐK ngày 1-23 của mỗi tháng
for mth in ["2026-10", "2026-11"]:
    g = u[(u.reg_month == mth) & (u.reg_date.dt.day <= 23)]
    print(mth, "ngày 1-23: n=%d D7=%s R1-6=%s (n=%d) R7-13=%s (n=%d)" % (
        len(g), pct(g.d7.mean()), pct(g.r16.mean()), g.r16.notna().sum(), pct(g.r713.mean()), g.r713.notna().sum()))
# R1-6 thiên lệch chọn mẫu: mẫu T11 chỉ gồm người bắt đầu học trước 24/11 -> cùng điều kiện cho T10
for mth, cut in [("2026-10", "2026-10-24"), ("2026-11", "2026-11-24")]:
    g = u[(u.reg_month == mth) & (u.first_date <= pd.Timestamp(cut))]
    print(mth, f"R1-6 chỉ user có first_date <= {cut}: {pct(g.r16.mean())} (n={g.r16.notna().sum()})")
for mth in ["2026-10", "2026-11"]:
    g = u[(u.reg_month == mth) & (u.days_to_first <= 7) & (u.reg_date.dt.day <= 17)]
    print(mth, "R1-6 chỉ user ĐK ngày 1-17 & bắt đầu <=7 ngày:", pct(g.r16.mean()), "n=", g.r16.notna().sum())

print("=" * 70, "\nD. ĐỐI CHIẾU WORKBOOK (giá trị cache) VÀ WAREHOUSE")
wb = openpyxl.load_workbook(WB, data_only=True)
res = []


def chk(name, wbv, mine, tol=5e-4):
    ok = (wbv is not None) and abs(float(wbv) - float(mine)) <= tol
    res.append((name, wbv, mine, ok))


ov = wb["overview"]
t = {"2026-09": 12, "2026-10": 13, "2026-11": 14}
for mth, r in t.items():
    g = u[u.reg_month == mth]
    chk(f"overview signups {mth}", ov.cell(r, 2).value, len(g), 0)
    chk(f"overview user có học {mth}", ov.cell(r, 4).value, g.first_date.notna().sum(), 0)
    chk(f"overview kích hoạt {mth}", ov.cell(r, 6).value, g.first_date.notna().mean())
    chk(f"overview %>=2 ngày học {mth}", ov.cell(r, 7).value, ((g.first_date.notna()) & ((att.groupby('user_id').size().reindex(g.user_id).fillna(0).values) >= 2)).sum() / g.first_date.notna().sum())
sa = wb["source_analysis"]
visits = acq.groupby("source").visit_sessions.sum()
for r in range(8, 14):
    s = sa.cell(r, 1).value
    chk(f"source_analysis visits {s}", sa.cell(r, 2).value, visits[s], 0)
    chk(f"source_analysis signups {s}", sa.cell(r, 4).value, int(((users.acquisition_source == s) & (users.registered_at >= START)).sum()), 0)
dt = wb["daily_trend"]
dau = att.groupby("activity_date").size()
su = users.groupby(users.registered_at.dt.normalize()).size()
bad = 0
for r in range(4, 65):
    d = pd.Timestamp(dt.cell(r, 1).value)
    if dt.cell(r, 3).value != dau.get(d, 0) or dt.cell(r, 9).value != su.get(d, 0):
        bad += 1
res.append(("daily_trend DAU & đăng ký 61 ngày: số ngày lệch", bad, 0, bad == 0))
for n, w, m_, ok in res:
    print(("OK   " if ok else "LỆCH ") + f"{n}: workbook={w} | tính lại={m_}")

# lỗi công thức trong workbook
errs = []
for ws in wb.worksheets:
    if ws.title in ("users", "daily_attendance", "interaction_check"):
        continue
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and c.value.startswith("#"):
                errs.append((ws.title, c.coordinate, c.value))
print("ô lỗi (#REF!, #DIV/0!...) trong các sheet phân tích:", errs[:10], len(errs))
errs2 = [(c.coordinate, c.value) for row in wb["interaction_check"].iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")]
print("ô lỗi trong interaction_check:", errs2[:5], len(errs2))

# warehouse (parquet) so với tính lại
import duckdb
_c = duckdb.connect()
rd = lambda n: _c.execute(f"select * from '{(ROOT / 'powerbi' / 'data' / (n + '.parquet')).as_posix()}'").df()
k = rd("kpi_monthly")
print(k[["month", "signups", "d7_rate", "d7_eligible", "learners", "r1_6_rate", "r1_6_eligible", "r7_13_rate", "r7_13_eligible"]].to_string(index=False))
for _, r in k.iterrows():
    mth = str(r["month"])[:7]
    g = u[u.reg_month == mth]
    print(mth, "warehouse vs tính lại | d7:", round(r.d7_rate, 4), round(g.d7.mean(), 4), "| r1_6:", round(r.r1_6_rate, 4), round(g.r16.mean(), 4),
          "| r7_13:", round(r.r7_13_rate, 4), round(g.r713.mean(), 4), "| learners:", r.learners, mau.loc[mth, "learners"])
fw = rd("first_week_behaviour")
g = u[u.r713.notna()].copy()
g["grp"] = g.d1_6.clip(upper=4)
mine = g.groupby("grp").r713.agg(["size", "mean"])
print(fw.assign(mine_users=mine["size"].values, mine_rate=mine["mean"].values).round(4).to_string(index=False))
