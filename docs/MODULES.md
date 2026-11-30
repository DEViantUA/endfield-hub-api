# Модулі Endfield Hub SDK

[Публічні методи й приклади](API.md). Застосункам варто імпортувати символи
з `endfield_hub_api`. Модулі з префіксом `_` документовані для супроводу;
їхні сигнатури можуть змінюватися незалежно від публічного API.

| Модуль або каталог | Що робить | Приклад використання |
| --- | --- | --- |
| `endfield_hub_api/__init__.py` | Точка входу: експортує клієнти, тип режиму, адресу, версію та винятки. | `from endfield_hub_api import AsyncEndfieldClient, __version__` |
| `async_client.py` | HTTPX, публічні вітрини, JSON, картки, сесії й обробка ZIP; Async `local/remote/auto`. | `await api.download_uid_cards(uid, "cards")`; [довідник методів](API.md). |
| `client.py` | Синхронний клієнт на urllib, спільні типи, обробка API-помилок і декодування PNG. | `EndfieldClient().get_uid_card_png(uid)`; [довідник методів](API.md). |
| `_cache.py` | Обмежений кеш: у пам’яті та, за `cache_dir`, на диску. Запис через тимчасовий файл. | `AsyncEndfieldClient(cache_dir=".endfield-cache")`. |
| `_local_render.py` | Валідує білд, замінює URL артів локальними ресурсами, запускає Canvas у Chromium. Повторно використовує один браузер і сторінку в клієнті. | `await api.render_card_png(build, renderer="local")`. |
| `_offline/__init__.py` | Пакет для знімка Endfield. Вебзапити для читання знімка не потрібні. | Дані доступні через `preview_build(..., renderer="local")`. |
| `_offline/catalog.py` | Читає таблиці, нормалізує білди, формує картки, калькулює прокачування і виробничі ланцюги. | `catalog.build_card(catalog.normalize_build(build))` у внутрішньому коді. |
| `_offline/loadout_stats.py` | Розрахунок статів та джерел модифікаторів, межі рангів есенції. | `calculate_loadout_stats(card)["values"]["attack"]`. |
| `_offline/enka.py` | Приводить публічний payload Enka до схеми `endfield.enka.v1`; підставляє відомі ігрові ID. | `normalize_profile(uid, raw_enka_json)` для локальної тестової фікстури. |
| `_offline/artwork.py` | Маніфест і шляхи артів оператора з прив’язкою до ревізії джерела. | `operator_art("chr_0036_jsspsi")["splash"]`. |
| `_offline/labels.py` | Таблиці локалізацій порталу. | `STRINGS["uk"]["weapon"]`. |
| `_offline/data/` | JSON: оператори, зброя, екіпірування, сети, матеріали, вороги, рецепти, ефекти, Enka ID й метадані. | `catalog.table("operators")["chr_0036_jsspsi"]`. |
| `_offline/card_assets.json`, `_offline/art/` | Відповідність між джерелами зображень і локальними WebP. | Локальний рендер знаходить іконку чи арт за ключем з каталогу. |
| `_offline/web/` | Копії Canvas-модулів сайту. | `render_card_png` використовує ці модулі для офлайн PNG. |

## Внутрішні функції Python

У таблицях нижче `c` — `endfield_hub_api._offline.catalog`, `op` —
запис оператора, `build` — його білд, а `card` — повний запис картки.

