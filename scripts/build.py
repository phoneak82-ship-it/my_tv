#!/usr/bin/env python3
"""Сборка итогового M3U из data/curated.tsv.

Жёсткие правила:
  * первые len(MUX1) каналов = 1-й мультиплекс в официальном порядке
  * следующие len(MUX2)      = 2-й мультиплекс в официальном порядке
  * далее           = прочие каналы, сгруппированные по group-title
  * tvg-chno        = сквозная нумерация 1..N
Валидация: состав/порядок мультиплексов, уникальность URL и tvg-id, наличие логотипов.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")

sys.path.insert(0, HERE)
from channels import MUX1_IDS as MUX1, MUX2_IDS as MUX2  # noqa: E402


def load_tsv(path):
    groups, cur = [], None
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#") and not line.startswith("#GROUP"):
            continue
        if line.startswith("#GROUP"):
            cur = {"name": line.split(None, 1)[1].strip(), "items": []}
            groups.append(cur)
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 3:
            raise SystemExit(f"битая строка: {line!r}")
        tid, name, url = parts
        cur["items"].append({"id": tid, "name": name, "url": url, "group": cur["name"]})
    return groups


LOGO_EXTRA = {
    "Russia1Vladikavkaz.ru": "https://cdn.smotrim.ru/photobank/prod/medium/901/583/3.png",
    "Russia24Vladikavkaz.ru": "https://cdn.smotrim.ru/photobank/prod/medium/150/492/17.png",
    # в logos.json у ТНТ самым широким оказался чужой логотип (N-Baltic) — берём корректный
    "TNT.ru": "https://i.imgur.com/T4A6rEI.png",
}


def logos():
    path = os.path.join(DATA, "logos.json")
    if not os.path.exists(path):
        path = os.path.join(DATA, "..", "raw", "logos.json")
    out = {}
    for lg in json.load(open(path, encoding="utf-8")):
        cid = lg.get("channel")
        if not cid or not lg.get("in_use"):
            continue
        if cid not in out or (lg.get("width") or 0) > out[cid][1]:
            out[cid] = (lg["url"], lg.get("width") or 0)
    return {k: v[0] for k, v in out.items()}


def main():
    groups = load_tsv(os.path.join(DATA, "curated.tsv"))
    items = [it for g in groups for it in g["items"]]
    errs = []

    # --- структура мультиплексов
    n1, n2 = len(MUX1), len(MUX2)
    got1 = [it["id"] for it in items[:n1]]
    got2 = [it["id"] for it in items[n1:n1 + n2]]
    if got1 != MUX1:
        errs.append(f"1-й мультиплекс не совпадает:\n  ожидалось {MUX1}\n  получено  {got1}")
    if got2 != MUX2:
        errs.append(f"2-й мультиплекс не совпадает:\n  ожидалось {MUX2}\n  получено  {got2}")
    if groups[0]["name"] != "Мультиплекс 1" or groups[1]["name"] != "Мультиплекс 2":
        errs.append("первые две группы должны называться «Мультиплекс 1» и «Мультиплекс 2»")

    # --- дубликаты
    seen_u, seen_i, seen_n = {}, {}, {}
    for it in items:
        for key, store, what in ((it["url"], seen_u, "URL"), (it["id"], seen_i, "tvg-id"),
                                 (it["name"], seen_n, "имя")):
            if key in store:
                errs.append(f"дубль {what}: {key}")
            store[key] = it["name"]

    # --- обязательные поля
    for it in items:
        if not all(it.values()):
            errs.append(f"пустое поле: {it}")
        if not it["url"].startswith(("http://", "https://")):
            errs.append(f"некорректный URL: {it['url']}")

    if errs:
        print("ОШИБКИ:\n" + "\n".join(errs), file=sys.stderr)
        raise SystemExit(1)

    logo = logos()
    logo.update(LOGO_EXTRA)
    epg_url = os.environ.get(
        "EPG_URL",
        "https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/epg.xml",
    )
    lines = [
        f'#EXTM3U url-tvg="{epg_url}" x-tvg-url="{epg_url}"',
        "# IPTV: 1-й и 2-й мультиплексы РФ + русскоязычные каналы",
        f"# Порядок: 1-й мультиплекс ({n1}) -> 2-й мультиплекс ({n2}) -> тематические группы",
        f"# Группы: " + " -> ".join(f"{g['name']} ({len(g['items'])})" for g in groups),
        "# tvg-chno — сквозная нумерация; tvg-id — идентификаторы iptv-org (для логотипов/EPG)",
        f"# Каналов: {len(items)}",
    ]
    nologo = []
    for i, it in enumerate(items, 1):
        lg = logo.get(it["id"], "")
        if not lg:
            nologo.append(it["id"])
        lines.append(
            f'#EXTINF:-1 tvg-id="{it["id"]}" tvg-chno="{i}" tvg-name="{it["name"]}" '
            f'tvg-logo="{lg}" group-title="{it["group"]}",{it["name"]}'
        )
        lines.append(it["url"])

    out = os.path.join(ROOT, "russia-tv.m3u")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"OK: {out} — каналов {len(items)}")
    print(f"групп: {len(groups)} -> " + ", ".join(f"{g['name']}({len(g['items'])})" for g in groups))
    if nologo:
        print(f"без логотипа ({len(nologo)}): {', '.join(nologo)}")


if __name__ == "__main__":
    main()
