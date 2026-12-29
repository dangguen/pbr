"""뉴스·지표 이벤트에 대한 종목/업종 주가 반응 검증.
사용: python3 scripts/event_study.py factor            # 유가·금리·환율·SOX 급변일 평균 초과수익률
      python3 scripts/event_study.py 2026-03-03 [...]  # 특정일(한국 거래일) 업종·종목 반응
초과수익률 = 종목 등락률 - 코스피 등락률. *표는 |t|>=2(통계적으로 의미 있는 편). 가격은 야후파이낸스(액면분할 반영, 배당 미반영), 최근 며칠이 비면 네이버로 보충.
"""
import sys, json, csv, os, math, statistics as st, urllib.request, urllib.parse, datetime as dt, bisect, time
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
UNI = list(csv.DictReader(open(os.path.join(HERE, "universe.csv"), encoding="utf-8")))


def hist(sym, rng="2y"):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval=1d"
    for i in range(3):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
            r = r["chart"]["result"][0]
            tz = ZoneInfo(r["meta"]["exchangeTimezoneName"])
            return {dt.datetime.fromtimestamp(t, tz).date(): c
                    for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c}
        except Exception as e:
            err = e
            time.sleep(1 + i)
    print(f"(시세 실패 {sym}: {err})", file=sys.stderr)
    return {}


def naver(sym):
    """야후가 최근 한국 종가를 늦게 올릴 때 쓰는 네이버 일별 종가."""
    path = f"index/{ {'^KS11': 'KOSPI', '^KQ11': 'KOSDAQ'}[sym]}" if sym[0] == "^" else f"stock/{sym[:6]}"
    u = f"https://m.stock.naver.com/api/{path}/price?pageSize=10&page=1"
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
        return {dt.date.fromisoformat(x["localTradedAt"][:10]): float(x["closePrice"].replace(",", "")) for x in j}
    except Exception as e:
        print(f"(네이버 시세 실패 {sym}: {e})", file=sys.stderr)
        return {}


def fill_kr(sym, p):
    """야후 마지막 날짜 이후만 네이버로 채운다."""
    last = max(p, default=dt.date.min)
    p.update({d: c for d, c in naver(sym).items() if d > last})
    return p


def rets(p, absolute=False):
    d = sorted(p)
    return {d[i]: (p[d[i]] - p[d[i - 1]]) if absolute else (p[d[i]] / p[d[i - 1]] - 1) * 100 for i in range(1, len(d))}


def load():
    syms = [u["코드"] for u in UNI] + ["^KS11", "BZ=F", "CL=F", "^TNX", "KRW=X", "^SOX"]
    def get(x):
        p = hist(x)
        return fill_kr(x, p) if x.endswith((".KS", ".KQ")) or x == "^KS11" else p
    with ThreadPoolExecutor(8) as ex:
        return dict(zip(syms, ex.map(get, syms)))


def sector_mean(vals):
    g = {}
    for u, v in vals:
        if v is not None:
            g.setdefault(u["업종"], []).append(v)
    return {k: st.mean(v) for k, v in g.items()}


def factor(P):
    k = rets(P["^KS11"]); kd = sorted(k)
    R = {u["코드"]: rets(P[u["코드"]]) for u in UNI}

    def next_kr(days):  # 미국장 T일 → 한국 다음 거래일
        out = {}
        for d, v in days.items():
            i = bisect.bisect_right(kd, d)
            if i < len(kd) and (kd[i] - d).days <= 5:
                out[kd[i]] = out.get(kd[i], 0) + v
        return out
    # 선물 월물 교체로 생기는 가짜 급등락을 거르기 위해 WTI·브렌트가 같은 방향일 때 작은 쪽 변동률을 쓴다
    b, w = rets(P["BZ=F"]), rets(P["CL=F"])
    oil = next_kr({d: min(b[d], w[d], key=abs) for d in b if d in w and b[d] * w[d] > 0})
    sox = next_kr(rets(P["^SOX"]))
    y10 = next_kr({d: v * 100 for d, v in rets(P["^TNX"], True).items()})
    fx = {d: v for d, v in rets(P["KRW=X"]).items() if d in k}
    C = [("유가 +4%↑ 다음날", oil, lambda v: v >= 4), ("유가 -4%↓ 다음날", oil, lambda v: v <= -4),
         ("美10년 +7bp↑ 다음날", y10, lambda v: v >= 7), ("美10년 -7bp↓ 다음날", y10, lambda v: v <= -7),
         ("원화약세 +0.8%↑ 당일", fx, lambda v: v >= .8), ("원화강세 -0.8%↓ 당일", fx, lambda v: v <= -.8),
         ("SOX +3%↑ 다음날", sox, lambda v: v >= 3), ("SOX -3%↓ 다음날", sox, lambda v: v <= -3)]
    print(f"기간 {kd[0]} ~ {kd[-1]}, 거래일 {len(kd)}")
    for name, s, f in C:
        days = [d for d in k if d in s and f(s[d])]
        print(f"\n## {name}: {len(days)}일, 코스피 평균 {st.mean(k[d] for d in days):+.2f}%")
        # 업종 일별 초과수익 → 평균, t값, 이긴 날 비율
        rows = []
        for sec in dict.fromkeys(u["업종"] for u in UNI):
            codes = [u["코드"] for u in UNI if u["업종"] == sec]
            x = []
            for d in days:
                v = [R[c][d] - k[d] for c in codes if d in R[c]]
                if v:
                    x.append(st.mean(v))
            if len(x) > 5:
                m = st.mean(x); sd = st.stdev(x)
                rows.append((m, sec, m / (sd / math.sqrt(len(x))), sum(a > 0 for a in x) / len(x) * 100))
        rows.sort(reverse=True)
        for m, sec, t, w in rows:
            print(f"{'*' if abs(t) >= 2 else ' '} {sec}\t{m:+.2f}%p\tt={t:+.1f}\t이긴날 {w:.0f}%")


def event(P, day):
    d0 = dt.date.fromisoformat(day)
    k = P["^KS11"]; kd = sorted(k); i = bisect.bisect_left(kd, d0)
    if i >= len(kd) or kd[i] != d0:
        print(day, "거래일 아님"); return
    def r(p, a, b):
        return (p[b] / p[a] - 1) * 100 if a in p and b in p else None
    a, b, c = kd[i - 1], kd[i], kd[min(i + 4, len(kd) - 1)]
    v = [(u, r(P[u["코드"]], a, b), r(P[u["코드"]], a, c)) for u in UNI]
    v = [x for x in v if x[1] is not None]
    s1 = sector_mean([(u, x) for u, x, _ in v]); s5 = sector_mean([(u, y) for u, _, y in v])
    print(f"\n# {day} 코스피 {r(k, a, b):+.1f}% (5일 {r(k, a, c):+.1f}%)")
    o = sorted(s1, key=s1.get, reverse=True)
    print("업종↑", ", ".join(f"{x} {s1[x]:+.1f}({s5.get(x, float('nan')):+.1f})" for x in o[:8]))
    print("업종↓", ", ".join(f"{x} {s1[x]:+.1f}({s5.get(x, float('nan')):+.1f})" for x in o[:-8:-1]))
    v.sort(key=lambda x: -x[1])
    print("종목↑", ", ".join(f"{u['종목']} {x:+.1f}" for u, x, _ in v[:9]))
    print("종목↓", ", ".join(f"{u['종목']} {x:+.1f}" for u, x, _ in v[:-9:-1]))


if __name__ == "__main__":
    P = load()
    for a in sys.argv[1:] or ["factor"]:
        factor(P) if a == "factor" else event(P, a)
