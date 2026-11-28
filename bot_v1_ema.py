#!/usr/bin/env python3
# BTC PAPER bot (gerçek emir YOK): 15m EMA20/50 kesişim, long-only, 2xATR stop, 3xATR hedef, %1 risk, %3 günlük max kayıp.
import json, re, time, urllib.request, datetime as dt, os

URL = "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=15m&limit=200"
START, RISK, FEE, MAXDD = 2000.0, 0.01, 0.001, 0.03
D = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(D, "trades.log")
END = dt.datetime.now().replace(hour=11, minute=0, second=0, microsecond=0)
if END <= dt.datetime.now():
    END += dt.timedelta(days=1)


def ema(xs, n):
    k, e, out = 2 / (n + 1), xs[0], []
    for x in xs:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def atr(h, l, c, n=14):
    tr = [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
    return sum(tr[-n:]) / n


def size(eq, entry, stop):
    return min(eq * RISK / (entry - stop), eq * 0.99 / entry)  # risk bazlı, kaldıraçsız tavan


def log(m):
    line = f"{dt.datetime.now():%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


say = log  # kullanıcı: ses yok, sadece terminal/log

FEEDS = ["https://www.coindesk.com/arc/outboundfeeds/rss/", "https://cointelegraph.com/rss"]
BAD = re.compile(r"hack|exploit|ban|crash|plunge|liquidat|sec sues|lawsuit|insolven|bankrupt|outage|halt|sell-?off|dump", re.I)
seen = set()


def news_block():
    # shortcut: anahtar kelime filtresi (0 token), LLM duygu analizi değil; isabet düşükse LLM'e geç
    hits = []
    for u in FEEDS:
        try:
            x = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla"}), timeout=15).read().decode("utf-8", "ignore")
        except Exception as e:
            log(f"haber hatası {u} {e}")
            continue
        for t in re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", x)[2:25]:
            if t not in seen:
                seen.add(t)
                log(f"haber: {t}")
                if BAD.search(t) and re.search(r"bitcoin|btc|crypto|binance|exchange|fed", t, re.I):
                    hits.append(t)
    return hits


assert abs(size(2000, 50000, 49000) - 0.02) < 1e-9  # $20 risk / $1000 stop
assert size(2000, 100000, 99990) <= 2000 * 0.99 / 100000
assert BAD.search("Exchange hacked") and not BAD.search("Bitcoin rallies")
assert abs(ema([1, 1, 1], 5)[-1] - 1) < 1e-12

eq, pos, last_bar = START, None, None
news_until, news_next = dt.datetime.min, dt.datetime.min


def close(px, why):
    global eq, pos
    q, entry = pos["q"], pos["entry"]
    pnl = q * (px - entry) - FEE * q * (entry + px)
    eq += pnl
    say(f"Paper satış {why}. Fiyat {px:.0f}. Kar zarar {pnl:+.2f} dolar. Bakiye {eq:.2f}")
    pos = None


log(f"başladı, bitiş {END:%H:%M}, bakiye {eq}")
while dt.datetime.now() < END:
    try:
        k = json.load(urllib.request.urlopen(URL, timeout=15))
    except Exception as e:
        log(f"veri hatası {e}")
        time.sleep(60)
        continue
    now = dt.datetime.now()
    if now >= news_next:
        news_next = now + dt.timedelta(hours=1)
        if hits := news_block():
            news_until = now + dt.timedelta(hours=1)
            log(f"NEGATİF HABER -> 1 saat yeni giriş yok: {hits}")
    px = float(k[-1][4])  # canlı (kapanmamış) mum
    k = k[:-1]  # sinyal sadece kapanmış mumlardan
    h, l, c = ([float(x[i]) for x in k] for i in (2, 3, 4))
    e20, e50, a = ema(c, 20), ema(c, 50), atr(h, l, c)
    new_bar = k[-1][0] != last_bar
    last_bar = k[-1][0]
    if pos:
        if px <= pos["stop"]:
            close(px, "stop")
        elif px >= pos["tp"]:
            close(px, "hedef")
        elif new_bar and e20[-1] < e50[-1]:
            close(px, "trend döndü")
    elif new_bar and dt.datetime.now() >= news_until and eq > START * (1 - MAXDD) and e20[-2] <= e50[-2] and e20[-1] > e50[-1]:
        stop = px - 2 * a
        q = size(eq, px, stop)
        pos = {"q": q, "entry": px, "stop": stop, "tp": px + 3 * a}
        say(f"Paper alış. BTC {px:.0f}. Miktar {q:.4f}. Stop {stop:.0f}. Hedef {pos['tp']:.0f}")
    time.sleep(60)

if pos:
    close(px, "sabah kapanış")
say(f"Gece bitti. Bakiye {eq:.2f} dolar, toplam {eq - START:+.2f}")
