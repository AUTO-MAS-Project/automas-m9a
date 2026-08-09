"""M9A project-pack declarations for the shared MaaFW editor."""

from __future__ import annotations

from dataclasses import replace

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


def _build_m9a_info_group(group: PluginFieldGroup) -> PluginFieldGroup:
    fields = tuple(
        replace(
            field,
            label="M9A 项目路径",
            placeholder="选择包含 interface.json 的 M9A 项目目录",
        )
        if field.name == "Path"
        else field
        for field in group.fields
    )
    return replace(group, fields=fields)


def _build_m9a_group(group: PluginFieldGroup) -> PluginFieldGroup:
    if group.key == "Info":
        return _build_m9a_info_group(group)
    return group


M9A_SCRIPT_GROUPS: tuple[PluginFieldGroup, ...] = tuple(
    _build_m9a_group(group) for group in SCRIPT_GROUPS
)

# Formal dev_v2 compiles these declarations into the plugin-owned
# ``M9APluginUserConfig`` class. ``Notify.CustomWebhooks`` is therefore a real
# JSON field of that generated class and must survive the host codec round trip.
# Legacy host roots are outside this pack's schema and runtime contract.
M9A_USER_GROUPS: tuple[PluginFieldGroup, ...] = USER_GROUPS

__all__ = ["M9A_SCRIPT_GROUPS", "M9A_USER_GROUPS", "build_source_config"]
