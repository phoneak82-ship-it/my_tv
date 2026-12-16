#!/usr/bin/env python3
"""Ручные резервные потоки: официально подтверждённые зеркала, которых нет в pool.

Нужны там, где автоматический пул (iptv-org / Free-TV) не даёт рабочего ≥720p или
где единственный источник держится на протухающем токене. Резервные потоки проверяются
вручную через playcheck.play()/maxres.max_res(); основной плейлист проверяет validate_m3u.py.

Формат списка: {tvg-id: [(url, комментарий), ...]}
"""
EXTRA = {
    # Официальный DASH плеера 1tv.ru. HLS того же канала (`mobdrm.1tv.ru/...`) отдаёт
    # 403 для не-браузерных клиентов, а `hls-live2` на 1internet.tv — только 360p;
    # этот DASH без подписи (?e= не нужен) и играет с 360p до 720p. Единственный
    # постоянный резерв к mediavitrina (у которой токен живёт ~7 дней).
    "ChannelOne.ru": [
        ("https://cdn03.1internet.tv/dash-live2/streams/1tv-dvr/1tvdash.mpd",
         "офиц. плеер 1tv.ru (DASH, без подписи)"),
    ],
    # Прямой 1080p-вариант «Осетия-Ирыстон» уже основной; 576p — постоянный резерв,
    # master-плейлист у источника нестабилен и в резерв не годится.
    "OsetiyaIryston.ru": [
        ("https://osir.mediacdn.ru/cdn/osetia/tracks-v2a1/mono.ts.m3u8?filter.tracks=v1v2v3a1",
         "офиц. CDN, резерв 576p"),
    ],
}


def extras(cid):
    return EXTRA.get(cid, [])