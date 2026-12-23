"""Bước 3-4: kiểm tra phương pháp và thử bác bỏ H1-H9. Chỉ đọc 4 sheet gốc (qua common.py).
Chạy:  .venv\\Scripts\\python audit/02_hypotheses.py
"""
import itertools
import math
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *  # noqa

users, att, acq, ev = load_raw()
u = flags(build_user_table(users, att))
OCT, NOV = "2026-10", "2026-11"
D = lambda s: pd.Timestamp(s)


def H(t):
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78)


# ----------------------------------------------------------------------------- H1
H("H1. Đăng ký 1384 -> 1995; người học 1029 -> 1923")
su = users.assign(m=users.registered_at.dt.to_period("M").astype(str)).groupby("m").size()
print("signups:", su.to_dict(), "| tăng %.1f%% | trên ngày: Oct %.1f, Nov %.1f (+%.1f%%)" % (
    (su[NOV] / su[OCT] - 1) * 100, su[OCT] / 31, su[NOV] / 30, ((su[NOV] / 30) / (su[OCT] / 31) - 1) * 100))
a = att.assign(m=att.activity_date.dt.to_period("M").astype(str))
a = a.merge(users[["user_id", "registered_at"]], on="user_id")
a["reg_m"] = a.registered_at.dt.to_period("M").astype(str)
um = a.groupby(["user_id", "m"]).size().reset_index()[["user_id", "m"]]
um["prev"] = (pd.PeriodIndex(um.m, freq="M") - 1).astype(str)
have = set(zip(um.user_id, um.m))
um["cont"] = [(uid, p) in have for uid, p in zip(um.user_id, um.prev)]
um = um.merge(users.assign(reg_m=users.registered_at.dt.to_period("M").astype(str))[["user_id", "reg_m"]], on="user_id")
um["type"] = np.where(um.reg_m == um.m, "Đăng ký mới", np.where(um.cont, "Học tiếp từ tháng trước", "Người cũ khác"))
mix = um.groupby(["m", "type"]).size().unstack(fill_value=0)
print(mix)
print("MAU:", mix.sum(axis=1).to_dict())
new = mix["Đăng ký mới"]
print("Người học MỚI (đăng ký và học trong cùng tháng): %d -> %d (+%.1f%%)" % (new[OCT], new[NOV], (new[NOV] / new[OCT] - 1) * 100))
print("Phần tăng MAU do 'Học tiếp từ tháng trước' (không có ở T10 vì dữ liệu học bắt đầu 01/10):", mix.loc[NOV, "Học tiếp từ tháng trước"],
      "/ tổng tăng", int(mix.sum(axis=1)[NOV] - mix.sum(axis=1)[OCT]))
dd = a.groupby("m").agg(days=("user_id", "size"), mins=("learning_minutes", "sum"), lrn=("user_id", "nunique"))
print("ngày học/người học:", (dd.days / dd.lrn).round(2).to_dict(), "| học theo thời gian ngày:", (dd.days / pd.Series({OCT: 31, NOV: 30})).round(1).to_dict())
oct_dau = att[att.activity_date.dt.to_period("M").astype(str) == OCT].groupby("activity_date").size()
print("Tuần đầu 01-07/10 (mở học) DAU TB: %.0f; 25-31/10: %.0f" % (oct_dau[:7].mean(), oct_dau[-7:].mean()))

# ----------------------------------------------------------------------------- H2
H("H2. D7 56,9% -> 51,7%; quay lại D1-6 73,2% -> 67,6%")
for k, lab in [("d7", "D7"), ("r16", "R1-6"), ("r713", "R7-13")]:
    r = {}
    for m in (OCT, NOV):
        s = u[u.reg_month == m][k].dropna()
        r[m] = (int(s.sum()), len(s))
    d, z, p = two_prop(*r[NOV], *r[OCT])
    lo, hi = diff_ci(*r[NOV], *r[OCT])
    w = [wilson(*r[m]) for m in (OCT, NOV)]
    print(f"{lab}: T10 {pct(r[OCT][0]/r[OCT][1])} (n={r[OCT][1]}, CI {pct(w[0][0])}-{pct(w[0][1])}) | T11 {pct(r[NOV][0]/r[NOV][1])} (n={r[NOV][1]}, CI {pct(w[1][0])}-{pct(w[1][1])}) | Δ {d*100:+.2f}pp [{lo*100:+.2f},{hi*100:+.2f}] p={p:.4f}")
