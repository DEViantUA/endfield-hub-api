"""Download one public Endfield card with automatic local fallback."""
import argparse
import asyncio
import json
from pathlib import Path

from endfield_hub_api import AsyncEndfieldClient, HubError


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uid", help="Endfield player UID")
    parser.add_argument("--operator", help="Operator ID (defaults to an available build)")
    parser.add_argument("--source", choices=("enka", "hub"), default="enka")
    parser.add_argument("--template", choices=("panorama", "talos", "expedition"))
    parser.add_argument("--renderer", choices=("auto", "local", "remote"), default="auto")
    parser.add_argument("--lang", choices=("uk", "en", "ja"), default="uk")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--hd", action="store_true", help="Double the PNG resolution")
    parser.add_argument("--output", type=Path, default=Path("card.png"))
    parser.add_argument("--json", dest="json_file", type=Path, help="Also save the raw card JSON")
    parser.add_argument("--hide-nickname", action="store_true")
    parser.add_argument("--hide-uid", action="store_true")
    parser.add_argument("--cache-dir", type=Path, help="Reuse rendered public Enka cards across runs")
    args = parser.parse_args()
    try:
        remote = args.renderer == "remote"
        async with AsyncEndfieldClient(lang=args.lang, hide_nickname=args.hide_nickname, hide_uid=args.hide_uid,
                                       timeout=90 if remote else 12, png_timeout=60 if remote else 12,
                                       renderer=args.renderer, cache_dir=args.cache_dir) as api:
            await asyncio.to_thread(args.output.parent.mkdir, parents=True, exist_ok=True)
            await api.get_uid_card_png(
                args.uid, args.operator, source=args.source, template=args.template,
                compact=args.compact, scale=2 if args.hd else 1, output=args.output,
            )
            print(f"PNG: {args.output}")
            if args.json_file:
                card = await api.get_uid_card_data(
                    args.uid, args.operator, source=args.source, template=args.template,
                )
                await asyncio.to_thread(args.json_file.parent.mkdir, parents=True, exist_ok=True)
                await asyncio.to_thread(args.json_file.write_text,
                    json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"JSON: {args.json_file}")
    except (HubError, OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    asyncio.run(main())
