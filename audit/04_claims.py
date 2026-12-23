"""Kiểm tra một số nhận định cụ thể trong workbook + bối cảnh ngày 11/11 (chỉ đọc)."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
users, att, acq, ev = load_raw()
u = flags(build_user_table(users, att))
D = pd.Timestamp
# 1) R6 mức dòng (user-ngày) theo tháng hoạt động – định nghĩa thứ 2 của 'quay lại' trong workbook
days = att[["user_id", "activity_date"]].drop_duplicates()
s = set(zip(days.user_id, days.activity_date))
def ret6(r): return any((r.user_id, r.activity_date + pd.Timedelta(days=k)) in s for k in range(1, 7))
d = days[days.activity_date <= D("2026-11-24")].copy()
d["r"] = [ret6(r) for r in d.itertuples()]
d["m"] = d.activity_date.dt.to_period("M").astype(str)
print("R6 mức user-ngày (≤24/11):", d.groupby("m").r.agg(["mean", "size"]).round(4).to_dict("index"))
d2 = d[d.activity_date.dt.day <= 24]
print("  cùng kỳ ngày 1-24:", d2.groupby("m").r.mean().round(4).to_dict())
# 2) giữ chân cohort T10 (ĐK ngày 1-30) sang T11
c = u[(u.reg_month == "2026-10") & (u.reg_date.dt.day <= 30)]
learned_oct = c.first_date.notna()
nov_users = set(att[att.activity_date >= D("2026-11-01")].user_id)
print("Cohort ĐK T10 ngày 1-30: n=%d; học trong T10 (đến 31/10): %d; trong số đó còn học T11: %.1f%% ; trên toàn cohort: %.1f%%" % (
    len(c), ((c.first_date <= D("2026-10-31"))).sum(),
    c[c.first_date <= D("2026-10-31")].user_id.isin(nov_users).mean() * 100, c.user_id.isin(nov_users).mean() * 100))
# 3) segment: D7 T10 vs T11 + CI, và sau khi bỏ cohort 9-18/11
e = u[u.d7.notna() & (u.reg_date >= START)]
for nm, df in (("T11 đầy đủ", e[e.reg_month == "2026-11"]), ("T11 bỏ ĐK 9-18/11", e[(e.reg_month == "2026-11") & ~e.reg_date.between(D("2026-11-09"), D("2026-11-18"))])):
    print("\n" + nm + " vs T10 – D7 theo segment:")
    for sg in ["Sinh viên", "Người đi làm", "Chuyển ngành"]:
        a1 = df[df.segment == sg].d7; a0 = e[(e.reg_month == "2026-10") & (e.segment == sg)].d7
        dd, z, p = two_prop(int(a1.sum()), len(a1), int(a0.sum()), len(a0))
        print(f"  {sg:<14} T10 {pct(a0.mean())} (n={len(a0)}) -> {pct(a1.mean())} (n={len(a1)}) Δ{dd*100:+.1f}pp p={p:.3f}")
# 4) kích hoạt không giới hạn cửa sổ: T11 53.6 vs T10 60.3 – bao nhiêu do cắt cửa sổ?
for m in ("2026-10", "2026-11"):
    g = u[u.reg_month == m]
    ob = (AS_OF - g.reg_date).dt.days
    print(m, "kích hoạt 'đến 30/11':", pct(g.first_date.notna().mean()), "| thời gian quan sát TB: %.1f ngày" % ob.mean(), "| D7 (cửa sổ cố định):", pct(g.d7.mean()))
# 5) 11/11-12/11: truy cập theo nguồn so với nền
a = acq.groupby(["date", "source"]).visit_sessions.sum().unstack()
print("\nvisits theo nguồn (tổng thiết bị): 11/11, 12/11 vs TB 1-10/11 & 13-16/11")
base = a.loc["2026-11-01":"2026-11-10"].mean()
print(pd.DataFrame({"base": base, "11/11": a.loc["2026-11-11"], "x": a.loc["2026-11-11"] / base, "12/11": a.loc["2026-11-12"], "x12": a.loc["2026-11-12"] / base}).round(2).to_string())
s2 = users[users.registered_at >= D("2026-11-11")].assign(d=lambda x: x.registered_at.dt.normalize())
print("signups 11/11 theo nguồn:", s2[s2.d == D("2026-11-11")].acquisition_source.value_counts().to_dict())
# 6) Số lần so sánh trong workbook (ước lượng) – chỉ để cảnh báo
print("\nSố sheet có so sánh nhóm không kiểm soát đa so sánh: region_analysis, experience_analysis, source_analysis (6 nguồn x 2 tháng), segment_growth, sep_cohort; chỉ interaction_check dùng Holm.")