# R1-6: cửa sổ trùng sự cố 17-18/11 (log điểm danh mobile lỗi)
inc = [D("2026-11-17"), D("2026-11-18")]
f = u[(u.reg_month == NOV) & u.r16.notna()].copy()
f["overlap"] = (f.first_date + pd.Timedelta(days=1) <= inc[1]) & (f.first_date + pd.Timedelta(days=6) >= inc[0])
print("R1-6 T11: user có cửa sổ +1..+6 trùng 17-18/11: n=%d, R1-6=%s | không trùng: n=%d, R1-6=%s" % (
    f.overlap.sum(), pct(f[f.overlap].r16.mean()), (~f.overlap).sum(), pct(f[~f.overlap].r16.mean())))
g = u[(u.reg_month == OCT) & u.r16.notna()]
x1, n1 = int(f[~f.overlap].r16.sum()), int((~f.overlap).sum())
x0, n0 = int(g.r16.sum()), len(g)
d, z, p = two_prop(x1, n1, x0, n0)
print("  T11 (bỏ cửa sổ trùng sự cố) vs T10: %s vs %s, Δ %+.2fpp p=%.4f" % (pct(x1 / n1), pct(x0 / n0), d * 100, p))
reg_dev = f.groupby(["overlap", "registration_device"]).r16.agg(["mean", "size"]).round(3)
print(reg_dev)
# R7-13 cũng bị sự cố
f2 = u[(u.reg_month == NOV) & u.r713.notna()].copy()
f2["overlap"] = (f2.first_date + pd.Timedelta(days=7) <= inc[1]) & (f2.first_date + pd.Timedelta(days=13) >= inc[0])
print("R7-13 T11: trùng sự cố n=%d %s | không trùng n=%d %s" % (f2.overlap.sum(), pct(f2[f2.overlap].r713.mean()), (~f2.overlap).sum(), pct(f2[~f2.overlap].r713.mean())))
# D7 có bị sự cố đo sai không? (D7 chỉ cần 1 ngày học trong 8 ngày) – kiểm tra user ĐK ngày 10-18
g = u[(u.reg_month == NOV) & u.d7.notna()].copy()
g["win"] = np.where(g.reg_date.between(D("2026-11-10"), D("2026-11-18")), "ĐK 10-18/11 (cửa sổ D7 trùng sự cố)", "Khác")
print(g.groupby("win").d7.agg(["mean", "size"]).round(4))
# gradient theo ngày đăng ký (kiểm tra xu hướng giảm có đồng đều?)
w = u[u.d7.notna() & (u.reg_date >= START)].copy()
w["wk"] = w.reg_date.dt.to_period("W-SUN").astype(str)
tab = w.groupby("wk").agg(n=("d7", "size"), d7=("d7", "mean"))
tab["ci_lo"] = [wilson(round(r.d7 * r.n), r.n)[0] for r in tab.itertuples()]
tab["ci_hi"] = [wilson(round(r.d7 * r.n), r.n)[1] for r in tab.itertuples()]
print(tab.round(3))

# ----------------------------------------------------------------------------- H3
H("H3. Ngày 5-6, 11-12, 23-24/11 tạo khoảng 87% mức tăng đăng ký")
daily = users.groupby(users.registered_at.dt.normalize()).size()
nov = daily[(daily.index >= D("2026-11-01"))]
octo = daily[(daily.index >= D("2026-10-01")) & (daily.index <= D("2026-10-31"))]
S = [D(f"2026-11-{d:02d}") for d in (5, 6, 11, 12, 23, 24)]
inc_total = int(nov.sum() - octo.sum())
sp = int(nov[S].sum())
nonS = nov.drop(S)
base_nov = nonS.mean()
print("T11 %d, T10 %d, mức tăng %d | 6 ngày spike: %d (%.1f%% tổng T11) | ngày thường T11 TB %.2f | T10 TB/ngày %.2f" % (
    nov.sum(), octo.sum(), inc_total, sp, sp / nov.sum() * 100, base_nov, octo.mean()))
