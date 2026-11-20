"""奇门投影共享表加载与机械取值 helper。

本层把 MingliGo `qimen.chart` 的盘面事实投影为稳定字段。

命理领域事实（宫位方位/人物/高低/内外盘、门星吉凶与宜事）由 MingliGo 权威持有，
随 chart 的 `gong_profiles`/`men_ji_xiong`/`xing_ji_xiong` 输出；本层只读，不再自带表。

仍在本层持有的表：
- 时干阴阳 / 五行生克：MingliGo 未作为字段输出（ganzhi 提供函数），此处保留查表。
- 神将原型（流派映射）：属应用层适配配置。
"""

import csv
import json
from pathlib import Path

CONTRACT_PATH = Path(__file__).with_name("qimen_projection_contract.json")
SPIRIT_ARCHETYPES_PATH = Path(__file__).with_name("data") / "qimen_spirit_archetypes.csv"
WUXING_RELATIONS_PATH = Path(__file__).with_name("data") / "qimen_wuxing_relations.csv"
HOUR_POLARITIES_PATH = Path(__file__).with_name("data") / "qimen_hour_polarities.csv"
_CONTRACT = None
_SPIRIT_ARCHETYPES = None
_WUXING_RELATIONS = None
_HOUR_POLARITIES = None


def load_factors_contract() -> dict:
    global _CONTRACT
    if _CONTRACT is None:
        with CONTRACT_PATH.open(encoding="utf-8") as stream:
            _CONTRACT = json.load(stream)
    return _CONTRACT


def public_palace_keys(value):
    """Project MingliGo-facing `gong` identifiers to canonical `palace` wire keys."""
    if isinstance(value, list):
        return [public_palace_keys(item) for item in value]
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            public_key = key
            if key == "gong":
                public_key = "palace"
            elif key.endswith("_gong"):
                public_key = key[:-len("_gong")] + "_palace"
            elif key.startswith("gong_"):
                public_key = "palace_" + key[len("gong_"):]
            result[public_key] = public_palace_keys(item)
        return result
    return value

def _load_lookup(
    path: Path,
    key_fields: tuple[str, ...],
    value_field: str,
    allowed_values: set[str] | None,
    expected_count: int,
    key_transform=lambda *values: values[0] if len(values) == 1 else values,
) -> dict:
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key_values = tuple((row.get(field) or "").strip() for field in key_fields)
            value = (row.get(value_field) or "").strip()
            if any(not item for item in key_values) or not value:
                raise ValueError(f"qimen {path.name} has an empty field: {row}")
            if allowed_values is not None and value not in allowed_values:
                raise ValueError(f"qimen {path.name} has an invalid value: {row}")
            key = key_transform(*key_values)
            if key in result:
                raise ValueError(f"qimen {path.name} has a duplicate key: {row}")
            result[key] = value
    if len(result) != expected_count:
        raise ValueError(f"qimen {path.name} must contain {expected_count} rows")
    return result

def _load_spirit_archetypes() -> dict[tuple[str, str], str]:
    global _SPIRIT_ARCHETYPES
    if _SPIRIT_ARCHETYPES is None:
        _SPIRIT_ARCHETYPES = _load_lookup(
            SPIRIT_ARCHETYPES_PATH, ("spirit_mode", "name"), "archetype", None, 2
        )
    return _SPIRIT_ARCHETYPES

def _load_wuxing_relations() -> dict[tuple[str, str], str]:
    global _WUXING_RELATIONS
    if _WUXING_RELATIONS is None:
        _WUXING_RELATIONS = _load_lookup(
            WUXING_RELATIONS_PATH,
            ("source", "target"),
            "relation",
            {"same", "generates", "controls", "generated_by", "controlled_by"},
            25,
        )
    return _WUXING_RELATIONS

