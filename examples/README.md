# Приклади та вихідні файли

Запускати з кореня репозиторію після встановлення пакета.

| Приклад | Команда | Що створюється |
| --- | --- | --- |
| Оператори за UID | `python examples/list_operators.py 4727743200 --output out/operators.json` | JSON зі списком доступних білдів, без полів облікового запису. |
| Одна картка з сайту | `python examples/get_card.py 4727743200 --operator chr_0036_jsspsi --renderer remote --hide-uid --hide-nickname --output si.png --json si.json` | Один PNG і повний JSON картки. |
| Картки за UID | `python examples/get_cards.py 4727743200 cards --renderer remote --hide-uid --hide-nickname` | PNG на кожного доступного оператора. |
| Білд офлайн | `python examples/render_build.py examples/si-build.json --out out` | `out/chr_0036_jsspsi.png` та `out/chr_0036_jsspsi.json`. Потрібен Chromium. |

Готові файли в `output/`:

| Файл | Що містить |
| --- | --- |
| [`si-panorama.png`](output/si-panorama.png) | PNG, згенерований локальним Canvas SDK із `si-build.json`. |
| [`si-talos-compact.png`](output/si-talos-compact.png) | Той самий білд у вузькому шаблоні Talos. |
| [`si-card-data.json`](output/si-card-data.json) | Повний JSON `endfield.card.v1` з `preview_build`. |
| [`si-stats.json`](output/si-stats.json) | Значення з `loadout_stats.values`, зручні для бота або таблиці. |
| [`demo-showcase.json`](output/demo-showcase.json) | Приклад `endfield.enka.v1`: демонстраційний профіль, доступні білди та персонаж без білда. |
| [`demo-operators.json`](output/demo-operators.json) | Список доступних операторів, відібраних із демо-вітрини. |
| [`demo-zip-manifest.json`](output/demo-zip-manifest.json) | Приклад службового файлу `manifest.json` у серверному ZIP. |

Вихідні PNG не показують UID та нікнейм. Розміри можуть залежати від шаблону,
кількості блоків і масштабу. Вигаданий UID у демо-вітрині слугує лише
для прикладу формату; для запиту вибирай UID відкритої вітрини.
