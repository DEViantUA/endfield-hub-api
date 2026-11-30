[English](README.en.md) · **Українська**

![Endfield Hub API — Python SDK для Arknights: Endfield](docs/images/endfield-hub-api.png)

# Endfield Hub API

Python SDK для **Arknights: Endfield**. За UID відкритої вітрини можна отримати білди операторів, завантажити їхні картки у PNG або відкрити окрему картку як зображення Pillow. Якщо білд уже збережено у JSON, картку можна згенерувати офлайн.

[Сайт Endfield Hub](https://wuwahub.onrender.com/endfield/home) · [HTTP API](https://wuwahub.onrender.com/endfield/api) · [Пакет на PyPI](https://pypi.org/project/endfield-hub-api/) · [Довідник Python SDK](docs/API.md) · [Приклади](examples/README.md)

## Встановлення

Потрібен **Python 3.10 або новіший**. Щоб установити версію, описану в цьому README, виконай:

```bash
python -m pip install "endfield-hub-api==0.3.2"
python -c "from importlib.metadata import version; print(version('endfield-hub-api'))"
```

Друга команда має вивести `0.3.2`. У Windows можна замінити `python` на `py`, а в Linux або macOS — на `python3`.

Для роботи з вихідним кодом і прикладами склонуй репозиторій та встанови SDK у віртуальне середовище:

```bash
git clone https://github.com/DEViantUA/endfield-hub-api.git
cd endfield-hub-api
python -m venv .venv
```

| Система | Встановлення з локального коду |
| --- | --- |
| Windows PowerShell | `& .\.venv\Scripts\python.exe -m pip install -e .` |
| Linux або macOS | `.venv/bin/python -m pip install -e .` |

Для наступних команд використовуй Python із цього середовища. Для встановлення з PyPI достатньо першого блоку.

## Завантажити картки за UID

```python
import asyncio
from endfield_hub_api import AsyncEndfieldClient

async def main():
    async with AsyncEndfieldClient(
        renderer="remote",
        timeout=90,
        png_timeout=60,
        hide_nickname=True,
        hide_uid=True,
        cache_dir=".endfield-cache",
    ) as api:
        files = await api.download_uid_cards("4727743200", "cards")
        for operator_id, path in files.items():
            print(operator_id, path)

asyncio.run(main())
```

Підстав UID своєї відкритої вітрини замість демонстраційного. Або запусти `test.py`: зміни `UID` і `RENDERER` на початку файлу. Результат —
окремий PNG для кожного оператора з доступним білдом. Прихований профіль або
оператор без опублікованого білда не дасть картки. `cards/` — вихідна папка,
вона не потрапляє у Git.

| `renderer` | Звідки беруться дані та PNG |
| --- | --- |
| `remote` | Запити до Endfield Hub, Chromium на сервері. Груповий експорт використовує ZIP з кількома картками, якщо сайт його підтримує; інакше PNG приходять по одному. |
| `local` | Публічний UID читається з Enka; картку малює локальний Chromium за шаблонами сайту. Із готовим JSON білда PNG можна отримати офлайн. |
| `auto` | Спочатку сайт. У разі збою пошуку чи рендера SDK може звернутися до Enka і намалювати картку локально. |

Для локального режиму SDK знаходить Chrome/Edge на Windows або Chromium
від Playwright. Якщо браузера немає:

```bash
python -m playwright install --only-shell chromium
python examples/render_build.py examples/si-build.json --out out
```

На Linux також можуть знадобитися системні бібліотеки Chromium; дивись
[інструкцію Playwright](https://playwright.dev/python/docs/browsers#install-system-dependencies).
Можна задати `ENDFIELD_BROWSER_PATH` або `browser_path=...`, якщо браузер встановлено окремо.

Для бота тримай один `AsyncEndfieldClient` протягом роботи застосунку.
`search_uid` дає список доступних білдів, а `get_uid_card_image(uid, operator_id)`
рендерить тільки обрану картку. Із `get_uid_card_png` можна відправляти байти
одразу, без тимчасового файлу. Використовуй `EndfieldClient` для синхронного
скрипта, якщо потрібен тільки API сайту.


## Переглянути результат

Ось той самий білд Si, згенерований SDK у двох шаблонах. Відкрий зображення, щоб роздивитися спорядження та характеристики.

| Panorama | Компактний Talos |
| --- | --- |
| [![Картка Si у шаблоні Panorama](examples/output/si-panorama.png)](examples/output/si-panorama.png) | [![Картка Si у компактному шаблоні Talos](examples/output/si-talos-compact.png)](examples/output/si-talos-compact.png) |

Щоб відтворити ці картки з [готового JSON білда](examples/si-build.json), встанови Chromium за інструкцією вище та запусти з кореня репозиторію:

```bash
python examples/render_build.py examples/si-build.json --template panorama --out out/panorama
python examples/render_build.py examples/si-build.json --template talos --compact --out out/talos
```

У кожній папці з’являться PNG картки та JSON із даними оператора. Для роботи з живою вітриною є [скрипти для списку операторів, однієї картки й групового експорту](examples/README.md).

## Документація та ліцензія

- [Методи SDK та їхні аргументи](docs/API.md)
- [Модулі SDK](docs/MODULES.md) і [історія змін](CHANGELOG.md)
- [Збірка дистрибутива](docs/PUBLISHING.md)
- Авторський код SDK та документація поширюються за [ліцензією MIT](LICENSE). Джерела даних і права на ігрові ілюстрації, іконки та сторонні матеріали описано в [NOTICE.md](NOTICE.md).