def _load_hour_polarities() -> dict[str, str]:
    global _HOUR_POLARITIES
    if _HOUR_POLARITIES is None:
        _HOUR_POLARITIES = _load_lookup(
            HOUR_POLARITIES_PATH, ("gan",), "polarity", {"yin", "yang"}, 10
        )
    return _HOUR_POLARITIES

def _read_path(value: dict, path: str) -> tuple[bool, object]:
    current = value
    for token in path.split("."):
        if not isinstance(current, dict) or token not in current:
            return False, None
        current = current[token]
    return True, current

def _type_matches(value, expected: str, nullable: bool = False) -> bool:
    if value is None:
        return nullable
    if expected == "string":
        return isinstance(value, str) and value != ""
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    return False

def _project_fields(source: dict, fields: dict) -> dict:
    result = {}
    for name, spec in fields.items():
        if "kind" in spec:
            found, value = _read_path(source, spec["path"])
            if not found and spec.get("required", True):
                raise ValueError(f"chart source lacks field: {spec['path']}")
            result[name] = _project_source(value if found else None, spec)
            continue
        found, value = _read_path(source, spec["path"])
        if not found:
            if spec.get("required", True):
                raise ValueError(f"chart source lacks field: {spec['path']}")
            value = None
        if not _type_matches(value, spec["type"], spec.get("nullable", False)):
            raise ValueError(f"chart source field type invalid: {spec['path']}")
        result[name] = value
    return result

def _validate_value(value, spec: dict) -> None:
    kind = spec["kind"]
    nullable = spec.get("nullable", False)
    if kind == "scalar":
        if not _type_matches(value, spec["type"], nullable=nullable):
            raise ValueError("factor scalar value invalid")
        return
    if kind == "boolean":
        if not isinstance(value, bool):
            raise ValueError("factor boolean value invalid")
        return
    if kind == "object":
        if not isinstance(value, dict) or set(value) != set(spec["fields"]):
            raise ValueError("factor object fields invalid")
        for name, field_spec in spec["fields"].items():
            if "kind" in field_spec:
                _validate_value(value[name], field_spec)
            elif not _type_matches(value[name], field_spec["type"], field_spec.get("nullable", False)):
                raise ValueError("factor object field value invalid")
        return
    if kind == "object_array":
        if not isinstance(value, list):
            raise ValueError("factor object array invalid")
        for item in value:
            if not isinstance(item, dict) or set(item) != set(spec["fields"]):
                raise ValueError("factor object array item fields invalid")
            for name, field_spec in spec["fields"].items():
                if "kind" in field_spec:
                    _validate_value(item[name], field_spec)
                elif not _type_matches(item[name], field_spec["type"], field_spec.get("nullable", False)):
                    raise ValueError("factor object array field value invalid")
        return
    if kind == "value_array":
        if not isinstance(value, list) or any(
            not _type_matches(item, spec["type"]) for item in value
        ):
            raise ValueError("factor value array invalid")
        return
    raise ValueError("factor kind invalid")

def _project_source(value, spec: dict):
    kind = spec["kind"]
    if kind == "scalar":
        if spec.get("nullable") and value is None:
            return None
        if not _type_matches(value, spec["type"]):
            raise ValueError("chart source scalar invalid")
        return value
    if kind == "boolean":
        if not isinstance(value, bool):
            raise ValueError("chart source boolean invalid")
        return value
    if kind == "object":
        if not isinstance(value, dict):
            raise ValueError("chart source object invalid")
        return _project_fields(value, spec["fields"])
    if kind == "value_array":
        if not isinstance(value, list) or any(
            not _type_matches(item, spec["type"]) for item in value
        ):
            raise ValueError("chart source value array invalid")
        return list(value)
    if kind == "object_array":
        if not isinstance(value, list):
            raise ValueError("chart source object array invalid")
        result = []
        for item in value:
            if not isinstance(item, dict):
                raise ValueError("chart source object array item invalid")
            result.append(_project_fields(item, spec["fields"]))
        return result
    raise ValueError("chart source kind invalid")

