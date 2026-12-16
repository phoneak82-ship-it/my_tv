#!/usr/bin/env python3
"""Собирает локальный XMLTV-гид для russia-tv.m3u.

Источник по умолчанию: https://doas.top/epg.xml.gz (зеркало iptvx.one/EPGX).
Источник отдаёт ID вида `pervy`, `rossia1`, `match-tv`, а в плейлисте ID
iptv-org (`ChannelOne.ru`, `Russia1.ru`, ...). Поэтому ID переписываются
по таблице data/epg-map.tsv.

Примеры:
  python3 scripts/build_epg.py
  python3 scripts/build_epg.py --source /tmp/epg.xml.gz --out epg.xml
  python3 scripts/build_epg.py --validate epg.xml
"""
from __future__ import annotations

import argparse
import copy
import gzip
import io
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_SOURCE_URL = "https://doas.top/epg.xml.gz"
DEFAULT_MAP = os.path.join(ROOT, "data", "epg-map.tsv")
DEFAULT_PLAYLIST = os.path.join(ROOT, "russia-tv.m3u")
DEFAULT_OUT = os.path.join(ROOT, "epg.xml")
DEFAULT_REPORT = os.path.join(ROOT, "epg-report.txt")
CACHE = os.path.join(ROOT, "data", "cache", "epg-source.xml.gz")
UA = "my-tv-epg/1.0 (+https://github.com/phoneak82-ship-it/my_tv)"


def parse_playlist(path: str) -> list[dict]:
    items: list[dict] = []
    cur: dict | None = None
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if line.startswith("#EXTINF"):
                attrs = dict(re.findall(r'([a-z0-9-]+)="([^"]*)"', line))
                attrs["title"] = line.rsplit(",", 1)[-1]
                cur = attrs
            elif line and not line.startswith("#") and cur is not None:
                items.append(cur)
                cur = None
    return items


def load_map(path: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("\t")]
            if len(parts) < 2:
                raise SystemExit(f"битая строка в {path}: {line!r}")
            tvg_id, source_id = parts[0], parts[1]
            if tvg_id == "tvg-id":  # заголовок
                continue
            mapping[tvg_id] = source_id
    return mapping


def parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    m = re.match(r"(\d{14})\s*([+-]\d{4})?$", value.strip())
    if not m:
        return None
    dt = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    off = m.group(2)
    if off:
        sign = 1 if off[0] == "+" else -1
        tz = timezone(sign * timedelta(hours=int(off[1:3]), minutes=int(off[3:5])))
    else:
        tz = timezone.utc
    return dt.replace(tzinfo=tz)


def download(url: str, dest: str) -> str:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    print(f"скачиваю {url}")
    with urllib.request.urlopen(req, timeout=180) as src, open(dest, "wb") as out:
        while True:
            chunk = src.read(1024 * 256)
            if not chunk:
                break
            out.write(chunk)
    print(f"скачано: {dest} ({os.path.getsize(dest) / 1024 / 1024:.1f} МБ)")
    return dest


def open_xml(path: str):
    """Открывает .xml/.xml.gz и возвращает файловый объект с распакованным XML."""
    fh = open(path, "rb")
    magic = fh.read(2)
    fh.seek(0)
    if magic == b"\x1f\x8b":
        return gzip.GzipFile(fileobj=fh)
    return fh


def text(el: ET.Element | None) -> str:
    return (el.text or "").strip() if el is not None else ""


