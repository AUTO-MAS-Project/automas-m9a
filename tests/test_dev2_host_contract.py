"""正式 dev_v2 生成模型与 ``PluginData.Config`` codec 契约测试。

设置 ``AUTO_MAS_DEV2_ROOT`` 后，测试会在隔离子进程中导入该宿主源码，
通过 ``ScriptAdapterDefinition`` 生成 M9A 配置类，并用真实
``ScriptConfigStore`` 往返内存态 ``PluginScriptConfig``。子进程隔离可避免
插件仓测试夹具提供的 ``app.plugins.fields`` 替身污染正式宿主导入。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


PACK_SOURCE = (
    Path(__file__).resolve().parents[1]
    / "packages"
    / "automas_script_maafw_pack_m9a"
    / "src"
)


HOST_CONTRACT_SCRIPT = r'''
from __future__ import annotations

import asyncio
import inspect
import json
import os
from pathlib import Path

from app.core import script_config_codec
from app.models.plugin_script_config import PluginScriptConfig, PluginUserConfig
from app.plugins.script_adapter import ScriptAdapterDefinition
from app.plugins.script_config_store import ScriptConfigStore
from automas_script_maafw_pack_m9a import plugin as m9a_plugin


host_root = Path(os.environ["AUTO_MAS_DEV2_ROOT"]).resolve()
assert Path(inspect.getfile(ScriptAdapterDefinition)).resolve() == (
    host_root / "app" / "plugins" / "script_adapter.py"
)
assert Path(inspect.getfile(ScriptConfigStore)).resolve() == (
    host_root / "app" / "plugins" / "script_config_store.py"
)
assert Path(inspect.getfile(script_config_codec)).resolve() == (
    host_root / "app" / "core" / "script_config_codec.py"
)


assert Path(inspect.getfile(m9a_plugin)).resolve() == (
    Path(os.environ["AUTO_MAS_M9A_PACK_SOURCE"]).resolve()
    / "automas_script_maafw_pack_m9a"
    / "plugin.py"
)
assert not hasattr(m9a_plugin, "SCRIPT_TYPE_BINDINGS")
assert m9a_plugin.SCRIPT_ADAPTER_TYPE_KEYS == ("M9A",)

definition = m9a_plugin.Plugin.build_script_adapters(object())[0]
assert isinstance(definition, ScriptAdapterDefinition)
assert definition.legacy_config_class_name is None
assert definition.legacy_user_config_class_name is None
assert "legacy_config_migrator" not in definition.metadata
provider = definition.build_provider(owner="m9a-host-contract")

assert provider.script_config_class.__name__ == "M9APluginConfig"
assert provider.user_config_class.__name__ == "M9APluginUserConfig"
generated_user = provider.user_config_class()
assert "CustomWebhooks" in generated_user._config_item_index["Notify"]


async def _round_trip() -> None:
    storage = PluginScriptConfig()
    await storage.set("Meta", "PluginTypeKey", "M9A")
    user_uid, storage_user = await storage.UserData.add(PluginUserConfig)
    await storage_user.set("Meta", "PluginTypeKey", "M9A")
    store = ScriptConfigStore(
        provider=provider,
        storage_script_config=storage,
    )

    script_form = await store.read_script_data()
    assert script_form["Info"]["Name"] == next(
        field.default
        for group in definition.script_groups
        if group.key == "Info"
        for field in group.fields
        if field.name == "Name"
    )

    custom_webhooks = {
        "primary": {
            "Url": "https://example.invalid/m9a",
            "Headers": {"X-M9A-Contract": "正式 dev_v2"},
        }
    }
    user_form = await store.read_user_data(user_uid)
    user_form["Info"]["Name"] = "M9A 契约用户"
    user_form["Notify"]["CustomWebhooks"] = custom_webhooks
    await store.write_user_data(user_uid, user_form)

    raw = json.loads(storage_user.get("PluginData", "Config"))
    assert isinstance(raw["Notify"]["CustomWebhooks"], str)
    assert json.loads(raw["Notify"]["CustomWebhooks"]) == custom_webhooks
    assert storage_user.get("Info", "Name") == "M9A 契约用户"

    restored = await store.read_user_data(user_uid)
    assert restored["Notify"]["CustomWebhooks"] == custom_webhooks
    generated_model = await store.load_user_model(user_uid)
    assert type(generated_model).__name__ == "M9APluginUserConfig"
    assert json.loads(
        generated_model.get("Notify", "CustomWebhooks")
    ) == custom_webhooks

    await store.update_user_data(user_uid, {"Notify": {"Enabled": True}})
    updated = await store.read_user_data(user_uid)
    assert updated["Notify"]["Enabled"] is True
    assert updated["Notify"]["CustomWebhooks"] == custom_webhooks


asyncio.run(_round_trip())
print("M9A_DEV2_HOST_CONTRACT_OK")
'''


def _host_root() -> Path:
    root_value = os.environ.get("AUTO_MAS_DEV2_ROOT")
    if not root_value:
        pytest.skip("AUTO_MAS_DEV2_ROOT 未设置，仅运行离线契约测试")
    root = Path(root_value).resolve()
    for relative in (
        "app/plugins/script_adapter.py",
        "app/plugins/script_config_store.py",
        "app/core/script_config_codec.py",
        "app/models/plugin_script_config.py",
    ):
        assert (root / relative).is_file(), f"正式宿主缺少契约文件: {relative}"
    return root


def test_live_dev2_generated_model_and_codec_preserve_custom_webhooks() -> None:
    host_root = _host_root()
    env = os.environ.copy()
    python_paths = [str(host_root), str(PACK_SOURCE)]
    env["AUTO_MAS_M9A_PACK_SOURCE"] = str(PACK_SOURCE)

    maafw_root_value = env.get("AUTO_MAS_MAAFW_ROOT")
    if maafw_root_value:
        packages_root = Path(maafw_root_value).resolve() / "packages"
        assert packages_root.is_dir(), f"找不到 MaaFW packages: {packages_root}"
        maafw_sources = sorted(
            package / "src"
            for package in packages_root.iterdir()
            if (package / "src").is_dir()
        )
        python_paths[1:1] = [str(source) for source in maafw_sources]

    if env.get("PYTHONPATH"):
        python_paths.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(python_paths)

    python_executable = env.get("AUTO_MAS_DEV2_PYTHON", sys.executable)
    subprocess_cwd = Path(env.get("TEMP") or env.get("TMP") or "").resolve()
    assert subprocess_cwd.is_dir(), "正式宿主契约测试需要已存在的短 TEMP/TMP"
    result = subprocess.run(
        [python_executable, "-c", HOST_CONTRACT_SCRIPT],
        cwd=subprocess_cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, (
        f"正式 dev_v2 契约子进程失败 ({result.returncode})\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert "M9A_DEV2_HOST_CONTRACT_OK" in result.stdout
