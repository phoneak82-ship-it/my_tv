#!/usr/bin/env python3
"""Единый источник правды: состав и официальный порядок мультиплексов РТРС.

Используется в build.py, validate_m3u.py и candidates.py, чтобы порядок нельзя было
случайно рассинхронизировать между сборкой и проверкой.
"""

MUX1 = [
    ("ChannelOne.ru", "Первый канал"),
    ("Russia1.ru", "Россия-1"),
    ("Match.ru", "Матч ТВ"),
    ("NTV.ru", "НТВ"),
    ("Channel5.ru", "Пятый канал"),
    ("RussiaK.ru", "Россия-К"),
    ("Russia24.ru", "Россия-24"),
    ("Carousel.ru", "Карусель"),
    ("OTR.ru", "ОТР"),
    ("TVCentr.ru", "ТВ Центр"),
]

MUX2 = [
    ("RENTV.ru", "РЕН ТВ"),
    ("STS.ru", "СТС"),
    ("Domashniy.ru", "Домашний"),
    ("TV3.ru", "ТВ-3"),
    ("Friday.ru", "Пятница!"),
    ("Zvezda.ru", "Звезда"),
    ("Mir.ru", "Мир"),
    ("TNT.ru", "ТНТ"),
    ("MuzTV.ru", "Муз-ТВ"),
]

MUX1_IDS = [tid for tid, _ in MUX1]
MUX2_IDS = [tid for tid, _ in MUX2]
