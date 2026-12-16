# my_tv

Русскоязычный IPTV-плейлист: 1-й и 2-й мультиплексы РФ, Северная Осетия, кино, сериалы, спорт.

## Готовые ссылки

| Что | URL |
|---|---|
| Плейлист | `https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/russia-tv.m3u` |
| Резервный плейлист | `https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/russia-tv-backup.m3u` |
| EPG | `https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/epg.xml` |
| EPG (gzip) | `https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/epg.xml.gz` |
| Отчёт по EPG | `https://raw.githubusercontent.com/phoneak82-ship-it/my_tv/gh-pages/epg-report.txt` |

Вставляй в плеер (TiviMate, OTT Navigator, IPTV Smarters, Kodi) ссылку на плейлист. EPG можно указать отдельно — ту же ссылку `epg.xml`.

## Состав

- **57 каналов**, 11 групп.
- Мультиплекс 1 — 10 каналов, мультиплекс 2 — 9 (без религиозного «Спас»).
- Региональные — только Северная Осетия: Россия 1. Владикавказ, Россия 24. Владикавказ, Осетия-Ирыстон.
- Кино/сериалы: «Смотрим 100%», Невский, Пёс, Первый отдел, Скорая помощь, Шеф, Балабол, 5 минут тишины.
- EPG есть для **52 из 57** каналов. Без гида: Россия 1. Владикавказ, Россия 24. Владикавказ, 5 минут тишины, Универ ТВ, FON TV.

## Автообновление

GitHub Actions запускается каждые 12 часов (`23 */12 * * *`) и вручную через **Actions → Update playlist and EPG → Run workflow**.

Что делает workflow:

1. обновляет токены mediavitrina (Первый, Пятый, РЕН, СТС, Домашний, ТВ Центр);
2. пересобирает `russia-tv.m3u` и `russia-tv-backup.m3u`;
3. скачивает актуальный EPG с `https://doas.top/epg.xml.gz`;
4. перемаппивает ID по `data/epg-map.tsv` на `tvg-id` плейлиста;
5. проверяет XML и публикует всё в ветку `gh-pages`.

## Локальная сборка

```bash
python3 scripts/refresh_vitrina.py   # необязательно, обновить токены
python3 scripts/build.py
python3 scripts/build_backup.py
python3 scripts/build_epg.py
python3 scripts/build_epg.py --validate epg.xml
```

`build_epg.py` без аргументов скачивает источник в `data/cache/` и пишет `epg.xml`, `epg.xml.gz`, `epg-report.txt`.

## Источники

- Потоки — официальные CDN/сайты вещателей; отбор и проверка описаны в исходном проекте.
- EPG — публичный агрегатор EPGX/iptvx (`doas.top`), с перемаппингом ID.
- Логотипы — iptv-org / официальные CDN.

## Ограничения

- GitHub raw кэширует файлы несколько минут; после обновления подожди 5–10 минут.
- Если mediavitrina заблокирует IP GitHub Actions, токены не обновятся; плейлист останется с предыдущими токенами до следующего запуска.
- Расписание GitHub Actions может отключиться после долгой неактивности репозитория — тогда запусти workflow вручную.
