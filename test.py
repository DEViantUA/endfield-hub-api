"""Натисни F5, щоб зберегти картки всіх операторів із відкритими білдами."""

import asyncio
import sys
from pathlib import Path

from endfield_hub_api import AsyncEndfieldClient, HubError, TransportError

UID = "4727743200"
RENDERER = "local"  # "local" — на ПК; "remote" — на сайті.


async def main():
    root = Path(__file__).resolve().parent
    folder = root / "cards" / RENDERER
    from_site = RENDERER == "remote"
    total = 0
    async with AsyncEndfieldClient(
        renderer=RENDERER,
        timeout=90 if from_site else 20,
        png_timeout=60,
        hide_nickname=True,
        hide_uid=True,
        cache_dir=root / ".endfield-cache",
    ) as api:
        if from_site:
            print(f"Запит до WuWaHub для {UID}. Після простою сайт може запускатися близько хвилини…",
                  flush=True)
        else:
            print(f"Завантажую дані з Enka для {UID}, щоб зібрати картки на ПК…", flush=True)
        async for operator_id, image in api.iter_uid_card_images(UID, output_dir=folder):
            total += 1
            print(f"Збережено: {operator_id}.png ({image.width}×{image.height})", flush=True)
    if total:
        print(f"Усього збережено: {total}. Папка: {folder}")
    else:
        print("Для цього UID немає операторів з відкритими білдами.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except TransportError as error:
        if RENDERER == "remote":
            print(f"Не вдалося отримати відповідь від WuWaHub: {error}", file=sys.stderr)
            print('Щоб згенерувати картку на ПК, постав RENDERER = "local".', file=sys.stderr)
        else:
            print(f"Не вдалося отримати дані з Enka: {error}", file=sys.stderr)
    except (HubError, OSError, ValueError) as error:
        print(f"Помилка: {error}", file=sys.stderr)
