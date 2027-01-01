"""語彙のファイル（リポジトリ直下の YAML と CSV）を、DuckDB で読める JSON に直して dbt でテーブルにする。"""

import csv
import json
import os
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FILES = {
    "kinds": ["kinds.yml"],
    "entities": ["entities/*.yml"],
    "identifiers": ["identifiers.yml"],
    "relations": ["relations.yml"],
    "indicators": ["indicators/*.yml"],
    "data_elements": ["data_elements.csv"],
}


def read(path: Path) -> list[dict]:
    if path.suffix == ".csv":
        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    found = yaml.safe_load(path.read_text(encoding="utf-8"))
    return found if isinstance(found, list) else [found]


def write(name: str, patterns: list[str]) -> None:
    items = [item for pattern in patterns for path in sorted(ROOT.glob(pattern)) for item in read(path)]
    if not items:
        raise SystemExit(f"{name}: 語彙のファイルが見つからない（{', '.join(patterns)}）")
    lines = (json.dumps({"position": i, "item": item}, ensure_ascii=False) for i, item in enumerate(items, 1))
    (HERE / "data" / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def prepare_inputs() -> None:
    (HERE / "data").mkdir(exist_ok=True)
    for name, patterns in FILES.items():
        write(name, patterns)


def inputs():
    return {f"raw_{name}": HERE / "data" / f"{name}.jsonl" for name in FILES}


def main() -> None:
    from dbt.cli.main import dbtRunner

    if os.getenv("FDL_DBT_PREPARED") != "1":
        prepare_inputs()
    dbt = dbtRunner()
    selected = None
    if (HERE / "shared/scripts/dbt_select.py").exists():
        from shared.scripts.dbt_select import selection

        selected = selection(inputs())
    print("dbt selection:", selected if selected is not None else "all")
    commands = [["build"]] if selected is None else (
        [["run", "--select", *selected], ["test"]] if selected else [["test"]]
    )
    for command in (["deps"], *commands, ["docs", "generate"]):
        if not dbt.invoke(command).success:
            raise SystemExit(f"dbt {' '.join(command)} failed")


if __name__ == "__main__":
    main()
