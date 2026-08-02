"""M9A 声明在生成插件自有配置类前的离线安全回归。"""

from __future__ import annotations

import json
from typing import Any

from automas_script_maafw_pack_m9a.schema import (
    M9A_SCRIPT_GROUPS,
    M9A_USER_GROUPS,
)


def _group(groups: tuple[Any, ...], key: str) -> Any:
    return next(group for group in groups if group.key == key)


def _json_type(field: Any) -> str | None:
    value = getattr(field, "json_type", None)
    if value is not None:
        return value
    return field.extra.get("json_type")


def test_generated_config_item_names_are_unique() -> None:
    """字段组编译为 ``<group>_<field>`` 属性时不得发生覆盖。"""

    for kind, groups in (
        ("script", M9A_SCRIPT_GROUPS),
        ("user", M9A_USER_GROUPS),
    ):
        names = [
            f"{group.key}_{field.name}"
            for group in groups
            for field in group.fields
            if field.field_type not in {"button", "action", "multiple"}
        ]
        assert len(names) == len(set(names)), f"{kind} 生成字段名冲突"


def test_group_and_field_keys_are_unique() -> None:
    for groups in (M9A_SCRIPT_GROUPS, M9A_USER_GROUPS):
        group_keys = [group.key for group in groups]
        assert len(group_keys) == len(set(group_keys))
        for group in groups:
            field_names = [field.name for field in group.fields]
            assert len(field_names) == len(set(field_names)), group.key


def test_all_json_defaults_match_declared_container_type() -> None:
    """正式 codec 会把 JSON 默认值编译为 ConfigItem 字符串，再还原给表单。"""

    for groups in (M9A_SCRIPT_GROUPS, M9A_USER_GROUPS):
        for group in groups:
            for field in group.fields:
                if field.field_type not in {"json", "list"}:
                    continue
                parsed = json.loads(field.default)
                expected_type = list if _json_type(field) == "array" else dict
                assert isinstance(parsed, expected_type), (
                    f"{group.key}.{field.name} 默认值与 json_type 不一致"
                )


def test_custom_webhooks_is_not_treated_as_legacy_multiple_config() -> None:
    notify = _group(M9A_USER_GROUPS, "Notify")
    custom = next(field for field in notify.fields if field.name == "CustomWebhooks")

    assert custom.field_type == "json"
    assert _json_type(custom) == "object"
    assert json.loads(custom.default) == {}
