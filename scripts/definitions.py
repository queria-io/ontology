# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""entities/ の実体を、dataset/datapackage.json の entities に書く。ほかのデータセットは、これを fdl:definitions で参照する。

    uv run scripts/definitions.py          # 書き直す
    uv run scripts/definitions.py --check  # 古ければ失敗する
"""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "dataset" / "datapackage.json"

# FDL 2.0.0-rc.1 の crates/fdl/schemas/entities.json。組み込みの説明は上書きできない。
FDL_ENTITIES = {
    "au.mb", "au.postal_code", "au.sa1", "au.sa2", "au.sa3", "au.sa4", "au.state",
    "country", "jp.city", "jp.legal_entity", "jp.mesh", "jp.postal_code",
    "jp.prefecture", "jp.small_area", "jp.town", "us.cik",
}


def form(item: dict) -> str:
    if "pattern" in item:
        return item["pattern"]
    return f"[0-9]{{{item['digits']}}}" if "digits" in item else f"[A-Z]{{{item['letters']}}}"


def whole(patterns: list[str]) -> str:
    return patterns[0] if len(patterns) == 1 else f"(?:{'|'.join(patterns)})"


def definition(entity: dict) -> dict:
    given = {
        "name": entity["name"],
        "title": entity["title"],
        "description": entity["description"],
        "synonyms": entity.get("aliases"),
        "former_names": entity.get("former_names"),
        "pattern": whole([form(item) for item in entity["forms"]]),
    }
    return {key: value for key, value in given.items() if value}


def fdl_definition(entity: dict) -> dict:
    if entity["name"] in FDL_ENTITIES:
        return {"name": entity["name"]}
    return definition(entity)


def main() -> None:
    files = sorted((ROOT / "entities").glob("*.yml"))
    entities = [fdl_definition(e) for f in files for e in yaml.safe_load(f.read_text(encoding="utf-8"))]
    before = PACKAGE.read_text(encoding="utf-8")
    after = json.dumps(json.loads(before) | {"entities": entities}, ensure_ascii=False, indent=2) + "\n"
    if "--check" not in sys.argv:
        PACKAGE.write_text(after, encoding="utf-8")
    elif before != after:
        sys.exit("dataset/datapackage.json が entities/ と違う。uv run scripts/definitions.py で書き直す")


if __name__ == "__main__":
    main()