print("  excess (spike - 6*TB ngày thường T11) / mức tăng = %.1f%%" % ((sp - 6 * base_nov) / inc_total * 100))
print("  excess (spike - 6*TB T10) / mức tăng = %.1f%%" % ((sp - 6 * octo.mean()) / inc_total * 100))
print("  excess (spike - 6*median T11) / mức tăng = %.1f%%" % ((sp - 6 * nov.median()) / inc_total * 100))
print("  nếu T11 chỉ có ngày thường: 30*%.2f = %.0f (%+.1f%% so với T10; trên ngày: %+.1f%%)" % (
    base_nov, 30 * base_nov, (30 * base_nov / octo.sum() - 1) * 100, (base_nov / octo.mean() - 1) * 100))
print("  cùng kỳ ngày 1-30: T10=%d, T11=%d (tăng %d)" % (octo[:30].sum(), nov.sum(), nov.sum() - octo[:30].sum()))
# spike được chọn thế nào? cờ bằng MAD
med = nov.median()
mad = (nov - med).abs().median() * 1.4826
flag = nov[(nov - med) / mad > 3]
print("  ngày vượt median+3*MAD ở T11:", {d.strftime("%d"): int(v) for d, v in flag.items()}, "| median %.0f MAD %.1f" % (med, mad))
print("  Oct cùng quy tắc:", {d.strftime("%d"): int(v) for d, v in octo[(octo - octo.median()) / ((octo - octo.median()).abs().median() * 1.4826) > 3].items()})
print("  top-6 ngày chiếm: Oct %.1f%%, Nov %.1f%%" % (octo.nlargest(6).sum() / octo.sum() * 100, nov.nlargest(6).sum() / nov.sum() * 100))
print("  6 ngày spike: Nov 6 = %d, Nov 12 = %d, Nov 24 = %d (so với TB thường %.1f)" % (nov[D("2026-11-06")], nov[D("2026-11-12")], nov[D("2026-11-24")], base_nov))
# spike có đúng khớp event?
print(ev.assign(d=ev.event_date.dt.strftime("%m-%d"))[["d", "event_area", "description"]].to_string(index=False))
# cơ cấu nguồn/thiết bị của ngày spike vs thường
sub = users[users.registered_at >= D("2026-11-01")].copy()
sub["spike"] = sub.registered_at.dt.normalize().isin(S)
print(pd.crosstab(sub.spike, sub.acquisition_source, normalize="index").round(3))
print("  D7 theo cohort: spike vs thường (T11, ĐK<=23/11):")
g = u[(u.reg_month == NOV) & u.d7.notna()]
g = g.assign(spike=g.reg_date.isin(S))
print(g.groupby("spike").d7.agg(["mean", "size"]).round(4))

# ----------------------------------------------------------------------------- H4
H("H4. Phần lớn mức giảm D7 nằm trong từng kênh, không do đổi cơ cấu kênh")
e = u[u.d7.notna() & u.reg_month.isin([OCT, NOV])].copy()


def shift_share(dim):
    t = e.groupby(["reg_month", dim]).d7.agg(["size", "mean"]).unstack(0)
    w0 = t[("size", OCT)] / t[("size", OCT)].sum()
    w1 = t[("size", NOV)] / t[("size", NOV)].sum()
    r0, r1 = t[("mean", OCT)], t[("mean", NOV)]
    mixe = float(((w1 - w0) * (r0 + r1) / 2).sum())
    rate = float(((r1 - r0) * (w0 + w1) / 2).sum())
    return mixe, rate, t


tot = e[e.reg_month == NOV].d7.mean() - e[e.reg_month == OCT].d7.mean()
print("Δ D7 tổng (cohort T11 ĐK <=23/11 vs T10): %.2fpp" % (tot * 100))
for dim in ["acquisition_source", "registration_device", "segment", "experience", "region"]:
    m_, r_, t = shift_share(dim)
    print(f"  {dim:<20} cơ cấu {m_*100:+.2f}pp | trong nhóm {r_*100:+.2f}pp | tổng {(m_+r_)*100:+.2f}pp  (trong nhóm = {r_/tot*100:.0f}% mức giảm)")
