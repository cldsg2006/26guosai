import ast
from pathlib import Path
from typing import Any, Dict


PROJECT_ROOT = Path(__file__).resolve().parent


def _config_path(filename: str) -> Path:
    return PROJECT_ROOT / filename


def load_json_config(filename: str) -> Dict[str, Any]:
    # 兼容保留：旧 JSON 配置仍可被读取，但新主入口改为 YAML。
    path = _config_path(filename)
    if not path.exists():
        return {}
    import json

    with path.open('r', encoding='utf-8') as f:
        return json.load(f)


def _parse_yaml_scalar(raw_value: str) -> Any:
    value = raw_value.strip()
    if value == "":
        return ""

    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered == "null":
        return None

    try:
        return ast.literal_eval(value)
    except (SyntaxError, ValueError):
        pass

    try:
        if "." in value or "e" in lowered:
            return float(value)
        return int(value)
    except ValueError:
        return value


def load_yaml_config(filename: str) -> Dict[str, Any]:
    path = _config_path(filename)
    if not path.exists():
        return {}

    config: Dict[str, Any] = {}
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if ":" not in line:
            raise ValueError(f"YAML 配置格式无效: {raw_line}")

        key, value = line.split(":", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"YAML 配置键为空: {raw_line}")

        config[key] = _parse_yaml_scalar(value)

    return config


def get_config_value(config: Dict[str, Any], key: str, default: Any) -> Any:
    return config.get(key, default)