def build(args: argparse.Namespace) -> int:
    playlist = parse_playlist(args.playlist)
    mapping = load_map(args.map)
    order = {it["tvg-id"]: i for i, it in enumerate(playlist)}
    playlist_by_id = {it["tvg-id"]: it for it in playlist}
    source_ids = set(mapping.values())
    source_to_tvg = {v: k for k, v in mapping.items()}

    if args.source:
        source_path = args.source
    else:
        source_path = download(args.source_url, CACHE)

    now = datetime.now(timezone.utc)
    lo = now - timedelta(hours=args.before_hours)
    hi = now + timedelta(hours=args.after_hours)

    src_channels: dict[str, dict] = {}
    programmes: list[ET.Element] = []
    seen_prog: set[tuple] = set()
    total_src = 0
    skipped_old = 0

    with open_xml(source_path) as fh:
        for _event, el in ET.iterparse(fh, events=("end",)):
            tag = el.tag.split("}")[-1]
            if tag == "channel":
                cid = el.get("id")
                if cid in source_ids:
                    names = [text(d) for d in el.findall("display-name") if text(d)]
                    icon = el.find("icon")
                    src_channels[cid] = {
                        "names": names,
                        "icon": icon.get("src") if icon is not None else "",
                    }
                el.clear()
            elif tag == "programme":
                total_src += 1
                cid = el.get("channel")
                tvg_id = source_to_tvg.get(cid or "")
                if tvg_id:
                    start = parse_dt(el.get("start"))
                    stop = parse_dt(el.get("stop"))
                    if start and stop and stop > lo and start < hi:
                        title = text(el.find("title"))
                        key = (tvg_id, el.get("start"), el.get("stop"), title)
                        if key not in seen_prog:
                            seen_prog.add(key)
                            p = ET.Element(
                                "programme",
                                {
                                    "start": el.get("start", ""),
                                    "stop": el.get("stop", ""),
                                    "channel": tvg_id,
                                },
                            )
                            for child in el:
                                if child.tag.split("}")[-1] in {
                                    "title", "sub-title", "desc", "category",
                                    "episode-num", "rating", "icon", "country",
                                    "language", "date", "star-rating",
                                }:
                                    p.append(copy.deepcopy(child))
                            programmes.append(p)
                    else:
                        skipped_old += 1
                el.clear()

    # каналы только для тех, у кого есть маппинг; порядок — как в плейлисте
    channels: list[ET.Element] = []
    counts: dict[str, int] = {it["tvg-id"]: 0 for it in playlist}
    for it in playlist:
        tvg_id = it["tvg-id"]
        src_id = mapping.get(tvg_id)
        if not src_id:
            continue
        meta = src_channels.get(src_id, {})
        ch = ET.Element("channel", {"id": tvg_id})
        ET.SubElement(ch, "display-name").text = it.get("title") or tvg_id
        logo = it.get("tvg-logo") or meta.get("icon") or ""
        if logo:
            ET.SubElement(ch, "icon", {"src": logo})
        channels.append(ch)

    for p in programmes:
        counts[p.get("channel", "")] = counts.get(p.get("channel", ""), 0) + 1

    programmes.sort(key=lambda p: (order.get(p.get("channel", ""), 9999), p.get("start", "")))
    root = ET.Element(
        "tv",
        {
            "generator-info-name": "my_tv build_epg.py",
            "generator-info-url": "https://github.com/phoneak82-ship-it/my_tv",
        },
    )
    for c in channels:
        root.append(c)
    for p in programmes:
        root.append(p)

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tree.write(out, encoding="utf-8", xml_declaration=True)
    gz_path = out + ".gz"
    with open(out, "rb") as src, gzip.open(gz_path, "wb", compresslevel=9) as dst:
        while True:
            chunk = src.read(1024 * 256)
            if not chunk:
                break
            dst.write(chunk)

    missing = [it for it in playlist if it["tvg-id"] not in mapping]
    no_prog = [it for it in playlist if mapping.get(it["tvg-id"]) and counts.get(it["tvg-id"], 0) == 0]
    report = [
        f"источник: {source_path}",
        f"окно: {lo.isoformat()} .. {hi.isoformat()}",
        f"каналов в плейлисте: {len(playlist)}",
        f"каналов с маппингом: {len(channels)}",
        f"каналов с передачами: {sum(1 for v in counts.values() if v)}",
        f"передач в выходном файле: {len(programmes)}",
        f"передач источника: {total_src}, отброшено по окну: {skipped_old}",
    ]
    if missing:
        report.append("без маппинга: " + ", ".join(it["tvg-id"] for it in missing))
    if no_prog:
        report.append("маппинг есть, но нет передач: " + ", ".join(it["tvg-id"] for it in no_prog))
    report.append("")
    report.append("по каналам:")
    for it in playlist:
        tid = it["tvg-id"]
        report.append(f'{it.get("tvg-chno", "?"):>3} {it.get("title", tid)[:34]:34s} {counts.get(tid, 0):4d}  {mapping.get(tid, "—")}')
    text_report = "\n".join(report) + "\n"
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write(text_report)
    print(text_report, end="")
    print(f"записано: {out} ({os.path.getsize(out) / 1024 / 1024:.2f} МБ)")
    print(f"записано: {gz_path} ({os.path.getsize(gz_path) / 1024 / 1024:.2f} МБ)")

    if len(channels) < args.min_channels:
        print(f"ОШИБКА: каналов с маппингом {len(channels)} < {args.min_channels}", file=sys.stderr)
        return 1
    if len(programmes) < args.min_programmes:
        print(f"ОШИБКА: передач {len(programmes)} < {args.min_programmes}", file=sys.stderr)
        return 1
    return 0