def _palace_name(palace: dict) -> str:
    value = palace.get("gong")
    if not isinstance(value, dict):
        raise ValueError("chart source palace identity invalid")
    name = value.get("name")
    if not _type_matches(name, "string"):
        raise ValueError("chart source palace name invalid")
    return name

def _spirit_archetype(spirit_mode: str, name: str) -> str:
    return _load_spirit_archetypes().get((spirit_mode, name), name)

def _spirit_items(palaces: list[dict], chart: dict) -> list[dict]:
    method = chart.get("method", {})
    spirit_mode = method.get("spirit_mode") if isinstance(method, dict) else None
    if not _type_matches(spirit_mode, "string"):
        raise ValueError("qimen chart lacks spirit_mode")
    result = []
    for palace in palaces:
        name = palace.get("shen")
        if name is None:
            continue
        if not _type_matches(name, "string"):
            raise ValueError("chart source spirit invalid")
        gong = _palace_name(palace)
        result.append({
            "name": name,
            "archetype": _spirit_archetype(spirit_mode, name),
            "gong": gong,
        })
    return result

def _gong_profile_index(chart: dict) -> dict[str, dict]:
    """Index MingliGo's per-palace facts (direction/person/range/domain).

    These are classical fixed attributes — MingliGo owns them as domain facts;
    counsel only reads them from the chart output.
    """
    profiles = chart.get("gong_profiles")
    if not isinstance(profiles, list):
        raise ValueError("qimen chart lacks gong_profiles")
    index = {}
    for item in profiles:
        if isinstance(item, dict) and item.get("gong"):
            index[item["gong"]] = item
    return index

def _gong_profile(chart: dict, gong: str) -> dict:
    profile = _gong_profile_index(chart).get(gong)
    if profile is None:
        raise ValueError(f"qimen gong profile missing: {gong}")
    return profile

def _palace_domain(chart: dict, gong: str) -> str:
    domain = _gong_profile(chart, gong).get("domain")
    if domain is None:
        raise ValueError(f"qimen palace domain missing: {gong}")
    return domain

def _palace_range(chart: dict, gong: str) -> str:
    palace_range = _gong_profile(chart, gong).get("range")
    if palace_range is None:
        raise ValueError(f"qimen palace range missing: {gong}")
    return palace_range

def _palace_direction(chart: dict, gong: str) -> str:
    direction = _gong_profile(chart, gong).get("direction")
    if direction is None:
        raise ValueError(f"qimen palace direction missing: {gong}")
    # MingliGo/luoshu names the center palace "中"; counsel's stable factor
    # contract uses "center" to mark it for omission. Normalize at this boundary.
    return "center" if direction == "中" else direction

def _palace_person(chart: dict, gong: str) -> str:
    return _gong_profile(chart, gong).get("person", "")

def _palace_wuxing(chart: dict, gong: str) -> str:
    for item in chart.get("gong_wang_shuai", []):
        if isinstance(item, dict) and item.get("gong") == gong:
            wuxing = item.get("wuxing")
            if _type_matches(wuxing, "string"):
                return wuxing
    raise ValueError(f"chart source lacks palace wuxing: {gong}")

def _hour_polarity(chart: dict) -> str:
    natal_chart = chart.get("pan")
    stem = natal_chart.get("shi_gan") if isinstance(natal_chart, dict) else None
    if not _type_matches(stem, "string"):
        raise ValueError("qimen chart lacks shi_gan")
    polarity = _load_hour_polarities().get(stem)
    if polarity is None:
        raise ValueError(f"qimen hour polarity missing: {stem}")
    return polarity

def _palace(chart: dict, gong: str) -> dict:
    natal_chart = chart.get("pan", {})
    for row in natal_chart.get("gong_wei", []) if isinstance(natal_chart, dict) else []:
        if isinstance(row, dict) and _palace_name(row) == gong:
            return row
    raise ValueError(f"qimen palace missing: {gong}")