| Функція або клас | Приклад та результат |
| --- | --- |
| `table(kind)` | `c.table("operators")` читає таблицю; для операторів повертає мапу за ID. |
| `integer(value, field, low, high)` | `c.integer(80, "level", 1, 90)` повертає `80` або піднімає `Invalid`. |
| `text(value, field, limit)` | `c.text(" Si ", "title", 80)` повертає нормалізований рядок. |
| `object_value(value, field)` | `c.object_value({"level": 80}, "build")` перевіряє об’єкт JSON. |
| `entity(kind, value, field, optional=False)` | `c.entity("operators", "chr_0036_jsspsi", "operator_id")` перевіряє ID у таблиці та дістає його запис. |
| `name(entry, lang="en")` | `c.name(op, "uk")` вибирає локалізоване ім’я. |
| `index(kind)` | `c.index("weapons")[:3]` повертає короткі записи для списку. |
| `phase_at(level)` | `c.phase_at(80)` визначає фазу просування для рівня. |
| `normalize_loadout(raw, op)` | `c.normalize_loadout({"level": 80}, op)` підставляє типові значення, перевіряє екіпірування. |
| `normalize_build(raw)` | `c.normalize_build(build)` перевіряє весь білд, включно з командою й параметрами шаблону. |
| `level_values(entity_row, level)` | `c.level_values(op, 80)` обчислює значення статів на рівні 80. |
| `weapon_curve(weapon)` | `c.weapon_curve(c.table("weapons")["wpn_claym_0018"])` повертає криву характеристик зброї. |
| `build_card(build)` | `c.build_card(c.normalize_build(build))` збирає повні дані картки. |
| `level_plan(kind, item_id, start, target)` | `c.level_plan("operators", "chr_0036_jsspsi", 60, 90)` розраховує ресурси для рівнів. |
| `recipes_by_output()` | `c.recipes_by_output().get("item_iron_cmpt")` читає індекс рецептів за продуктом. |
| `factory_plan(raw)` | `c.factory_plan({"item_id": "item_iron_cmpt", "per_minute": 60})` розраховує виробничий план. |
| `Invalid(field, code="invalid_value")` | Виняток валідації, наприклад `c.Invalid("level")`. SDK перетворює його на `APIError` із полем. |
| `weapon_rank_bounds(weapon, build)` | `weapon_rank_bounds(card["weapon"], build)` визначає межі рангів ефектів зброї. |
| `calculate_loadout_stats(card)` | `calculate_loadout_stats(card)["terms"]` повертає складові кожного стата. |
| `ids()` (`_offline/enka.py`) | `enka.ids()` відкриває таблицю відповідності ID Enka до каталогу. |
| `normalize_profile(uid, data)` | `enka.normalize_profile("1000000000", raw)["operators"]` перетворює тестовий payload на вітрину SDK. |
| `EnkaError(code, status, retry_after=None)` | Внутрішній статус провайдера, наприклад `EnkaError("enka_private", 404)`. |
| `operator_art(operator_id)` | `operator_art("chr_0036_jsspsi")` повертає джерела splash і широкого портрета. |
| `local_card_data(build, template=None)` | `local_card_data(build, "panorama")` повертає нормалізовані офлайн-дані. |
| `SiteCanvas(browser_path=None)` | Внутрішній життєвий цикл браузера; зазвичай створюється самим асинхронним клієнтом. |
| `SiteCanvas.render(build, *, template, lang, compact, scale, nickname="", uid="")` | `await canvas.render(build, template="panorama", lang="uk", compact=False, scale=1)` повертає PNG-байти. |
| `SiteCanvas.aclose()` | `await canvas.aclose()` закриває цей браузер і його драйвер. |
| `PublicPngCache(ttl, directory)`, `PublicArchiveCache(ttl, directory)` | `cache = PublicPngCache(300, None)` створює кеш PNG лише в пам’яті; клас архівів використовує окрему папку. |
| `cache.put(key, data)`, `cache.get(key)` | Для ключа SHA-256 записує байти і повертає їх до закінчення TTL; після закінчення повертає `None`. |

Допоміжні символи з початковим `_` (приватні HTTP-обгортки, кеш-ключі,
ZIP-валідатор і маршрути Chromium) використовуються лише всередині SDK.

## Canvas JavaScript

| Файл | Роль у збереженні PNG |
| --- | --- |
| `card.mjs` | `renderCardPNG` будує модель, завантажує зображення й експортує Canvas. |
| `card-scene.mjs` | Розкладка та малювання Talos. |
| `expedition-scene.mjs` | Розкладка та малювання Expedition. |
| `panorama-model.mjs` | Склад і модель широкої картки. |
| `panorama-scene.mjs` | Розкладка та малювання Panorama. |
| `panorama-motion.mjs` | Інтерактивні ефекти прев’ю Panorama, імпортується сценою. |
| `game-icons.mjs` | Атлас вбудованих SVG-значків. |
| `loadout-stats.mjs` | Розрахунок характеристик, спільний з клієнтським Canvas. |
| `ui.mjs` | Мова, форматування і допоміжні операції інтерфейсу. |
| `wiki.mjs` | Підписи ефектів і рангів, які потрібні моделі картки. |

## Файли для розробки

- `test.py` — запустити з F5 і зберегти всі доступні PNG за UID.
- `examples/` — запуск і [готові результати](../examples/README.md).
- `tests/` — клієнтські сценарії HTTP, кешу, ZIP, приватності та Canvas.
  `python -m unittest discover -s tests -v`.
- `scripts/bundle_offline.py` і `scripts/bundle_site_cards.py` — оновлення знімка
  даних і артів. Використовуються в контексті репозиторію порталу за
  `sdk/python/scripts/`; звичайна збірка цього пакета використовує вже
  підготовлений знімок.
- `upload_pypi.py` — перевірка релізних файлів і, за явного `--repository`,
  завантаження через Twine; [інструкція](PUBLISHING.md).
