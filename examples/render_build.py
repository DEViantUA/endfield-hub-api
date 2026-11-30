"""Render an existing Endfield build locally, without fetching a showcase."""

import argparse
import asyncio
import json
from pathlib import Path

from endfield_hub_api import AsyncEndfieldClient, HubError


async def render(args: argparse.Namespace) -> None:
    build = json.loads(args.build.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    async with AsyncEndfieldClient(
        renderer="local", lang=args.lang, hide_uid=True, hide_nickname=True
    ) as api:
        card = await api.preview_build({**build, "template": args.template})
        stem = card["operator"]["id"]
        png_path = args.out / f"{stem}.png"
        data_path = args.out / f"{stem}.json"
        image = await api.render_card_image(
            card["build"], template=args.template, compact=args.compact,
            scale=args.scale, output=png_path,
        )
        data_path.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{png_path} ({image.width}x{image.height})")
        print(data_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--template", choices=("panorama", "talos", "expedition"), default="panorama")
    parser.add_argument("--lang", choices=("uk", "en", "ja"), default="uk")
    parser.add_argument("--scale", type=int, choices=(1, 2), default=1)
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(render(args))
    except (HubError, OSError, ValueError) as exc:
        parser.exit(1, f"Endfield: {exc}\n")


if __name__ == "__main__":
    main()
