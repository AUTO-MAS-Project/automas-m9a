"""测试脚手架：为 ``app.plugins.fields`` 提供最小忠实替身。

宿主包 ``app`` 只存在于 AUTO-MAS 运行进程里，不随插件分发，也不在
``auto_mas_core`` wheel 中，所以插件仓单独跑测试时无法 import。
``automas_script_maafw.schema`` 与本包 ``schema.py`` 只用到
``PluginField`` 工厂与 ``PluginFieldGroup``/``PluginFieldDeclaration``
两个 frozen dataclass（本包通过 ``dataclasses.replace`` 改写字段），
这里按宿主 ``app/plugins/fields.py`` 的公开签名照抄这一小片表面：

* ``PluginField.group(key, label, fields) -> PluginFieldGroup``
* ``PluginField.<kind>(name, label, default, *rest, **kwargs)
  -> PluginFieldDeclaration``

替身只做记录，不做校验，因此测试断言到的 name/default 就是上游源码里
逐字写下的那些值。
"""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PluginFieldDeclaration:
    name: str
    label: str
    field_type: str
    default: Any = None
    placeholder: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PluginFieldGroup:
    key: str
    label: str
    fields: tuple[PluginFieldDeclaration, ...] = ()


class _PluginFieldFactory:
    def group(
        self,
        key: str,
        label: str,
        fields: Any,
    ) -> PluginFieldGroup:
        return PluginFieldGroup(key=key, label=label, fields=tuple(fields))

    def __getattr__(self, field_type: str) -> Any:
        if field_type.startswith("__"):
            raise AttributeError(field_type)

        def _declare(
            name: str,
            label: str,
            default: Any = None,
            *rest: Any,
            **kwargs: Any,
        ) -> PluginFieldDeclaration:
            extra = dict(kwargs)
            if rest:
                extra["positional"] = rest
            return PluginFieldDeclaration(
                name=name,
                label=label,
                field_type=field_type,
                default=default,
                placeholder=extra.pop("placeholder", None),
                extra=extra,
            )

        return _declare


def _install_app_plugin_fields_stub() -> None:
    if "app.plugins.fields" in sys.modules:
        return

    app_module = sys.modules.get("app") or types.ModuleType("app")
    app_module.__path__ = []  # type: ignore[attr-defined]
    plugins_module = types.ModuleType("app.plugins")
    plugins_module.__path__ = []  # type: ignore[attr-defined]
    fields_module = types.ModuleType("app.plugins.fields")

    fields_module.PluginFieldDeclaration = PluginFieldDeclaration
    fields_module.PluginFieldGroup = PluginFieldGroup
    fields_module.PluginField = _PluginFieldFactory()

    plugins_module.fields = fields_module
    app_module.plugins = plugins_module

    sys.modules.setdefault("app", app_module)
    sys.modules["app.plugins"] = plugins_module
    sys.modules["app.plugins.fields"] = fields_module


_install_app_plugin_fields_stub()