e["sd"] = e.acquisition_source + "|" + e.registration_device
e["sdsx"] = e.acquisition_source + "|" + e.registration_device + "|" + e.segment
for dim in ["sd", "sdsx"]:
    m_, r_, _ = shift_share(dim)
    print(f"  {dim:<20} cơ cấu {m_*100:+.2f}pp | trong nhóm {r_*100:+.2f}pp  (trong nhóm = {r_/tot*100:.0f}%)")
_, _, t = shift_share("acquisition_source")
out = pd.DataFrame({"n10": t[("size", OCT)], "d7_10": t[("mean", OCT)], "n11": t[("size", NOV)], "d7_11": t[("mean", NOV)]})
out["Δpp"] = (out.d7_11 - out.d7_10) * 100
out["p"] = [two_prop(round(r.d7_11 * r.n11), r.n11, round(r.d7_10 * r.n10), r.n10)[2] for r in out.itertuples()]
print(out.round(3))
_, _, t = shift_share("registration_device")
print(pd.DataFrame({"n10": t[("size", OCT)], "d7_10": t[("mean", OCT)], "n11": t[("size", NOV)], "d7_11": t[("mean", NOV)]}).round(3))
print("  Kiểm tra Simpson/biên: D7 theo tuần ĐK của từng nguồn (số nguồn giảm):", int((out["Δpp"] < 0).sum()), "/", len(out))

# ----------------------------------------------------------------------------- H5
H("H5. User Facebook ĐK 11-12/11 có D7 ~36%, thấp hơn hẳn")
e5 = u[u.d7.notna() & (u.reg_date >= START)].copy()
fb = e5[(e5.acquisition_source == "Facebook") & e5.reg_date.isin([D("2026-11-11"), D("2026-11-12")])]
k, n = int(fb.d7.sum()), len(fb)
print("Facebook 11-12/11: %d/%d = %s, Wilson CI %s-%s" % (k, n, pct(k / n), pct(wilson(k, n)[0]), pct(wilson(k, n)[1])))
rest_fb = e5[(e5.reg_month == NOV) & (e5.acquisition_source == "Facebook") & ~e5.index.isin(fb.index)]
print("  Facebook T11 các ngày khác: %s (n=%d) | Facebook T10: %s (n=%d)" % (
    pct(rest_fb.d7.mean()), len(rest_fb), pct(e5[(e5.reg_month == OCT) & (e5.acquisition_source == "Facebook")].d7.mean()), (e5[(e5.reg_month == OCT) & (e5.acquisition_source == "Facebook")]).shape[0]))
print("  p so với Facebook T11 ngày khác:", round(two_prop(k, n, int(rest_fb.d7.sum()), len(rest_fb))[2], 4))
oth = e5[e5.reg_date.isin([D("2026-11-11"), D("2026-11-12")]) & (e5.acquisition_source != "Facebook")]
print("  Nguồn khác cùng 2 ngày: %s (n=%d)" % (pct(oth.d7.mean()), len(oth)))
allday = e5[e5.reg_date.isin([D("2026-11-11"), D("2026-11-12")])]
print("  Mọi nguồn 11-12/11: %s (n=%d)" % (pct(allday.d7.mean()), len(allday)))
# quét: mọi (nguồn x cửa sổ 1 hoặc 2 ngày) trong T11 -> bao nhiêu cửa sổ "bất thường"
nov_e = e5[e5.reg_month == NOV]
base = nov_e.d7.mean()
days = sorted(nov_e.reg_date.unique())
rows = []
for s in nov_e.acquisition_source.unique():
    for i, d0 in enumerate(days):
        for span in (1, 2):
            ds = days[i:i + span]
            if len(ds) < span:
                continue
            g = nov_e[(nov_e.acquisition_source == s) & nov_e.reg_date.isin(ds)]
            if len(g) >= 30:
                _, z, p = two_prop(int(g.d7.sum()), len(g), round(base * 1000), 1000)  # so với mức chung T11 (xấp xỉ)
                se = math.sqrt(base * (1 - base) / len(g))
                z = (g.d7.mean() - base) / se
                rows.append((s, ds[0].strftime("%m-%d"), span, len(g), g.d7.mean(), z, norm_sf2(z)))
