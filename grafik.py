#!/usr/bin/env python3
# trades.log'daki saatlik SKOR bloklarından hesap başına gerçekleşmiş K/Z çizgi grafiği -> grafik.html (stdlib, SVG).
import re, os, html

D = os.path.dirname(os.path.abspath(__file__))
HEAD = re.compile(r"^(\d\d-\d\d \d\d:\d\d):\d\d === SKOR .*BTC (\d+) \| al-ve-tut: ([+-]?\d+\.\d+)\$")
ROW = re.compile(r"^\S+ \S+   (\S+ \S+)\s+([+-]\d+\.\d+)\$  işlem\s+(\d+)")


def parse(lines):
    times, series, cur = [], {}, False
    for l in lines:
        if m := HEAD.match(l):
            times.append(m[1])
            series.setdefault("al-ve-tut", {})[m[1]] = float(m[3])
            cur = True
        elif cur and (m := ROW.match(l)):
            series.setdefault(m[1], {})[times[-1]] = float(m[2])
        else:
            cur = False
    return times, series


def svg(times, series, W=1100, H=560, P=60, R=230):  # R = sağda açıklama alanı
    vals = [v for s in series.values() for v in s.values()] + [0]
    lo, hi = min(vals), max(vals)
    hi, lo = hi + 1, lo - 1
    X = lambda i: P + i * (W - P - R) / max(1, len(times) - 1)
    Y = lambda v: H - P - (v - lo) * (H - 2 * P) / (hi - lo)
    cols = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#42d4f4", "#f032e6", "#bfef45",
            "#fabed4", "#469990", "#9a6324", "#800000", "#aaaaaa"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" style="background:#111;font:12px monospace">',
           f'<line x1="{P}" x2="{W - R}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#666" stroke-dasharray="4"/>',
           f'<text x="5" y="{Y(0) + 4:.1f}" fill="#999">0$</text>',
           f'<text x="5" y="{Y(hi) + 12:.1f}" fill="#999">{hi:+.0f}$</text><text x="5" y="{Y(lo):.1f}" fill="#999">{lo:+.0f}$</text>']
    step = max(1, len(times) // 8)
    for i in range(0, len(times), step):
        out.append(f'<text x="{X(i) - 30:.1f}" y="{H - P + 18}" fill="#999">{times[i][-5:] if i else times[i]}</text>')
    last = lambda s: s[times[-1]] if times and times[-1] in s else 0
    order = sorted(series, key=lambda k: -last(series[k]))
    for n, k in enumerate(order):
        s, c = series[k], "#ffffff" if k == "al-ve-tut" else cols[n % len(cols)]
        pts = " ".join(f"{X(i):.1f},{Y(s[t]):.1f}" for i, t in enumerate(times) if t in s)
        dash = ' stroke-dasharray="6 3"' if k == "al-ve-tut" else ""
        out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2"{dash}/>')
        out.append(f'<text x="{W - R + 15}" y="{20 + 16 * n}" fill="{c}">{html.escape(k)} {last(s):+.2f}$</text>')
    return "\n".join(out + ["</svg>"])


assert parse(["11-28 19:21:31 === SKOR 19:21 BTC 59430 | al-ve-tut: -29.13$",
              "11-28 19:21:31   bollinger 1h              +6.11$  işlem   1  kazanma %100  maxDD %0.0"])[1] == \
    {"al-ve-tut": {"11-28 19:21": -29.13}, "bollinger 1h": {"11-28 19:21": 6.11}}

if __name__ == "__main__":
    times, series = parse(open(os.path.join(D, "trades.log"), encoding="utf-8").read().splitlines())
    page = (f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="600"><title>BTC paper K/Z</title>'
            f'<body style="background:#111;color:#ddd;font-family:monospace"><h3>BTC paper — hesap başına gerçekleşmiş K/Z ($, 2000$ başlangıç; '
            f'açık pozisyon dahil değil; kesikli beyaz = al-ve-tut) | son: {times[-1] if times else "-"}</h3>{svg(times, series)}</body>')
    open(os.path.join(D, "grafik.html"), "w", encoding="utf-8").write(page)
    print(f"{len(times)} saat, {len(series)} çizgi -> grafik.html")
