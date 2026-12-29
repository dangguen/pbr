# 구글뉴스 RSS 최근 기사 검색. 사용: python3 scripts/gnews.py "검색어1" "검색어2" ...
# 요청 과다(429)는 기다렸다 재시도하고, 실패한 검색어는 실패로 표시한다.
import sys, time, urllib.request, urllib.parse, urllib.error, re, html, email.utils, datetime as dt
from concurrent.futures import ThreadPoolExecutor

now = dt.datetime.now(dt.timezone.utc)


def one(q):
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:1d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    x = None
    for wait in (0, 10, 25):
        time.sleep(wait)
        try:
            x = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode()
            break
        except Exception:
            continue
    out = [f"### {q}"]
    if x is None:
        return "\n".join(out + ["- (검색 실패)"])
    for it in re.findall(r"<item>(.*?)</item>", x, re.S)[:10]:
        t = html.unescape(re.search(r"<title>(.*?)</title>", it, re.S).group(1))
        l = re.search(r"<link>(.*?)</link>", it).group(1)
        d = email.utils.parsedate_to_datetime(re.search(r"<pubDate>(.*?)</pubDate>", it).group(1))
        if (now - d).total_seconds() < 30 * 3600:
            out.append(f"- {(d + dt.timedelta(hours=9)):%m-%d %H:%M} {t} | {l}")
    return "\n".join(out)


with ThreadPoolExecutor(3) as ex:
    for r in ex.map(one, sys.argv[1:]):
        print(r, flush=True)
