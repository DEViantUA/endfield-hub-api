# Довідник Endfield Hub API 0.3.2

[Встановлення](../README.md) · [Модулі](MODULES.md) · [Файли результатів](../examples/README.md)

## Клієнти

`AsyncEndfieldClient(...)` — асинхронний HTTP-клієнт. Методи в таблицях
викликаються з `await`, методи `iter_…` — через `async for`. `async with`
закриває HTTP-сесії та локальний браузер після використання.

```python
import asyncio
from endfield_hub_api import AsyncEndfieldClient, Renderer

mode: Renderer = "remote"

async def main():
    async with AsyncEndfieldClient(renderer=mode, hide_uid=True, hide_nickname=True,
                                   timeout=90, png_timeout=60) as api:
        latest = await api.catalog()
        print(latest["version"])

asyncio.run(main())
```

`EndfieldClient(...)` — синхронний клієнт. Ті самі методи працюють через
сайт: прибери `await`, заміни `async for` на `for`; не передавай
`renderer`, `browser_path` або тестові транспорти. Для грубої обробки помилок
підійде той самий клас `HubError`.

```python
from endfield_hub_api import EndfieldClient

api = EndfieldClient(lang="en", hide_uid=True, hide_nickname=True)
print(api.list_catalog("operators", limit=3)["total"])
```

