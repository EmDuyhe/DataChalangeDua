"""Phép tách bổ sung: sự cố 17-18/11 hay đợt đăng ký tăng đột biến làm D7/R1-6 T11 giảm? (chỉ đọc)"""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
users, att, acq, ev = load_raw()
u = flags(build_user_table(users, att))
D = pd.Timestamp
e = u[u.d7.notna() & (u.reg_date >= START)].copy()
nov = e[e.reg_month == "2026-11"]
print("D7 theo ngày ĐK T11 (n, D7, mobile D7, desktop D7):")
t = nov.groupby("reg_date").agg(n=("d7", "size"), d7=("d7", "mean"))
t["mob"] = nov[nov.registration_device == "Mobile"].groupby("reg_date").d7.mean()
t["dsk"] = nov[nov.registration_device == "Desktop"].groupby("reg_date").d7.mean()
print(t.round(3).to_string())
S = [D(f"2026-11-{d:02d}") for d in (5, 6, 11, 12, 23)]
print()
for name, days in {"5-6/11 (TikTok video)": [5, 6], "11-12/11 (Facebook)": [11, 12], "23/11 (Community)": [23], "9-10,13-16/11": [9, 10, 13, 14, 15, 16], "17-18/11": [17, 18], "19-22/11": [19, 20, 21, 22]}.items():
    g = nov[nov.reg_date.isin([D(f"2026-11-{d:02d}") for d in days])]
    k, n = int(g.d7.sum()), len(g)
    print(f"{name:<24} n={n:4d}  D7={pct(k/n)}  CI {pct(wilson(k,n)[0])}-{pct(wilson(k,n)[1])}")
base = nov[~nov.reg_date.between(D("2026-11-09"), D("2026-11-18"))]
print("\nT11 loại ĐK 9-18/11: D7 =", pct(base.d7.mean()), "n =", len(base), "| T10:", pct(e[e.reg_month == '2026-10'].d7.mean()),
      "| p =", round(two_prop(int(base.d7.sum()), len(base), int(e[e.reg_month=='2026-10'].d7.sum()), len(e[e.reg_month=='2026-10']))[2], 3))
# trễ hay không bao giờ? tỷ lệ bắt đầu học trong 7 ngày vs đến 30/11 của nhóm 11-12/11
g = u[u.reg_date.isin([D("2026-11-11"), D("2026-11-12")])]
other = u[u.reg_date.between(D("2026-11-01"), D("2026-11-12")) & ~u.reg_date.isin([D("2026-11-11"), D("2026-11-12")])]
for nm, x in (("ĐK 11-12/11", g), ("ĐK 1-12/11 khác", other)):
    print(nm, "| học trong 7 ngày: %s | đến 30/11: %s | n=%d | median ngày tới lần học đầu (người có học): %s" % (
        pct(((x.first_date.notna()) & (x.days_to_first <= 7)).mean()), pct(x.first_date.notna().mean()), len(x), x.days_to_first.median()))
# phân bố first_date của 11-12/11 – có thiếu ngày 17-18?
fd = g.first_date.dropna().dt.strftime("%m-%d").value_counts().sort_index()
print("first_date của nhóm ĐK 11-12/11:", fd.to_dict())
# R1-6 theo ngày bắt đầu học T11
x = u[(u.reg_month == "2026-11") & u.r16.notna()]
tt = x.groupby("first_date").agg(n=("r16", "size"), r16=("r16", "mean"))
print("\nR1-6 theo ngày học đầu (T11):"); print(tt.round(3).T.to_string())
# R1-6 T11 chỉ user có first_date <= 10/11 (cửa sổ không chạm sự cố) vs T10
a1 = x[x.first_date <= D("2026-11-10")]
a0 = u[(u.reg_month == "2026-10") & u.r16.notna()]
print("\nR1-6 T11 first_date<=10/11: %s (n=%d) | T10: %s (n=%d) | p=%.3f" % (pct(a1.r16.mean()), len(a1), pct(a0.r16.mean()), len(a0),
      two_prop(int(a1.r16.sum()), len(a1), int(a0.r16.sum()), len(a0))[2]))
a2 = x[x.first_date >= D("2026-11-19")]
print("R1-6 T11 first_date>=19/11: %s (n=%d)" % (pct(a2.r16.mean()), len(a2)))
# R1-6 chỉ người học mobile-registered, cửa sổ chạm sự cố
# daily DAU weekday-adjusted around incident
dau = att.groupby(["activity_date", "activity_device"]).size().unstack(fill_value=0)
print("\nDAU theo thiết bị học 12-21/11:"); print(dau.loc["2026-11-12":"2026-11-21"].T.to_string())
# D7 theo thiết bị đăng ký: T10 vs T11 (đã bỏ 9-18/11)
for m_, df in (("T10", e[e.reg_month == "2026-10"]), ("T11 loại 9-18/11", base)):
    print(m_, df.groupby("registration_device").d7.agg(["mean", "size"]).round(3).to_dict("index"))
# cohort size effect: những ngày spike, người đăng ký là nguồn nào
print("\nD7 Nov theo (nguồn x spike 11-12/11):")
nv = nov.assign(sp=nov.reg_date.isin([D("2026-11-11"), D("2026-11-12")]))
print(nv.groupby(["acquisition_source", "sp"]).d7.agg(["mean", "size"]).round(3).unstack().to_string())
