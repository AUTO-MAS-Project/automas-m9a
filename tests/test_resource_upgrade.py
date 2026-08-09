from __future__ import annotations

import json

import pytest
from automas_script_maafw_pack_m9a.resource_upgrade import (
    describe_m9a_resource,
    plan_m9a_resource_upgrade,
)


def _interface(
    version: str | None,
    *,
    task_name: str,
    resource_name: str,
    include_removed_task: bool = False,
) -> dict:
    tasks = [
        {
            "name": task_name,
            "entry": "Psychube",
            "option": ["Mode", "RemovedOption"],
        }
    ]
    if include_removed_task:
        tasks.append({"name": "旧限时任务", "entry": "RemovedEvent"})
    payload = {
        "interface_version": 2,
        "name": "M9A",
        "controller": [{"name": "ADB", "type": "Adb"}],
        "resource": [
            {
                "name": resource_name,
                "label": "官服",
                "path": ["./resource/base"],
            }
        ],
        "task": tasks,
        "option": {
            "Mode": {
                "type": "select",
                "cases": [{"name": "safe"}, {"name": "fast"}],
            },
            "RemovedOption": {
                "type": "select",
                "cases": [{"name": "legacy"}],
            },
        },
        "preset": [{"name": "日常任务", "task": []}],
    }
    if version is not None:
        payload["version"] = version
    return payload


def test_upgrade_maps_tasks_by_entry_and_preserves_unknown_values() -> None:
    old_interface = _interface(
        "v1.0.0",
        task_name="旧每日心相",
        resource_name="旧官服",
        include_removed_task=True,
    )
    new_interface = _interface(
        "v2.0.0",
        task_name="每日心相",
        resource_name="新官服",
    )
    del new_interface["option"]["RemovedOption"]
    new_interface["task"][0]["option"] = ["Mode"]
    config = {
        "Info": {"Name": "M9A", "Resource": "旧官服"},
        "Task": {
            "SelectedPreset": "已删除预设",
            "TaskSnapshot": {
                "taskOrder": ["旧每日心相", "旧限时任务"],
                "taskChecked": {
                    "旧每日心相": True,
                    "旧限时任务": True,
                },
                "taskOptions": {
                    "旧每日心相": {
                        "Mode": "removed-case",
                        "RemovedOption": "legacy",
                    },
                    "旧限时任务": {"Unknown": "keep-me"},
                },
                "futureField": {"must": "survive"},
            },
        },
        "UnknownGroup": {"future": [1, 2, 3]},
    }

    plan = plan_m9a_resource_upgrade(old_interface, new_interface, config)

    assert plan["fromVersion"] == "v1.0.0"
    assert plan["toVersion"] == "v2.0.0"
    assert plan["versionSource"] == "projectInterface"
    assert plan["config"]["Info"]["Resource"] == "新官服"
    assert plan["config"]["UnknownGroup"] == {"future": [1, 2, 3]}

    snapshot = plan["config"]["Task"]["TaskSnapshot"]
    assert snapshot["taskOrder"] == ["每日心相"]
    assert snapshot["taskChecked"]["每日心相"] is True
    assert snapshot["futureField"] == {"must": "survive"}
    assert plan["mappings"]["tasks"][0] == {
        "fromTask": "旧每日心相",
        "fromEntry": "Psychube",
        "toTask": "每日心相",
        "toEntry": "Psychube",
        "strategy": "entry",
    }

    assert plan["orphans"]["tasks"][0]["taskId"] == "旧限时任务"
    assert plan["orphans"]["tasks"][0]["options"] == {"Unknown": "keep-me"}
    assert plan["orphans"]["optionValues"]["旧每日心相"] == {
        "Mode": "removed-case",
        "RemovedOption": "legacy",
    }
    assert plan["orphans"]["selectedPreset"] == "已删除预设"
    assert plan["orphans"]["originalTaskSnapshot"] == config["Task"]["TaskSnapshot"]
    assert plan["readyToApply"] is False
    assert plan["lossless"] is True
    json.dumps(plan, ensure_ascii=False)
    assert config["Info"]["Resource"] == "旧官服"


def test_unmapped_resource_is_preserved_and_requires_user_selection() -> None:
    old_interface = _interface(
        "1.0",
        task_name="每日心相",
        resource_name="已删除渠道",
    )
    old_interface["resource"][0]["path"] = ["./resource/deleted"]
    new_interface = _interface(
        "2.0",
        task_name="每日心相",
        resource_name="官服",
    )

    plan = plan_m9a_resource_upgrade(
        old_interface,
        new_interface,
        {"Info": {"Resource": "已删除渠道"}},
    )

    assert plan["config"]["Info"]["Resource"] == "已删除渠道"
    assert plan["orphans"]["resources"][0]["name"] == "已删除渠道"
    assert plan["manualActions"] == [
        {
            "kind": "select-resource",
            "value": "已删除渠道",
            "reason": "resource-not-found-in-target-interface",
        }
    ]
    assert plan["readyToApply"] is False


def test_invalid_encoded_snapshot_is_preserved_and_requires_repair() -> None:
    interface = _interface(
        "1.0",
        task_name="每日心相",
        resource_name="官服",
    )
    config = {"Task": {"TaskSnapshot": "{not-json"}}

    plan = plan_m9a_resource_upgrade(interface, interface, config)

    assert plan["orphans"]["unparsedTaskSnapshot"] == "{not-json"
    assert plan["manualActions"] == [
        {
            "kind": "repair-task-snapshot",
            "reason": "task-snapshot-is-not-valid-json-object",
        }
    ]
    assert plan["readyToApply"] is False
    assert config["Task"]["TaskSnapshot"] == "{not-json"


