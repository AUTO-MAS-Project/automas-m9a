"""M9A pack 与共享 MaaFW 声明式 schema 的契约回归。"""

from __future__ import annotations

from pathlib import Path

from automas_script_maafw.schema import SCRIPT_GROUPS, USER_GROUPS
from automas_script_maafw_pack_m9a.schema import (
    M9A_SCRIPT_GROUPS,
    M9A_USER_GROUPS,
)


def _group(groups, key):
    return next(group for group in groups if group.key == key)


def _fields(groups, key):
    return {field.name: field for field in _group(groups, key).fields}


def _metadata(field, name):
    value = getattr(field, name, None)
    if value is not None:
        return value
    return field.extra.get(name)


def test_user_schema_reuses_complete_maafw_surface() -> None:
    """生成的 M9APluginUserConfig 必须接收完整共享用户字段。"""

    assert M9A_USER_GROUPS is USER_GROUPS


def test_custom_webhooks_remains_object_json_field() -> None:
    custom_webhooks = _fields(M9A_USER_GROUPS, "Notify")["CustomWebhooks"]

    assert custom_webhooks.field_type == "json"
    assert custom_webhooks.default == "{}"
    assert _metadata(custom_webhooks, "json_type") == "object"


def test_script_schema_only_specializes_path_copy() -> None:
    """M9A 只改 Path 文案，字段、默认值和其余元数据继承共享声明。"""

    assert [group.key for group in M9A_SCRIPT_GROUPS] == [
        group.key for group in SCRIPT_GROUPS
    ]

    for upstream_group, m9a_group in zip(
        SCRIPT_GROUPS,
        M9A_SCRIPT_GROUPS,
        strict=True,
    ):
        assert [field.name for field in m9a_group.fields] == [
            field.name for field in upstream_group.fields
        ]
        for upstream_field, m9a_field in zip(
            upstream_group.fields,
            m9a_group.fields,
            strict=True,
        ):
            if upstream_group.key == "Info" and upstream_field.name == "Path":
                assert m9a_field.default == upstream_field.default
                assert m9a_field.label == "M9A 项目路径"
                assert (
                    m9a_field.placeholder
                    == "选择包含 interface.json 的 M9A 项目目录"
                )
                continue
            assert m9a_field is upstream_field


def test_script_defaults_follow_current_shared_maafw_contract() -> None:
    """新记录默认值由插件声明生成，不再复制已移除的宿主根常量。"""

    for group_key in ("Info", "Run"):
        upstream = _fields(SCRIPT_GROUPS, group_key)
        actual = _fields(M9A_SCRIPT_GROUPS, group_key)
        assert {
            name: field.default for name, field in actual.items()
        } == {
            name: field.default for name, field in upstream.items()
        }


def test_plugin_registration_has_no_legacy_host_migration_wiring() -> None:
    plugin_source = (
        Path(__file__).resolve().parents[1]
        / "packages"
        / "automas_script_maafw_pack_m9a"
        / "src"
        / "automas_script_maafw_pack_m9a"
        / "plugin.py"
    ).read_text(encoding="utf-8")

    for legacy_token in (
        "SCRIPT_TYPE_BINDINGS",
        "migrate_legacy_m9a_config",
        "legacy_config_class_name",
        "legacy_user_config_class_name",
        "legacy_config_migrator",
    ):
        assert legacy_token not in plugin_source

    assert 'SCRIPT_ADAPTER_TYPE_KEYS = ("M9A",)' in plugin_source
