# 구글뉴스 RSS 최근 1일 기사 검색. 사용: python3 scripts/gnews.py "검색어1" "검색어2" ...
# 429(요청 과다)가 나면 기다렸다 재시도하고, 실패한 검색어는 건너뛴다.
import sys, time, urllib.request, urllib.parse, urllib.error, re, html, email.utils, datetime as dt

now = dt.datetime.now(dt.timezone.utc)


def fetch(u):
    for wait in (0, 20, 60):
        time.sleep(wait)
        try:
            return urllib.request.urlopen(
                urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read().decode()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
    return None


for q in sys.argv[1:]:
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q + " when:1d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    print("###", q, flush=True)
    try:
        x = fetch(u)
    except Exception as e:
        x = None
    if x is None:
        print("- (검색 실패: 요청 제한)")
        continue
    for it in re.findall(r"<item>(.*?)</item>", x, re.S)[:12]:
        t = html.unescape(re.search(r"<title>(.*?)</title>", it, re.S).group(1))
        l = re.search(r"<link>(.*?)</link>", it).group(1)
        d = email.utils.parsedate_to_datetime(re.search(r"<pubDate>(.*?)</pubDate>", it).group(1))
        if (now - d).total_seconds() < 36 * 3600:
            print(f"- {(d + dt.timedelta(hours=9)):%m-%d %H:%M} {t} | {l}", flush=True)
    time.sleep(2)