def test_complete_plugin_script_wrapper_only_updates_plugin_data_config() -> None:
    old_interface = _interface(
        "1.0",
        task_name="旧每日心相",
        resource_name="官服",
    )
    new_interface = _interface(
        "2.0",
        task_name="每日心相",
        resource_name="官服",
    )
    inner_config = {
        "Info": {"Resource": "官服"},
        "Task": {
            "TaskSnapshot": {
                "taskOrder": ["旧每日心相"],
                "taskChecked": {"旧每日心相": True},
                "taskOptions": {},
            }
        },
    }
    wrapper = {
        "type": "PluginScriptConfig",
        "Meta": {"PluginTypeKey": "M9A", "FutureHostField": {"keep": True}},
        "Info": {"Name": "宿主脚本名称", "Other": "keep"},
        "PluginData": {
            "Config": json.dumps(inner_config, ensure_ascii=False),
            "OtherPluginField": {"keep": [1, 2, 3]},
        },
        "UnrelatedHostGroup": {"keep": "verbatim"},
    }

    plan = plan_m9a_resource_upgrade(old_interface, new_interface, wrapper)

    assert plan["configScope"] == "PluginData.Config"
    assert plan["config"]["Meta"] == wrapper["Meta"]
    assert plan["config"]["Info"] == wrapper["Info"]
    assert plan["config"]["UnrelatedHostGroup"] == wrapper["UnrelatedHostGroup"]
    assert (
        plan["config"]["PluginData"]["OtherPluginField"]
        == wrapper["PluginData"]["OtherPluginField"]
    )
    migrated_inner = json.loads(plan["config"]["PluginData"]["Config"])
    assert migrated_inner["Task"]["TaskSnapshot"]["taskOrder"] == ["每日心相"]
    assert wrapper["PluginData"]["Config"] == json.dumps(
        inner_config,
        ensure_ascii=False,
    )


def test_task_mapping_collision_is_preserved_and_requires_manual_resolution() -> None:
    old_interface = _interface(
        "1.0",
        task_name="旧任务甲",
        resource_name="官服",
        include_removed_task=True,
    )
    old_interface["task"][1]["entry"] = "Psychube"
    new_interface = _interface(
        "2.0",
        task_name="新任务",
        resource_name="官服",
    )
    config = {
        "Task": {
            "TaskSnapshot": {
                "taskOrder": ["旧任务甲", "旧限时任务"],
                "taskChecked": {"旧任务甲": True, "旧限时任务": False},
                "taskOptions": {"旧限时任务": {"Unknown": "keep"}},
            }
        }
    }

    plan = plan_m9a_resource_upgrade(old_interface, new_interface, config)

    collision = next(
        item
        for item in plan["orphans"]["tasks"]
        if item["reason"] == "multiple-source-tasks-map-to-one-target"
    )
    assert collision["taskId"] == "旧限时任务"
    assert collision["options"] == {"Unknown": "keep"}
    assert plan["manualActions"][0]["kind"] == "resolve-task-collision"
    assert plan["readyToApply"] is False


def test_incomplete_plugin_wrapper_never_rewrites_host_fields() -> None:
    interface = _interface(
        "1.0",
        task_name="每日心相",
        resource_name="官服",
    )
    wrapper = {
        "Meta": {"PluginTypeKey": "M9A"},
        "Info": {"Resource": "host-owned"},
        "PluginData": {"OtherPluginField": {"keep": True}},
    }

    with pytest.raises(ValueError, match="missing PluginData.Config"):
        plan_m9a_resource_upgrade(interface, interface, wrapper)

    assert wrapper["Info"]["Resource"] == "host-owned"
    assert wrapper["PluginData"] == {"OtherPluginField": {"keep": True}}


def test_resource_profile_trusts_project_interface_version(tmp_path) -> None:
    interface = _interface(
        "v4.0.1",
        task_name="每日心相",
        resource_name="官服",
    )
    (tmp_path / "interface.json").write_text(
        json.dumps(interface, ensure_ascii=False),
        encoding="utf-8",
    )
    (tmp_path / "requirements.txt").write_text(
        "maafw==v5.10.4\npydantic==2.11.7\n",
        encoding="utf-8",
    )

    profile = describe_m9a_resource(tmp_path)

    assert profile["resourceVersion"] == "v4.0.1"
    assert profile["versionSource"] == "projectInterface"
    assert profile["runtime"]["requirements"] == [
        "maafw==v5.10.4",
        "pydantic==2.11.7",
    ]
    assert profile["runtime"]["maafwRequirement"] == "maafw==v5.10.4"
    assert profile["capabilities"]["agentCount"] == 0
    json.dumps(profile, ensure_ascii=False)


def test_missing_project_interface_version_is_rejected() -> None:
    old_interface = _interface(
        None,
        task_name="每日心相",
        resource_name="官服",
    )
    new_interface = _interface(
        "2.0",
        task_name="每日心相",
        resource_name="官服",
    )

    with pytest.raises(ValueError, match="does not declare version"):
        plan_m9a_resource_upgrade(old_interface, new_interface, {})
