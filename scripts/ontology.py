# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Build the static ontology for consumers that do not load YAML or SQL."""
import json
import re
import sys
from pathlib import Path

import yaml
from definitions import definition

ROOT = Path(__file__).resolve().parents[1]


class Unique(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"duplicate key: {node.start_mark}")
        return result


def read(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=Unique)


def build():
    entities = {}
    for path in sorted((ROOT / "entities").glob("*.yml")):
        for raw in read(path):
            e = definition(raw)
            name = e["name"]
            if name in entities:
                raise ValueError(name)
            entities[name] = dict(kind=raw["kind"], aliases=e.get("former_names", []),
                                  pattern=e["pattern"], relations=raw.get("relations", []))
    properties = {r["name"] for r in read(ROOT / "relations.yml")}
    for name, entity in entities.items():
        for edge in entity["relations"]:
            if edge["entity"] not in entities or edge["property"] not in properties:
                raise ValueError(f"Unknown relationship on {name}: {edge}")
    schemes = {}
    for s in read(ROOT / "identifiers.yml"):
        if s["name"] in schemes or not set(s.get("entities", [])).issubset(entities):
            raise ValueError(f"Duplicate scheme or unknown entity: {s['name']}")
        schemes[s["name"]] = dict(pattern=s["pattern"], entities=s.get("entities", []),
                                  entityId=s["entity_id"], aliases=s.get("former_names", []))
    seen = set()
    for name, extra in read(ROOT / "ontology.yml")["schemes"].items():
        if "local" in extra:
            entity = extra["local"]
            if name in schemes:
                raise ValueError(name)
            schemes[name] = dict(pattern=entities[entity]["pattern"], entities=[entity],
                                 entityId=False, aliases=[])
        scheme = schemes[name]
        for key in ("requires", "check", "aliasesByValue", "reviewTerms"):
            if key in extra:
                scheme[key] = extra[key]
        for required in scheme.get("requires", []):
            if required not in entities:
                raise ValueError(required)
        formats = scheme["formats"] = {}
        for fmt, rule in extra["formats"].items():
            entity = rule.get("entity") or next(iter(scheme["entities"]))
            if entity not in scheme["entities"] or entity not in entities:
                raise ValueError((name, fmt, entity))
            pattern = rule.get("pattern", scheme["pattern"])
            if "digits" in rule:
                pattern = "[0-9]{%d}" % rule["digits"]
            re.compile(pattern)
            for col in rule["columns"]:
                if (entity, col) in seen:
                    raise ValueError((entity, col))
                seen.add((entity, col))
            formats[fmt] = dict(rule, entity=entity, pattern=pattern)
    return dict(version=1, entities=entities, schemes=schemes)


if __name__ == "__main__":
    data = json.dumps(build(), ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    target = ROOT / "ontology.json"
    if "--check" in sys.argv:
        if target.read_text(encoding="utf-8") != data:
            sys.exit("regenerate ontology.json with uv run scripts/ontology.py")
    else:
        target.write_text(data, encoding="utf-8")