| Параметр конструктора | Призначення та приклад |
| --- | --- |
| `base_url` | Адреса кореня порталу; `base_url="http://localhost:5000"` для локального сервера. `BASE_URL` — типовий HTTPS origin Endfield Hub. Не додавай `/api/endfield/v1`. |
| `lang` | `"uk"` (типово), `"en"`, `"ja"` — мова карток і оголошень. |
| `timeout`, `png_timeout` | Ліміти мережевих запитів у секундах. Async за замовчуванням `12, 12`; Sync `60, 75`. Для Render: `timeout=90, png_timeout=60`. ZIP у Async використовує більший із двох лімітів. |
| `hide_nickname`, `hide_uid` | Приховують відповідне поле на картці незалежно; типово `False`. Ці параметри не редагують JSON профілю. |
| `renderer` | Async: `"auto"` (типово), `"remote"`, `"local"`; див. [режими](../README.md#завантажити-картки-за-uid). |
| `png_retries` | Максимум повторів після допустимої відповіді 429 з `Retry-After` у серверному режимі. `0` — без повторів; Async типово `2`, Sync `5`. |
| `profile_cache_ttl`, `card_cache_ttl` | Максимальний TTL профілю й PNG (секунди); типово `60` і `300`. `0` вимикає відповідний кеш. Свіжий повний ZIP кешується до 30 с і враховує обидва ліміти. |
| `cache_dir` | `".endfield-cache"` додає дисковий кеш до кешу в пам’яті. |
| `browser_path` | Async: явний шлях до Chrome/Edge/Chromium для локального Canvas. Альтернатива: `ENDFIELD_BROWSER_PATH`. |
| `trust_env` | Async: чи враховувати системні proxy/сертифікати в HTTPX. Типово `True`. |
| `hub_transport`, `enka_transport` | Async: необов’язкові HTTPX-транспорти, наприклад `httpx.MockTransport(handler)` у тестах. |

`aclose()` (Async) закриває клієнт, коли його життєвим циклом
керує бот. Після цього створи новий клієнт перед наступними запитами.
Виклик: `await api.aclose()`.

## Вітрини, акаунти й JSON

У прикладах нижче `api` — відкритий клієнт, `uid = "4727743200"`,
`operator_id = "chr_0036_jsspsi"`, а `build_id` і `login` — реальні ідентифікатори
порталу. Демо JSON у репозиторії використовує вигаданий UID. UID гри, акаунт
порталу й ID конкретного білда — різні ідентифікатори.

| Метод | Приклад | Результат |
| --- | --- | --- |
| `search_uid(uid, *, source="enka", refresh=False, renderer=None)` | `p = await api.search_uid(uid, refresh=True)` | Для Enka: `p["profile"]`, `p["operators"]`, `ttl`. Для порталу: `p["items"]`. `operators[i]["build"] is None` означає, що є лише інформація про оператора. |
| `search_profiles(*, uid=None, nickname=None)` | `await api.search_profiles(nickname="Demo")` | `{"items": [...]} ` з профілями порталу. Передай рівно один параметр пошуку. |
| `get_profile(login)` | `(await api.get_profile(login))["profile"]` | Публічний профіль за логіном порталу, якщо доступний. |
| `account()` | `session = await api.account()` | Стан поточної сесії та дані для захищених запитів. |
| `login(identity, password)` | `await api.login(identity, getpass())` | Починає сесію порталу. `identity` — логін або e-mail. Імпортуй `getpass` з однойменного модуля, щоб не зберігати пароль у коді. |
| `logout()` | `await api.logout()` | Завершує сесію поточного клієнта. |
| `my_profile()` | `(await api.my_profile())["profile"]` | Власний профіль Endfield; потрібна сесія порталу. |
| `set_profile(*, uid="", nickname="", region="")` | `await api.set_profile(uid=uid, nickname="Demo", region="asia")` | Оновлює `profile`; потрібна сесія. Регіон: `asia`, `americas_europe`, `china` або порожній. Передай всі поля, які хочеш залишити в профілі. |
| `request_json(path, *, method="GET", params=None, body=None, auth=False)` | `await api.request_json("/catalog/operators", params={"limit": 2})` | Словник з довільної JSON-точки SDK. Передавай шлях відносно `/api/endfield/v1`, параметри окремо. `auth=True` додає CSRF для захищеного запису; спочатку увійди. |

```python
profile = await api.search_uid(uid)
available = {
    row["operator"]["id"]: row["operator"]["name"]
    for row in profile["operators"]
    if row["build"] is not None
}
print(available)
```

Повний приклад: [`demo-showcase.json`](../examples/output/demo-showcase.json).

## Білди

У таблиці `build` — словник, наприклад
`{"operator_id": "chr_0036_jsspsi", "level": 90, "promotion": 4}`.
Розгорнуті поля зброї, навичок та екіпірування є в
[`si-build.json`](../examples/si-build.json).

| Метод | Приклад | Результат або дія |
| --- | --- | --- |
| `list_builds(*, uid, operator_id, q, login, collection, sort, offset, limit)` | `page = await api.list_builds(operator_id=operator_id, sort="popular", limit=5)` | Сторінка `items`. Фільтри необов’язкові; типово `collection="public"`, `sort="newest"`, `offset=0`, `limit=24`. Для `mine` та `saved` потрібна сесія. |
| `iter_builds(**filters)` | `async for row in api.iter_builds(login=login): print(row["id"])` | Ітератор записів через кілька сторінок каталогу білдів. Приймає ті самі фільтри. |
| `get_build(build_id)` | `saved = await api.get_build(build_id)` | `saved["item"]` — запис, `saved["card"]` — повний JSON картки. Приватний білд доступний власнику. |
| `preview_build(build, *, renderer=None)` | `card = await api.preview_build(build, renderer="local")` | Валідує білд і повертає `endfield.card.v1` без збереження. Локальний режим не потребує мережі. |
| `create_build(build, *, published=False)` | `new_id = (await api.create_build(build))["item"]["id"]` | Створює білд у порталі й повертає `item`. За замовчуванням приватний; потрібна сесія. |
| `update_build(build_id, build, *, published=None)` | `await api.update_build(new_id, {**build, "title": "Si demo"})` | Замінює дані власного білда, повертає `item`. `None` лишає попередній стан публікації. |
| `delete_build(build_id)` | `await api.delete_build(new_id)` | Видаляє створений тестовий білд і повертає `{"ok": true}`. Потрібна сесія власника. |
| `set_like(build_id, enabled=True)` | `await api.set_like(build_id, enabled=True)` | Ставить або знімає вподобання; повертає оновлений `item`. |
| `set_bookmark(build_id, enabled=True)` | `await api.set_bookmark(build_id, enabled=False)` | Додає або прибирає збережений білд зі списку акаунта; повертає `item`. |
| `get_uid_card_data(uid, operator_id=None, *, source="enka", template=None, renderer=None)` | `card = await api.get_uid_card_data(uid, operator_id)` | JSON картки та `card["loadout_stats"]["values"]`, якщо дані доступні. Без ID бере перший відкритий білд. |
| `create_build_from_uid(uid, operator_id, *, template="panorama", title=None, published=False)` | `await api.create_build_from_uid(uid, operator_id, title="Si import")` | Зберігає публічний білд Enka на власний акаунт і повертає `item`. |

Див. готовий [`si-card-data.json`](../examples/output/si-card-data.json) і
короткий [`si-stats.json`](../examples/output/si-stats.json).

## Рендер і запис PNG

Спільні параметри: `template="panorama"`, `"talos"` або `"expedition"`;
`compact=True` — вузький макет; `scale=2` — подвоєні розміри, типово `1`.
`hide_nickname` і `hide_uid` можна перевизначити на один виклик.
`renderer=...` — тільки Async. Одиничні методи приймають `output`
і пишуть у вже наявну папку; групові — `output_dir` і створюють її за потреби.
`source="hub"` бере білди порталу; `source="enka"` — публічну вітрину.
`limit=0` у групових викликах дає порожній результат.

| Метод | Приклад | Результат |
| --- | --- | --- |
| `render_card_png(build, **options)` | `png = await api.render_card_png(build, renderer="local", output="demo.png")` | `bytes` для довільного білда; записує файл, якщо задано `output`. |
| `render_card_image(build, **options)` | `img = await api.render_card_image(build, template="talos", compact=True)` | Завантажений `PIL.Image.Image` з довільного білда. |
| `get_build_png(build_id, **options)` | `data = await api.get_build_png(build_id)` | PNG-байти білда, збереженого на порталі. |
| `get_build_image(build_id, **options)` | `img = await api.get_build_image(build_id)` | Pillow-зображення білда з порталу. |
| `get_uid_card_png(uid, operator_id=None, **options)` | `data = await api.get_uid_card_png(uid, operator_id, hide_uid=True)` | PNG-байти вибраного або першого доступного оператора. |
| `get_uid_card_image(uid, operator_id=None, **options)` | `(await api.get_uid_card_image(uid, operator_id)).save("si.png")` | Pillow-зображення одного оператора. |
| `iter_uid_cards_png(uid, **options)` | `async for op, png in api.iter_uid_cards_png(uid): print(op, len(png))` | Ітератор пар `(operator_id, PNG bytes)`. |
| `get_uid_cards_png(uid, **options)` | `cards = await api.get_uid_cards_png(uid, limit=2)` | `dict[str, bytes]` з доступними PNG. |
| `download_uid_cards(uid, output_dir, **options)` | `paths = await api.download_uid_cards(uid, "cards", renderer="remote")` | Записує окремий PNG на кожного оператора і повертає `dict[str, Path]`. |
| `iter_uid_card_images(uid, **options)` | `async for op, image in api.iter_uid_card_images(uid): print(op, image.size)` | Ітератор пар `(operator_id, PIL.Image.Image)`. |
| `get_uid_card_images(uid, **options)` | `images = await api.get_uid_card_images(uid, output_dir="cards")` | `dict[str, PIL.Image.Image]`; за потреби також записує файли. |

В отриманому Pillow-зображенні `image.info.get("endfield.renderer_engine") == "site-canvas"`
позначає локальний рендер. Пакетний режим Async `remote` видає картки після
завантаження чергового ZIP, який містить до чотирьох PNG. Старі версії сервера
повертають профіль і окремі PNG. `remote` не запускає браузер на ПК.

## Каталог, ресурси та стан API

| Метод | Приклад | Результат |
| --- | --- | --- |
| `catalog()` | `(await api.catalog())["counts"]` | Метадані знімка, його версія й лічильники категорій. |
| `list_catalog(kind, *, q=None, filter_by=None, offset=0, limit=60)` | `await api.list_catalog("operators", q="Si", limit=5)` | `items`, `total`, `offset`, `limit`. Групи: `operators`, `weapons`, `gear`, `items`, `enemies`, `recipes`. |
| `get_catalog_item(kind, item_id)` | `await api.get_catalog_item("operators", operator_id)` | Окремий об’єкт за внутрішнім ID. |
| `materials(kind, item_id, *, start=1, target=90)` | `await api.materials("operators", operator_id, start=60, target=90)` | План покращення: XP, валюта, матеріали. |
| `banners()` | `print(await api.banners())` | Знімок банерів і календар порталу. |
| `announcements(*, region="asia")` | `await api.announcements(region="americas_europe")` | Список оголошень з джерелом; можливий резервний знімок. |
| `openapi()` | `spec = await api.openapi()` | OpenAPI схеми розгорнутого сервера. |

## Класи, винятки та константи

| Символ | Коли використовувати | Приклад |
| --- | --- | --- |
| `HubError` | Базовий виняток SDK; ним можна перехопити всі стани нижче. | `except HubError as error: print(error)` |
| `APIError` | Сервер повернув помилку. Атрибути: `status_code`, `code`, `payload`, `field`, `retry_after`. | `except APIError as error: print(error.status_code, error.code)` |
| `TransportError` | З’єднання або відповідь перевищили ліміт часу, виникла помилка мережі. | `except TransportError: print("Сервер не відповів")` |
| `ProtocolError` | Відповідь має неправильний формат або ZIP не пройшов валідацію. | `except ProtocolError as error: print(error)` |
| `LocalRenderError` | Немає доступного Chromium, локальних ресурсів або сталася помилка Canvas. | `except LocalRenderError: print("Перевір встановлення Chromium")` |
| `BASE_URL`, `__version__` | Типова адреса порталу й версія встановленого SDK. | `from endfield_hub_api import BASE_URL, __version__` |
| `Renderer` | Тип для вибору режиму. | `mode: Renderer = "remote"` |

Типові коди Enka: `enka_private`, `enka_not_found`, `enka_rate_limited`.
`operator_build_not_found` означає, що для вибраного оператора немає
публічного білда. `ValueError` позначає помилкові аргументи, `OSError`
може вказувати на недоступний шлях для запису.

## HTTP без SDK

Документація сервера: [Endfield Hub API](https://wuwahub.onrender.com/endfield/api).
Базовий шлях — `/api/endfield/v1`.

```
GET /api/endfield/v1/enka/uid/4727743200
GET /api/endfield/v1/enka/uid/4727743200/cards.zip?limit=4&hide_uid=1&hide_nickname=1
```

У ZIP імена карток мають вигляд `<operator_id>.png`. Якщо
`manifest.json → next_offset` не дорівнює `null`, передай це число в
наступному `offset`. Для сумісності SDK запитує той самий UID-шлях з
`format=cards.zip` і приймає обидві відповіді: JSON зі старого сайту або ZIP.