sc = pd.DataFrame(rows, columns=["source", "start", "span", "n", "d7", "z", "p"])
print("  Quét %d cửa sổ (nguồn x 1-2 ngày, n>=30): p<0.05: %d (kỳ vọng ngẫu nhiên ~%d); p<0.01: %d; Bonferroni 0.05/%d=%.5f -> %d cửa sổ" % (
    len(sc), (sc.p < .05).sum(), round(len(sc) * .05), (sc.p < .01).sum(), len(sc), .05 / len(sc), (sc.p < .05 / len(sc)).sum()))
print(sc.sort_values("p").head(6).round(4).to_string(index=False))
fbrow = sc[(sc.source == "Facebook") & (sc.start == "11-11") & (sc.span == 2)]
print("  Cửa sổ Facebook 11-12/11:", fbrow.round(4).to_dict("records"))
# hoán vị: min-p khi gán D7 ngẫu nhiên
rng = np.random.default_rng(7)
obs_min = sc.p.min()
cnt = 0
keys = nov_e[["acquisition_source", "reg_date"]].reset_index(drop=True)
y = nov_e.d7.values.copy()
SIM = 300
for _ in range(SIM):
    yp = rng.permutation(y)
    ps = []
    tmp = keys.assign(y=yp)
    for s in tmp.acquisition_source.unique():
        ts = tmp[tmp.acquisition_source == s]
        for i, d0 in enumerate(days):
            for span in (1, 2):
                ds = days[i:i + span]
                if len(ds) < span:
                    continue
                g = ts[ts.reg_date.isin(ds)]
                if len(g) >= 30:
                    z = (g.y.mean() - base) / math.sqrt(base * (1 - base) / len(g))
                    ps.append(norm_sf2(z))
    if min(ps) <= obs_min:
        cnt += 1
print("  Hoán vị (%d lần): xác suất thấy ít nhất 1 cửa sổ cực đoan bằng cửa sổ cực đoan nhất đã thấy (p=%.5f) = %.2f" % (SIM, obs_min, cnt / SIM))
# hồi quy: nguồn x ngày spike
nov_e = nov_e.assign(spike=nov_e.reg_date.isin(S).astype(int), fb=(nov_e.acquisition_source == "Facebook").astype(int))
print("  D7 Facebook theo spike/không:", nov_e.groupby(["fb", "spike"]).d7.agg(["mean", "size"]).round(3).to_dict("index"))

# ----------------------------------------------------------------------------- H6
H("H6. Sự cố 17-18/11: hoàn tất đăng ký mobile ~4% (ngày lân cận ~20%)")
mu = users[users.registration_device == "Mobile"].groupby(users.registered_at.dt.normalize()).size().rename("signups")
am = acq[acq.device == "Mobile"].groupby("date")[["visit_sessions", "signup_started_sessions"]].sum()
t = am.join(mu).fillna(0)
t["signup/started"] = t.signups / t.signup_started_sessions
t["signup/visit"] = t.signups / t.visit_sessions
t["started/visit"] = t.signup_started_sessions / t.visit_sessions
w = t.loc["2026-11-10":"2026-11-25"]
print(w.round(3).to_string())
nb = t.loc["2026-11-10":"2026-11-25"].drop([D("2026-11-17"), D("2026-11-18")])
ev_ = t.loc["2026-11-17":"2026-11-18"]
nb_sum = nb.sum()
ev_sum = ev_.sum()
print("lân cận (10-25/11 trừ 17-18) – gộp: signup/started %.3f signup/visit %.3f started/visit %.3f | TB visits/ngày %.0f started/ngày %.0f signups/ngày %.1f" % (
    nb_sum.signups / nb_sum.signup_started_sessions, nb_sum.signups / nb_sum.visit_sessions, nb_sum.signup_started_sessions / nb_sum.visit_sessions, nb.visit_sessions.mean(), nb.signup_started_sessions.mean(), nb.signups.mean()))
print("17-18/11 – gộp: signup/started %.3f signup/visit %.3f started/visit %.3f | TB visits/ngày %.0f started/ngày %.0f signups/ngày %.1f" % (
    ev_sum.signups / ev_sum.signup_started_sessions, ev_sum.signups / ev_sum.visit_sessions, ev_sum.signup_started_sessions / ev_sum.visit_sessions, ev_.visit_sessions.mean(), ev_.signup_started_sessions.mean(), ev_.signups.mean()))
