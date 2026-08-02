"""M9A project-pack schema overrides for the shared MaaFW editor."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.plugins.fields import PluginFieldGroup
from automas_script_maafw.schema import SCRIPT_GROUPS, USER_GROUPS, build_source_config
from pydantic import BaseModel, ConfigDict


class Config(BaseModel):
    """Host-level plugin instance configuration."""

    model_config = ConfigDict(extra="allow")


schema = {
    "__no_plugin_config__": {
        "type": "boolean",
        "default": True,
        "hidden": True,
        "configurable": False,
        "title": "No plugin-level configuration",
    },
}


# 与宿主权威根 ``app/configuration/roots/script.py::M9AScript`` 完全一致的
# M9A 专属默认值。M9A 是原生 CRUD 类型，新建记录由权威根播种，schema 里
# 写别的值只会让前端展示与落库结果长期对不上。
#
# * ``Info.Name`` / ``Run.RunTimesLimit`` / ``Run.RunTimeLimit``
#   保留 M9A 传统值，与上游 MaaFW 的默认（1 次重试 / 30 分钟）不同。
# * 三个周期任务字段按 ``task.name`` 存储（runner 用 ``task.name`` 取交集），
#   而 M9A 的 task.name 是中文、entry 才是 Psychube/Limbo/Lucidscape，
#   因此不能在 schema 层写死 interface 的 entry 名，只能留空列表由用户
#   或迁移逻辑按 entry→name 解析后写入。
M9A_SCRIPT_FIELD_DEFAULTS: dict[str, dict[str, Any]] = {
    "Info": {"Name": "新 M9A 脚本"},
    "Run": {
        "RunTimesLimit": 3,
        "RunTimeLimit": 10,
        "DailyOnceTasks": "[ ]",
        "WeeklyOnceTasks": "[ ]",
        "MonthlyOnceTasks": "[ ]",
    },
}


# 宿主权威根 ``M9AUser.Notify`` 是 ``_CommonNotifyGroup``，只有六个字段；
# 自定义 webhook 是独立集合 ``M9AUser.Notify_CustomWebhooks``，不是 Notify
# 组里的字段。上游 MaaFW 的 USER_GROUPS 仍声明了 ``Notify.CustomWebhooks``，
# 直接复用会让任何整组写入在 ``ConfigEntry.set_many`` 的字段校验处抛
# ``AttributeError: M9AUser.Notify.CustomWebhooks`` 并回滚整笔事务。
M9A_USER_UNSUPPORTED_FIELDS: dict[str, frozenset[str]] = {
    "Notify": frozenset({"CustomWebhooks"}),
}


def _apply_script_defaults(group: PluginFieldGroup) -> PluginFieldGroup:
    overrides = M9A_SCRIPT_FIELD_DEFAULTS.get(group.key)
    if not overrides:
        return group
    return replace(
        group,
        fields=tuple(
            replace(field, default=overrides[field.name])
            if field.name in overrides
            else field
            for field in group.fields
        ),
    )


def _build_m9a_info_group(group: PluginFieldGroup) -> PluginFieldGroup:
    path_field = replace(
        group.fields[2],
        label="M9A 项目路径",
        placeholder="选择包含 interface.json 的 M9A 项目目录",
    )
    return replace(
        group,
        fields=(
            *group.fields[:2],
            path_field,
            *group.fields[3:],
        ),
    )


def _build_m9a_group(group: PluginFieldGroup) -> PluginFieldGroup:
    group = _apply_script_defaults(group)
    if group.key == "Info":
        return _build_m9a_info_group(group)
    return group


def _build_m9a_user_group(group: PluginFieldGroup) -> PluginFieldGroup:
    unsupported = M9A_USER_UNSUPPORTED_FIELDS.get(group.key)
    if not unsupported:
        return group
    return replace(
        group,
        fields=tuple(
            field for field in group.fields if field.name not in unsupported
        ),
    )


M9A_SCRIPT_GROUPS: tuple[PluginFieldGroup, ...] = tuple(
    _build_m9a_group(group) for group in SCRIPT_GROUPS
)

# User config intentionally reuses the MaaFW surface and storage shape, minus
# the fields that do not exist on the authoritative M9AUser root.
M9A_USER_GROUPS: tuple[PluginFieldGroup, ...] = tuple(
    _build_m9a_user_group(group) for group in USER_GROUPS
)

__all__ = ["M9A_SCRIPT_GROUPS", "M9A_USER_GROUPS", "build_source_config"]
