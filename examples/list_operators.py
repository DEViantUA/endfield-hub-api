"""Write a JSON list of renderable operators from a public UID."""

import argparse
import asyncio
import json
from pathlib import Path

from endfield_hub_api import AsyncEndfieldClient, HubError


async def list_operators(args: argparse.Namespace) -> None:
    async with AsyncEndfieldClient(renderer=args.renderer, timeout=90 if args.renderer == "remote" else 12) as api:
        data = await api.search_uid(args.uid)
    cards = [
        {"operator_id": row["operator"]["id"], "name": row["operator"]["name"], "level": row["level"]}
        for row in data["operators"]
        if row["build"] is not None
    ]
    result = json.dumps(cards, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result + "\n", encoding="utf-8")
        print(f"{len(cards)} operators -> {args.output}")
    else:
        print(result)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uid")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--renderer", choices=("auto", "local", "remote"), default="remote")
    args = parser.parse_args()
    try:
        asyncio.run(list_operators(args))
    except (HubError, OSError, ValueError) as exc:
        parser.exit(1, f"Endfield: {exc}\n")


if __name__ == "__main__":
    main()
