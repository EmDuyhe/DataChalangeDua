"""Số liệu chốt cho báo cáo: loại trừ theo QUY TẮC (cửa sổ chạm sự cố), nhóm 'Người cũ khác', cỡ mẫu A/B, hiệu quả theo kênh."""
import math, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
users, att, acq, ev = load_raw()
u = flags(build_user_table(users, att)); D = pd.Timestamp
inc0, inc1 = D("2026-11-17"), D("2026-11-18")
# D7: cửa sổ [reg, reg+7] có chạm 17-18/11 <=> reg trong 10..18/11
e = u[u.d7.notna() & (u.reg_date >= START)]
t10 = e[e.reg_month == "2026-10"]; t11 = e[e.reg_month == "2026-11"]
hit = (t11.reg_date + pd.Timedelta(days=7) >= inc0) & (t11.reg_date <= inc1)
k, n = int(t11[~hit].d7.sum()), int((~hit).sum())
print("QUY TẮC: D7 T11 loại cửa sổ [reg,reg+7] chạm 17-18/11 (ĐK 10-18/11): %s (n=%d) vs T10 %s | Δ %+.2fpp p=%.3f | số loại: %d" % (
    pct(k / n), n, pct(t10.d7.mean()), (k / n - t10.d7.mean()) * 100, two_prop(k, n, int(t10.d7.sum()), len(t10))[2], hit.sum()))
# R1-6: cửa sổ [first+1, first+6] chạm 17-18
x = u[(u.reg_month == "2026-11") & u.r16.notna()]
h = (x.first_date + pd.Timedelta(days=6) >= inc0) & (x.first_date + pd.Timedelta(days=1) <= inc1)
a = x[~h]; b = u[(u.reg_month == "2026-10") & u.r16.notna()]
print("QUY TẮC: R1-6 T11 loại cửa sổ chạm 17-18/11: %s (n=%d, loại %d) vs T10 %s | p=%.3f" % (pct(a.r16.mean()), len(a), h.sum(), pct(b.r16.mean()),
      two_prop(int(a.r16.sum()), len(a), int(b.r16.sum()), len(b))[2]))
print("   tương tự T10 (không có sự cố, nên không loại): n=%d" % len(b))
# nhóm 'Người cũ khác'
am = att.assign(m=att.activity_date.dt.to_period("M").astype(str))
for m in ("2026-10", "2026-11"):
    L = set(am[am.m == m].user_id)
    prev = set(am[am.m == str((pd.Period(m) - 1))].user_id)
    g = u[u.user_id.isin(L) & (u.reg_month != m) & ~u.user_id.isin(prev)]
    print(f"{m}: 'Người cũ khác' n={len(g)}; trong đó học lần đầu trong tháng này: {(g.first_date.dt.to_period('M').astype(str)==m).sum()}; reg_month:", g.reg_month.value_counts().to_dict())
# user_type 'Quay lại sau nghỉ' không suy được từ lịch sử tháng: kiểm tra nghỉ >=7 ngày trong T11
d = att.sort_values(["user_id", "activity_date"])
d["gap"] = d.groupby("user_id").activity_date.diff().dt.days
print("Lần học quay lại sau nghỉ >=7 ngày (trong dữ liệu, mọi tháng):", int((d.gap >= 7).sum()), "user:", d[d.gap >= 7].user_id.nunique())
# cỡ mẫu A/B / MDE
def n_per_arm(p0, delta, alpha=1.96, beta=0.84):
    p1 = p0 + delta; pb = (p0 + p1) / 2
    return 2 * (alpha + beta) ** 2 * pb * (1 - pb) / delta ** 2
for dlt in (0.02, 0.03, 0.05):
    print("A/B: nâng D7 từ 52%% lên %.0f%% cần ~%d user/nhánh (power 80%%, alpha 5%%)" % ((0.52 + dlt) * 100, n_per_arm(0.52, dlt)))
print("MDE với 1.000 user/nhánh: ±%.1fpp; với 400/nhánh: ±%.1fpp" % (2.8 * math.sqrt(2 * .25 / 1000) * 100, 2.8 * math.sqrt(2 * .25 / 400) * 100))
# hiệu quả theo kênh: visit->signup x D7 (cohort ĐK 1-23 mỗi tháng)
v = acq.groupby("source").visit_sessions.sum()
su = users[users.registered_at >= START].groupby("acquisition_source").size()
d7 = e.groupby("acquisition_source").d7.agg(["mean", "size"])
tab = pd.DataFrame({"visit→ĐK": su / v, "D7": d7["mean"], "n_D7": d7["size"]})
tab["visit→ĐK→D7 (%)"] = tab["visit→ĐK"] * tab["D7"] * 100
print(tab.round(4).sort_values("visit→ĐK→D7 (%)", ascending=False).to_string())
