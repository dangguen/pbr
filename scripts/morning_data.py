"""아침 브리핑용 시세 스냅샷. 사용: python3 scripts/morning_data.py
각 값 옆에 '기준일'을 찍는다. 기준일이 최근 거래일이 아니면 휴장 또는 지연이다.
주의: WTI·브렌트·천연가스 등 선물은 월물 교체일에 등락률이 실제와 다르게 튄다. 유가 등락률은 기사로 확인할 것.
"""
import event_study as es
from concurrent.futures import ThreadPoolExecutor

S = [("다우", "^DJI"), ("S&P500", "^GSPC"), ("나스닥", "^IXIC"), ("필라델피아반도체", "^SOX"), ("VIX", "^VIX"),
     ("엔비디아", "NVDA"), ("마이크론", "MU"), ("한국 ETF(EWY)", "EWY"),
     ("미 10년물 금리(%)", "^TNX"), ("달러인덱스", "DX-Y.NYB"), ("원/달러", "KRW=X"), ("엔/달러", "JPY=X"),
     ("WTI", "CL=F"), ("브렌트", "BZ=F"), ("천연가스", "NG=F"), ("금", "GC=F"), ("구리", "HG=F"), ("밀", "ZW=F"),
     ("비트코인", "BTC-USD"), ("상해종합", "000001.SS"), ("닛케이", "^N225"), ("코스피", "^KS11"), ("코스닥", "^KQ11")]

if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex:
        H = list(ex.map(lambda x: es.fill_kr(x[1], es.hist(x[1], "1mo")) if x[1] in ("^KS11", "^KQ11") else es.hist(x[1], "1mo"), S))
    print("| 지표 | 값 | 전일비 | 5거래일 | 기준일(현지) |\n|---|---|---|---|---|")
    for (n, s), p in zip(S, H):
        d = sorted(p)
        if len(d) < 6:
            print(f"| {n} | 실패 | | | |"); continue
        a, b, w = p[d[-1]], p[d[-2]], p[d[-6]]
        if s == "^TNX":
            print(f"| {n} | {a:.2f} | {(a-b)*100:+.1f}bp | {(a-w)*100:+.1f}bp | {d[-1]} |")
        else:
            print(f"| {n} | {a:,.2f} | {(a/b-1)*100:+.2f}% | {(a/w-1)*100:+.2f}% | {d[-1]} |")