print("  TB Oct-Nov (trừ 17-18) signup/visit mobile: %.3f, started/visit: %.3f, signup/started: %.3f" % (
    t.drop(ev_.index).signups.sum() / t.drop(ev_.index).visit_sessions.sum(), t.drop(ev_.index).signup_started_sessions.sum() / t.drop(ev_.index).visit_sessions.sum(),
    t.drop(ev_.index).signups.sum() / t.drop(ev_.index).signup_started_sessions.sum()))
# theo nguồn: phiên mobile tăng ở đâu
x = acq[(acq.device == "Mobile")]
cmp = x[x.date.isin([D("2026-11-17"), D("2026-11-18")])].groupby("source")[["visit_sessions", "signup_started_sessions"]].mean().join(
    x[x.date.between(D("2026-11-10"), D("2026-11-16"))].groupby("source")[["visit_sessions", "signup_started_sessions"]].mean(), lsuffix="_17_18", rsuffix="_10_16")
cmp["visit_x"] = cmp.visit_sessions_17_18 / cmp.visit_sessions_10_16
cmp["started_x"] = cmp.signup_started_sessions_17_18 / cmp.signup_started_sessions_10_16
print(cmp[['visit_sessions_10_16','visit_sessions_17_18','visit_x','signup_started_sessions_10_16','signup_started_sessions_17_18','started_x']].round(2).to_string())
for dev in ("Desktop", "Tablet"):
    z_ = acq[acq.device == dev]
    print(dev, "visits TB 17-18: %.0f vs 10-16: %.0f" % (z_[z_.date.isin([D("2026-11-17"), D("2026-11-18")])].visit_sessions.mean(), z_[z_.date.between(D("2026-11-10"), D("2026-11-16"))].visit_sessions.mean()))
# signups tuyệt đối mọi thiết bị
print("signups mọi thiết bị 17-18/11: %s | TB 10-16/11: %.1f" % (daily[[D("2026-11-17"), D("2026-11-18")]].tolist(), daily["2026-11-10":"2026-11-16"].mean()))
# nếu mẫu số = started thay vì visits
print("Số 'signups' mobile 17/11, 18/11:", mu[[D("2026-11-17"), D("2026-11-18")]].tolist(), "| started:", am.loc[["2026-11-17", "2026-11-18"], "signup_started_sessions"].tolist(), "| visits:", am.loc[["2026-11-17", "2026-11-18"], "visit_sessions"].tolist())
# giả định tỷ lệ phiên 'thử lại': nếu started/visit ổn định thì visit phồng không do retry?
print("DAU mobile (học) 15-19/11:", att[(att.activity_device == "Mobile") & att.activity_date.between(D("2026-11-15"), D("2026-11-19"))].groupby("activity_date").size().to_dict())
print("DAU desktop (học) 15-19/11:", att[(att.activity_device == "Desktop") & att.activity_date.between(D("2026-11-15"), D("2026-11-19"))].groupby("activity_date").size().to_dict())

# ----------------------------------------------------------------------------- H7
H("H7. Số ngày học tuần đầu gắn với còn học ở ngày 7-13 (38% -> 83%)")
g = u[u.r713.notna()].copy()
t = g.groupby("d1_6").r713.agg(["size", "mean"])
t["lo"] = [wilson(round(r["mean"] * r["size"]), int(r["size"]))[0] for _, r in t.iterrows()]
t["hi"] = [wilson(round(r["mean"] * r["size"]), int(r["size"]))[1] for _, r in t.iterrows()]
print("Phân phối đầy đủ days_1_6 = 0..6 (workbook/warehouse gộp >=4):")
print(t.round(3))
# hiệu chỉnh covariate
cols = ["acquisition_source", "registration_device", "segment", "experience", "region", "reg_month"]
g["x"] = g.d1_6.clip(upper=4)
X1, nm = design(g, cols)
X2 = np.column_stack([X1, g.x.values])
b0, ll0, _ = logit_fit(X1, g.r713)
b1, ll1, cov = logit_fit(X2, g.r713)
print("Logistic điều chỉnh (nguồn, thiết bị, segment, experience, region, tháng ĐK): OR mỗi +1 ngày học tuần đầu = %.2f (CI %.2f-%.2f); LR chi2=%.1f" % (
    math.exp(b1[-1]), math.exp(b1[-1] - 1.96 * math.sqrt(cov[-1, -1])), math.exp(b1[-1] + 1.96 * math.sqrt(cov[-1, -1])), 2 * (ll1 - ll0)))