def validate(args: argparse.Namespace) -> int:
    playlist = parse_playlist(args.playlist)
    mapping = load_map(args.map)
    tree = ET.parse(args.validate)
    root = tree.getroot()
    channels = root.findall("channel")
    ids = [c.get("id") for c in channels]
    dup = len(ids) - len(set(ids))
    prog = root.findall("programme")
    counts: dict[str, int] = {}
    bad_channel = 0
    now = datetime.now(timezone.utc)
    current = 0
    for p in prog:
        cid = p.get("channel", "")
        counts[cid] = counts.get(cid, 0) + 1
        if cid not in set(ids):
            bad_channel += 1
        s, e = parse_dt(p.get("start")), parse_dt(p.get("stop"))
        if s and e and s <= now <= e:
            current += 1
    no_prog = [it["tvg-id"] for it in playlist if mapping.get(it["tvg-id"]) and not counts.get(it["tvg-id"])]
    print(f"XML: {args.validate}")
    print(f"каналов: {len(ids)}; уникальных: {len(set(ids))}; дублей: {dup}")
    print(f"передач: {len(prog)}; текущих: {current}; с неизвестным channel: {bad_channel}")
    print(f"каналов с передачами: {sum(1 for it in playlist if counts.get(it['tvg-id']))}/{len(playlist)}")
    if no_prog:
        print("без передач: " + ", ".join(no_prog))
    errors = []
    if dup:
        errors.append(f"дубли channel id: {dup}")
    if bad_channel:
        errors.append(f"programme с неизвестным channel: {bad_channel}")
    if len(ids) < args.min_channels:
        errors.append(f"каналов {len(ids)} < {args.min_channels}")
    if len(prog) < args.min_programmes:
        errors.append(f"передач {len(prog)} < {args.min_programmes}")
    if current == 0:
        errors.append("нет ни одной текущей передачи")
    if errors:
        print("ОШИБКИ: " + "; ".join(errors), file=sys.stderr)
        return 1
    print("OK")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Сборка XMLTV для russia-tv.m3u")
    ap.add_argument("--source", help="локальный epg.xml/epg.xml.gz (иначе скачать)")
    ap.add_argument("--source-url", default=DEFAULT_SOURCE_URL)
    ap.add_argument("--map", default=DEFAULT_MAP)
    ap.add_argument("--playlist", default=DEFAULT_PLAYLIST)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--report", default=DEFAULT_REPORT)
    ap.add_argument("--before-hours", type=float, default=12)
    ap.add_argument("--after-hours", type=float, default=48)
    ap.add_argument("--min-channels", type=int, default=50)
    ap.add_argument("--min-programmes", type=int, default=500)
    ap.add_argument("--validate", metavar="EPG_XML", help="только проверить готовый XML")
    args = ap.parse_args()
    if args.validate:
        return validate(args)
    return build(args)


if __name__ == "__main__":
    raise SystemExit(main())
