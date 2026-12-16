#!/usr/bin/env python3
"""Обновляет token-ссылки official mediavitrina (Первый, Пятый, РЕН, СТС, Домашний, ТВ Центр).

Сайты вещателей (5-tv.ru, ren.tv, ctc.ru, domashniy.ru, tvc.ru) отдают эфир через
player.mediavitrina.ru → balancer. HLS там с AES-128, ключ открытый, но в URL лежит
подпись `token=...`, живущая ~7 дней. Balancer выдаёт новый токен без авторизации.

  python3 scripts/refresh_vitrina.py            # обновить ссылки в data/curated.tsv
  python3 scripts/refresh_vitrina.py --check    # только показать срок жизни токенов

После обновления: python3 scripts/build.py && python3 scripts/build_backup.py
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CURATED = os.path.join(ROOT, "data", "curated.tsv")

API = ("https://media.mediavitrina.ru/balancer/v3/{path}/streams.json"
       "?player_referer_hostname=player.mediavitrina.ru&egress_version_id={egress}")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")

# tvg-id -> (путь balancer, egress_version_id, канал)
VITRINA = {
    "ChannelOne.ru": ("1tv/1tvch", 18450093, "Первый канал"),
    "Channel5.ru": ("tv5/5tv", 18450093, "Пятый канал"),
    "RENTV.ru": ("nmg/rentv", 18450095, "РЕН ТВ"),
    "STS.ru": ("ctc/ctc", 18450251, "СТС"),
    "Domashniy.ru": ("dom/domashniy", 18450249, "Домашний"),
    "TVCentr.ru": ("default_2026/tvc", 18451393, "ТВ Центр"),
}


def fetch(path, egress, timeout=30):
    req = urllib.request.Request(
        API.format(path=path, egress=egress),
        headers={"User-Agent": UA, "Referer": "https://player.mediavitrina.ru/",
                 "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    hls = (d.get("hls") or [None])[0]
    if not hls:
        raise RuntimeError(f"balancer вернул пустой hls: {d.get('error') or d}")
    return hls


def ttl(url):
    """Сколько секунд осталось до истечения подписи (поле token=v2.<key>.<iv>.<exp>.<sig>)."""
    m = re.search(r"token=(?:[^.?]+[\.]){3}(\d{10})[\.]", url)
    if not m:
        return None
    import time
    return int(m.group(1)) - int(time.time())


def alive(url, timeout=45):
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin",
           "-rw_timeout", "15000000", "-i", url, "-frames:v", "1", "-f", "null", "-"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "timeout"
    err = (p.stderr or "").strip().splitlines()
    last = err[-1] if err else ""
    bad = ("Unable to open key file", "Server returned 4", "Server returned 5")
    ok = p.returncode == 0 and not any(b in last for b in bad)
    return ok, "" if ok else (last[:100] or f"rc={p.returncode}")


def main():
    check_only = "--check" in sys.argv
    lines = open(CURATED, encoding="utf-8").read().splitlines(keepends=True)
    idx = {}
    for i, line in enumerate(lines):
        if "|" in line and not line.startswith("#"):
            idx[line.split("|")[0]] = i

    changed, failed = 0, 0
    for tid, (path, egress, name) in VITRINA.items():
        try:
            url = fetch(path, egress)
        except Exception as e:                                   # noqa: BLE001
            print(f"FAIL {name:14s} balancer: {str(e)[:90]}")
            failed += 1
            continue
        left = ttl(url)
        ok, err = alive(url)
        state = "OK  " if ok else "DEAD"
        days = f"{left/86400:.1f} дн" if left else "?"
        print(f"{state} {name:14s} токен {days:>8s}  {url.split('?')[0]}")
        if not ok:
            print(f"     {err}")
            failed += 1
            continue
        if check_only:
            continue
        i = idx.get(tid)
        if i is None:
            print(f"     нет строки {tid} в curated.tsv — пропуск")
            continue
        parts = lines[i].rstrip("\n").split("|")
        if len(parts) != 3:
            continue
        if parts[2] == url:
            continue
        parts[2] = url
        lines[i] = "|".join(parts) + "\n"
        changed += 1

    if check_only:
        return 0 if not failed else 1
    if changed:
        open(CURATED, "w", encoding="utf-8").write("".join(lines))
    print(f"обновлено ссылок: {changed}; ошибок: {failed}")
    if changed:
        print("дальше: python3 scripts/build.py && python3 scripts/build_backup.py")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