# phân tầng
for dim in ["registration_device", "reg_month", "acquisition_source"]:
    s = g[g.x.isin([0, 4])].groupby([dim, "x"]).r713.mean().unstack().round(3)
    print(f"  tầng theo {dim}: nhóm 0 -> nhóm 4\n", s.to_string())
# loại user có cửa sổ trùng sự cố
inc_o = (g.first_date + pd.Timedelta(days=1) <= inc[1]) & (g.first_date + pd.Timedelta(days=13) >= inc[0])
h = g[~inc_o]
print("  Bỏ user có cửa sổ trùng sự cố: nhóm0 %s (n=%d) nhóm4 %s (n=%d)" % (
    pct(h[h.x == 0].r713.mean()), (h.x == 0).sum(), pct(h[h.x == 4].r713.mean()), (h.x == 4).sum()))
# placebo: dự báo bằng chính mô hình tần suất: tuần đầu -> ngày 14-20 (bắt đầu <= 10/11)
m = att[["user_id", "activity_date"]].merge(u[["user_id", "first_date"]], on="user_id")
m["off"] = (m.activity_date - m.first_date).dt.days
d1420 = m[(m.off >= 14) & (m.off <= 20)].groupby("user_id").size().rename("d14_20")
g2 = u[u.first_date.notna() & (u.first_date <= AS_OF - pd.Timedelta(days=20))].merge(d1420, on="user_id", how="left").fillna({"d14_20": 0})
g2["x"] = g2.d1_6.clip(upper=4)
print("  Còn học ngày 14-20 theo nhóm tuần đầu (n=%d):" % len(g2), g2.groupby("x").d14_20.apply(lambda s: round((s > 0).mean(), 3)).to_dict())
# dự báo mạnh hơn: số ngày học tuần đầu vs 'quay lại ngày 1-6' (nhị phân)
print("  Chỉ cần 'có >=1 ngày quay lại 1-6' (nhị phân) giải thích bao nhiêu: nhóm 0 %s vs >=1 %s" % (
    pct(g[g.d1_6 == 0].r713.mean()), pct(g[g.d1_6 >= 1].r713.mean())))
# R1-6 tính trên cùng ngày học: 'ngày 7-13' có thể bị trùng với cơ chế thói quen -> tương quan nội tại
# ----------------------------------------------------------------------------- H8
H("H8. Chưa đủ bằng chứng về tương tác segment x experience x device x source")
e8 = u[u.d7.notna() & (u.reg_date >= START)].copy()
scope = e8[(e8.segment != "(Không khai báo)") & (e8.experience != "(Không khai báo)") & (e8.segment != "Khác") & (e8.registration_device != "Tablet")]
print("Phạm vi giống workbook: n=%d (từ %d)" % (len(scope), len(e8)))
dims = {"segment": "segment", "experience": "experience", "device": "registration_device", "source": "acquisition_source"}
rows = []
for outcome, data in (("D7", scope), ("R1-6", u[u.r16.notna() & (u.reg_date >= START)].pipe(lambda d: d[(d.segment != "(Không khai báo)") & (d.experience != "(Không khai báo)") & (d.segment != "Khác") & (d.registration_device != "Tablet")]))):
    yv = data["d7" if outcome == "D7" else "r16"]
    for (an, a_), (bn, b_) in itertools.combinations(dims.items(), 2):
        base_cols = list(dict.fromkeys([a_, b_, "reg_month"]))
        Xm, _ = design(data, base_cols)
        Xi, _ = design(data, base_cols, interactions=[(a_, b_)])
        _, llm, _ = logit_fit(Xm, yv)
        _, lli, _ = logit_fit(Xi, yv)
        dfree = Xi.shape[1] - Xm.shape[1]
        chi = 2 * (lli - llm)
        rows.append((outcome, f"{an} x {bn}", len(data), dfree, chi, chi2_sf(chi, dfree)))
