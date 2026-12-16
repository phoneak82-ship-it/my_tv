#!/usr/bin/env python3
"""Строит резервный плейлист: те же каналы, но альтернативные URL.

Нужен, когда основной поток в russia-tv.m3u перестал работать: в резервном файле
для каждого канала лежат дополнительные зеркала с тем же tvg-id / tvg-chno.

Отбор: только домены (без голых IP), только http(s), без подписей/токенов
(token=, wmsAuthSign=, ?s=, ?sign=, e=<unixtime> — они протухают),
и без потоков, которые ffmpeg не смог декодировать (data/playcheck.json).

Дополнительно подмешиваются ручные зеркала из scripts/extras.py — для каналов, где
автоматический пул не даёт постоянного рабочего ≥720p (например, Первый канал,
у которого единственный 1080p-источник живёт на токене mediavitrina на ~7 дней).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extras import extras  # noqa: E402
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")


def parse(path):
    out, cur = [], None
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("#EXTINF"):
            cur = dict(re.findall(r'([a-z0-9-]+)="([^"]*)"', line))
            cur["title"] = line.rsplit(",", 1)[-1]
        elif line and not line.startswith("#") and cur is not None:
            cur["url"] = line
            out.append(cur)
            cur = None
    return out


def main():
    main_entries = parse(os.path.join(ROOT, "russia-tv.m3u"))
    ranked = json.load(open(os.path.join(DATA, "ranked.json"), encoding="utf-8"))
    logo_path = os.path.join(DATA, "logos.json")
    if not os.path.exists(logo_path):
        logo_path = os.path.join(DATA, "..", "raw", "logos.json")
    logo = {}
    for lg in json.load(open(logo_path, encoding="utf-8")):
        if lg.get("in_use") and lg.get("channel"):
            logo.setdefault(lg["channel"], lg["url"])

    epg_url = os.environ.get(
        "EPG_URL",
        "https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/epg.xml",
    )
    lines = [f'#EXTM3U url-tvg="{epg_url}" x-tvg-url="{epg_url}"',
             "# Резервные потоки для russia-tv.m3u (те же tvg-id / tvg-chno)",
             "# Использовать, только если основной поток из russia-tv.m3u не работает"]
    # потоки, которые ffmpeg не декодирует (AES-128/DRM-ключ недоступен), не берём
    pc_path = os.path.join(DATA, "playcheck.json")
    blocked = set()
    if os.path.exists(pc_path):
        blocked = {u for u, r in json.load(open(pc_path, encoding="utf-8")).items()
                   if not r.get("ok")}
    n = 0
    for e in main_entries:
        cid, used = e["tvg-id"], e["url"]
        # ручные зеркала всегда первыми — они постоянные (без подписей) и работают
        # даже для каналов, которых нет в ranked.json (например, региональных)
        manual = [u for u, _ in extras(cid)]
        d = ranked.get(cid)
        auto = [] if not d else [c["url"] for c in d.get("candidates", [])
                   if c["url"] != used and not c.get("grey") and c["url"] not in blocked
                   and not re.search(r"(token=|wmsAuthSign=|[?&]s=|[?&]sign=|[?&]e=\d{9,})", c["url"])
                   and not re.match(r"^https?://\d{1,3}(\.\d{1,3}){3}", c["url"])]
        alts = manual + [a for a in auto if a not in manual]
        for alt in alts[:3]:
            n += 1
            lines.append(
                f'#EXTINF:-1 tvg-id="{cid}" tvg-chno="{e["tvg-chno"]}" '
                f'tvg-name="{e["title"]} [резерв]" tvg-logo="{logo.get(cid, "")}" '
                f'group-title="{e["group-title"]} (резерв)",{e["title"]} [резерв]'
            )
            lines.append(alt)

    out = os.path.join(ROOT, "russia-tv-backup.m3u")
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"OK: {out} — резервных потоков: {n}")


if __name__ == "__main__":
    main()
