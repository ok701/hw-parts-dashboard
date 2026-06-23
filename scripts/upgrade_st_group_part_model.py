"""Upgrade ST candidate rows to the group/part data model.

This script is idempotent for the current brochure-level candidate file.
It preserves existing row content and adds model metadata used by the dashboard:
- id: stable group id, st_group_001...
- data_level: "group"
- parent_id: None
- display_name: part_number, falling back to product_family
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CANDIDATES_PATH = ROOT / "data" / "processed" / "switching_devices" / "st_all_candidates.json"


def display_name(item: dict) -> str:
    part_number = str(item.get("part_number") or "").strip()
    if part_number:
        return part_number
    return str(item.get("product_family") or "").strip()


def upgrade() -> list[dict]:
    with CANDIDATES_PATH.open("r", encoding="utf-8") as file:
        items = json.load(file)

    if not isinstance(items, list):
        raise ValueError(f"{CANDIDATES_PATH} must contain a JSON array")

    for index, item in enumerate(items, start=1):
        item.setdefault("id", f"st_group_{index:03d}")
        item["data_level"] = "group"
        item["parent_id"] = None
        item["display_name"] = display_name(item)

    with CANDIDATES_PATH.open("w", encoding="utf-8") as file:
        json.dump(items, file, ensure_ascii=False, indent=2)
        file.write("\n")

    return items


if __name__ == "__main__":
    upgraded = upgrade()
    print(f"Upgraded {len(upgraded)} ST candidate group rows: {CANDIDATES_PATH}")