tb = pd.DataFrame(rows, columns=["outcome", "cặp", "n", "df", "LR chi2", "p"])
for o in ("D7", "R1-6"):
    idx = tb.outcome == o
    tb.loc[idx, "p_holm"] = holm(tb.loc[idx, "p"].values)
print(tb.round(4).to_string(index=False))
# hiệu ứng chính để so
dataD = scope
Xmain, nms = design(dataD, ["segment", "experience", "registration_device", "acquisition_source", "reg_month"])
_, ll_full, _ = logit_fit(Xmain, dataD.d7)
for drop in ["segment", "experience", "registration_device", "acquisition_source", "reg_month"]:
    cs = [c for c in ["segment", "experience", "registration_device", "acquisition_source", "reg_month"] if c != drop]
    Xd, _ = design(dataD, cs)
    _, lld, _ = logit_fit(Xd, dataD.d7)
    dfree = Xmain.shape[1] - Xd.shape[1]
    print(f"  hiệu ứng chính {drop:<22} LR chi2={2*(ll_full-lld):7.1f} df={dfree} p={chi2_sf(2*(ll_full-lld), dfree):.4g}")
# power: hiệu ứng tương tác tối thiểu phát hiện được ở ô nhỏ
cells = scope.groupby(["segment", "registration_device"]).d7.size()
print("  cỡ mẫu ô segment x device:", cells.to_dict())
n_small = cells.min()
print("  Với ô n=%d, sai số chuẩn của một tỷ lệ ~%.1fpp; tương phản 2x2 có SE ~%.1fpp -> chỉ phát hiện tương tác > ~%.0fpp (power 80%%)" % (
    n_small, math.sqrt(.25 / n_small) * 100, math.sqrt(4 * .25 / (len(scope) / 4)) * 100, 2.8 * math.sqrt(4 * .25 / (len(scope) / 4)) * 100))

# ----------------------------------------------------------------------------- H9
H("H9. Mục tiêu T12: D7 57%, quay lại D1-6 73%")
for k, lab in (("d7", "D7"), ("r16", "R1-6")):
    s = {m: u[u.reg_month == m][k].dropna() for m in (OCT, NOV)}
    print(f"{lab}: T10={pct(s[OCT].mean(),2)} T11={pct(s[NOV].mean(),2)} -> mục tiêu {'57%' if k=='d7' else '73%'} ≈ quay về T10 (cần +{(0.57 if k=='d7' else 0.73)*100 - s[NOV].mean()*100:.1f}pp)")
# dao động theo tuần ĐK
w = u[u.d7.notna() & (u.reg_date >= START)].copy()
w["wk"] = w.reg_date.dt.to_period("W-SUN").astype(str)
sd = w.groupby("wk").d7.mean()
print("D7 theo tuần ĐK: min %.1f%% max %.1f%% (độ lệch chuẩn %.1fpp) -> 57%% nằm trong dải dao động tuần thường: %s" % (sd.min() * 100, sd.max() * 100, sd.std() * 100, (sd >= .57).sum()))
print("  số tuần ĐK có D7>=57%%: %d/%d (tất cả thuộc tháng: %s)" % ((sd >= .57).sum(), len(sd), [i for i, v in sd.items() if v >= .57]))
w2 = u[u.r16.notna() & (u.reg_date >= START)].copy()
w2["wk"] = w2.reg_date.dt.to_period("W-SUN").astype(str)
s2 = w2.groupby("wk").r16.agg(["mean", "size"])
print("R1-6 theo tuần ĐK:", s2.round(3).to_dict("index"))
# T12 đo được khi nào
print("D7 của cohort ĐK 1-24/12 chỉ đo được sau 31/12; cohort ĐK 25-31/12 sau 7/1/2027. Đề bài yêu cầu mục tiêu 'tháng 12' – cần nêu rõ cohort-tháng nào, mốc đo nào.")
# Tác động mong đợi: cần thêm bao nhiêu user kích hoạt
n12 = 1995
print("Nếu T12 có số ĐK như T11 (%d): nâng D7 từ 51.7%% lên 57%% = thêm ~%d user kích hoạt trong 7 ngày" % (n12, round((0.57 - 0.5169) * n12)))
