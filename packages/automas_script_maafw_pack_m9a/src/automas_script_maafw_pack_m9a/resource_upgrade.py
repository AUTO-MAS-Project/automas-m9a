from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from automas_maafw_interface.loader import load_interface_model
from automas_maafw_interface.models import (
    MaaFWInterface,
    MaaFWOption,
    MaaFWTask,
)

RESOURCE_PROFILE_SCHEMA_VERSION = 1
RESOURCE_UPGRADE_PLAN_SCHEMA_VERSION = 1


def describe_m9a_resource(source_path: str | Path) -> dict[str, Any]:
    """Describe an imported M9A resource using a JSON-only service contract."""

    source_root = _normalize_source_root(source_path)
    interface_base = _find_interface_base(source_root)
    interface = load_interface_model(interface_base)
    _require_m9a_interface(interface)
    resource_version = _require_interface_version(interface)
    requirements = _read_runtime_requirements(source_root)
    agents = _object_list(interface.agent)

    return {
        "schemaVersion": RESOURCE_PROFILE_SCHEMA_VERSION,
        "kind": "maafw.resource-profile",
        "projectId": "m9a",
        "packKey": "m9a",
        "resourceVersion": resource_version,
        "versionSource": "projectInterface",
        "interfacePath": str(
            next(
                path
                for path in (
                    interface_base / "interface.json",
                    interface_base / "interface.jsonc",
                )
                if path.is_file()
            ).relative_to(source_root)
        ).replace("\\", "/"),
        "interface": interface.model_dump(mode="json", by_alias=True),
        "runtime": {
            "requirements": requirements,
            "maafwRequirement": _find_requirement(requirements, "maafw"),
        },
        "capabilities": {
            "controllers": [
                {
                    "name": controller.name,
                    "type": controller.type,
                    "label": controller.label,
                }
                for controller in interface.controller
            ],
            "resources": [
                {
                    "name": resource.name,
                    "label": resource.label,
                    "controller": list(resource.controller or []),
                }
                for resource in interface.resource
            ],
            "agentCount": len(agents),
            "taskCount": len(interface.task),
            "presetCount": len(interface.preset),
        },
    }


def plan_m9a_resource_upgrade(
    old_interface: MaaFWInterface | Mapping[str, Any] | str | Path,
    new_interface: MaaFWInterface | Mapping[str, Any] | str | Path,
    config: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a lossless, JSON-compatible M9A resource upgrade plan.

    The function never mutates the caller's configuration. Values that cannot
    be represented by the new ProjectInterface remain in ``orphans`` together
    with the complete original task snapshot, allowing the resource manager to
    persist or roll back the plan without relying on plugin-owned model types.
    """

    old_model = _coerce_interface(old_interface)
    new_model = _coerce_interface(new_interface)
    _require_m9a_interface(old_model)
    _require_m9a_interface(new_model)
    from_version = _require_interface_version(old_model)
    to_version = _require_interface_version(new_model)
    migrated_config = _json_clone(config)
    config_scope, config_scope_encoding = _locate_plugin_config(migrated_config)

    warnings: list[str] = []
    manual_actions: list[dict[str, Any]] = []
    mappings: list[dict[str, Any]] = []
    orphans: dict[str, Any] = {
        "tasks": [],
        "taskOptions": {},
        "optionValues": {},
        "resources": [],
    }

    task_container = config_scope.get("Task")
    if isinstance(task_container, dict) and "TaskSnapshot" in task_container:
        raw_snapshot = task_container.get("TaskSnapshot")
        snapshot, encoded, parsed = _decode_snapshot(raw_snapshot)
        if not parsed:
            orphans["unparsedTaskSnapshot"] = _json_clone(raw_snapshot)
            manual_actions.append(
                {
                    "kind": "repair-task-snapshot",
                    "reason": "task-snapshot-is-not-valid-json-object",
                }
            )
            warnings.append(
                "TaskSnapshot 不是有效的 JSON 对象，原值已保留到 orphans，"
                "应用升级前需要人工修复"
            )
        migrated_snapshot = _migrate_snapshot(
            snapshot,
            old_model,
            new_model,
            mappings=mappings,
            orphans=orphans,
            manual_actions=manual_actions,
            warnings=warnings,
        )
        task_container["TaskSnapshot"] = (
            json.dumps(migrated_snapshot, ensure_ascii=False)
            if encoded
            else migrated_snapshot
        )

        selected_preset = task_container.get("SelectedPreset")
        if (
            isinstance(selected_preset, str)
            and selected_preset
            and selected_preset not in {preset.name for preset in new_model.preset}
        ):
            orphans["selectedPreset"] = selected_preset
            manual_actions.append(
                {
                    "kind": "select-preset",
                    "value": selected_preset,
                    "reason": "preset-not-found-in-target-interface",
                }
            )
            warnings.append(
                f"目标资源不再声明 preset {selected_preset!r}，原值已保留到 orphans"
            )

    _plan_resource_selection(
        config_scope,
        old_model,
        new_model,
        orphans=orphans,
        manual_actions=manual_actions,
        warnings=warnings,
    )
    _remove_empty_orphan_sections(orphans)
    _store_plugin_config_scope(
        migrated_config,
        config_scope,
        config_scope_encoding,
    )

    return {
        "schemaVersion": RESOURCE_UPGRADE_PLAN_SCHEMA_VERSION,
        "kind": "maafw.resource-upgrade-plan",
        "projectId": "m9a",
        "packKey": "m9a",
        "fromVersion": from_version,
        "toVersion": to_version,
        "versionSource": "projectInterface",
        "configScope": (
            "PluginData.Config"
            if config_scope is not migrated_config
            else "plugin-config"
        ),
        "config": migrated_config,
        "mappings": {"tasks": mappings},
        "orphans": orphans,
        "manualActions": manual_actions,
        "warnings": warnings,
        "lossless": True,
        "readyToApply": not manual_actions,
    }


def _migrate_snapshot(
    snapshot: dict[str, Any],
    old_interface: MaaFWInterface,
    new_interface: MaaFWInterface,
    *,
    mappings: list[dict[str, Any]],
    orphans: dict[str, Any],
    manual_actions: list[dict[str, Any]],
    warnings: list[str],
) -> dict[str, Any]:
    old_by_name = {task.name: task for task in old_interface.task}
    new_by_name = {task.name: task for task in new_interface.task}
    new_by_entry = _unique_tasks_by_entry(new_interface.task)

    raw_order = _string_list(snapshot.get("taskOrder"))
    raw_checked = _bool_mapping(snapshot.get("taskChecked"))
    raw_options = _mapping(snapshot.get("taskOptions"))
    referenced_tasks = _ordered_unique(
        [*raw_order, *raw_checked.keys(), *raw_options.keys()]
    )

    task_targets: dict[str, str] = {}
    migrated_order: list[str] = []
    migrated_checked: dict[str, bool] = {}
    migrated_options: dict[str, dict[str, Any]] = {}

    for task_id in referenced_tasks:
        old_task = old_by_name.get(task_id)
        new_task, strategy = _resolve_target_task(
            task_id,
            old_task,
            new_by_name,
            new_by_entry,
        )
        if new_task is None:
            orphan_task = {
                "taskId": task_id,
                "entry": old_task.entry if old_task is not None else None,
                "orderIndex": raw_order.index(task_id)
                if task_id in raw_order
                else None,
                "checked": raw_checked.get(task_id),
                "options": _json_clone(raw_options.get(task_id, {})),
                "reason": "task-not-found-in-target-interface",
            }
            orphans["tasks"].append(orphan_task)
            warnings.append(
                f"目标资源无法识别任务 {task_id!r}，原任务配置已保留到 orphans"
            )
            continue

        target_name = new_task.name
        previous_source = next(
            (
                source_name
                for source_name, mapped_name in task_targets.items()
                if mapped_name == target_name
            ),
            None,
        )
        if previous_source is not None and previous_source != task_id:
            orphans["tasks"].append(
                {
                    "taskId": task_id,
                    "entry": old_task.entry if old_task is not None else None,
                    "orderIndex": raw_order.index(task_id)
                    if task_id in raw_order
                    else None,
                    "checked": raw_checked.get(task_id),
                    "options": _json_clone(raw_options.get(task_id, {})),
                    "targetTask": target_name,
                    "conflictsWith": previous_source,
                    "reason": "multiple-source-tasks-map-to-one-target",
                }
            )
            manual_actions.append(
                {
                    "kind": "resolve-task-collision",
                    "fromTask": task_id,
                    "targetTask": target_name,
                    "conflictsWith": previous_source,
                    "reason": "multiple-source-tasks-map-to-one-target",
                }
            )
            warnings.append(
                f"任务 {task_id!r} 与 {previous_source!r} 同时映射到 "
                f"{target_name!r}，冲突配置已保留到 orphans"
            )
            continue
        task_targets[task_id] = target_name
        if target_name not in migrated_order and task_id in raw_order:
            migrated_order.append(target_name)
        if task_id in raw_checked:
            migrated_checked[target_name] = raw_checked[task_id]
        mappings.append(
            {
                "fromTask": task_id,
                "fromEntry": old_task.entry if old_task is not None else None,
                "toTask": target_name,
                "toEntry": new_task.entry,
                "strategy": strategy,
            }
        )

    for new_task in new_interface.task:
        if new_task.name not in migrated_order:
            migrated_order.append(new_task.name)
        migrated_checked.setdefault(new_task.name, False)

    for old_task_name, option_values in raw_options.items():
        target_task_name = task_targets.get(old_task_name)
        if target_task_name is None:
            if old_task_name not in {item.get("taskId") for item in orphans["tasks"]}:
                orphans["taskOptions"][old_task_name] = _json_clone(option_values)
            continue
        target_task = new_by_name[target_task_name]
        accepted, rejected = _migrate_task_options(
            option_values,
            target_task,
            new_interface,
        )
        migrated_options[target_task_name] = accepted
        if rejected:
            orphans["optionValues"][old_task_name] = rejected
            warnings.append(
                f"任务 {old_task_name!r} 有 {len(rejected)} 个选项值无法映射，"
                "原值已保留到 orphans"
            )

    # Preserve the exact source snapshot independently of the active migrated
    # view. This is the lossless rollback/recovery anchor for future migrations.
    orphans["originalTaskSnapshot"] = _json_clone(snapshot)
    return {
        **{
            key: _json_clone(value)
            for key, value in snapshot.items()
            if key not in {"taskOrder", "taskChecked", "taskOptions"}
        },
        "taskOrder": migrated_order,
        "taskChecked": migrated_checked,
        "taskOptions": migrated_options,
    }


def _resolve_target_task(
    task_id: str,
    old_task: MaaFWTask | None,
    new_by_name: dict[str, MaaFWTask],
    new_by_entry: dict[str, MaaFWTask],
) -> tuple[MaaFWTask | None, str]:
    if task_id in new_by_name:
        return new_by_name[task_id], "task-name"
    if old_task is not None and old_task.entry in new_by_entry:
        return new_by_entry[old_task.entry], "entry"
    if task_id in new_by_entry:
        return new_by_entry[task_id], "entry-id"
    return None, "unmapped"


def _migrate_task_options(
    values: Any,
    target_task: MaaFWTask,
    new_interface: MaaFWInterface,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(values, Mapping):
        return {}, {"__raw__": _json_clone(values)}
    option_names = _task_option_names(target_task, new_interface)
    accepted: dict[str, Any] = {}
    rejected: dict[str, Any] = {}
    for option_name, value in values.items():
        if not isinstance(option_name, str) or option_name not in option_names:
            rejected[str(option_name)] = _json_clone(value)
            continue
        option = new_interface.option.get(option_name)
        normalized, orphan = _validate_option_value(option, value)
        if normalized is not None:
            accepted[option_name] = normalized
        if orphan is not None:
            rejected[option_name] = orphan
    return accepted, rejected


def _task_option_names(
    task: MaaFWTask,
    interface: MaaFWInterface,
) -> set[str]:
    names = set(task.option or [])
    names.update(interface.global_option or [])
    # TaskSnapshot is shared with controller/resource configuration in current
    # MaaFW script config. Keep every option declared by the target interface
    # active rather than falsely orphaning valid controller/resource values.
    for controller in interface.controller:
        names.update(controller.option or [])
    for resource in interface.resource:
        names.update(resource.option or [])
    for option_name in list(names):
        _collect_nested_option_names(option_name, interface.option, names)
    return names


def _collect_nested_option_names(
    option_name: str,
    options: dict[str, MaaFWOption],
    target: set[str],
) -> None:
    option = options.get(option_name)
    if option is None:
        return
    for case in option.cases or []:
        for child_name in case.option or []:
            if child_name in target:
                continue
            target.add(child_name)
            _collect_nested_option_names(child_name, options, target)


def _validate_option_value(
    option: MaaFWOption | None,
    value: Any,
) -> tuple[Any | None, Any | None]:
    if option is None:
        return None, _json_clone(value)
    if option.type in {"select", "scan_select", "switch"}:
        allowed = {case.name for case in option.cases or []}
        if isinstance(value, str) and (not allowed or value in allowed):
            return value, None
        return None, _json_clone(value)
    if option.type == "checkbox":
        if not isinstance(value, list):
            return None, _json_clone(value)
        allowed = {case.name for case in option.cases or []}
        accepted = [item for item in value if isinstance(item, str) and item in allowed]
        rejected = [
            _json_clone(item)
            for item in value
            if not isinstance(item, str) or item not in allowed
        ]
        return accepted, rejected or None
    if option.type in {"input", "hotkey"}:
        if not isinstance(value, Mapping):
            return None, _json_clone(value)
        allowed = (
            {item.name for item in option.inputs or []}
            if option.type == "input"
            else {item.name for item in option.hotkeys or []}
        )
        accepted = {
            key: item
            for key, item in value.items()
            if isinstance(key, str) and key in allowed and isinstance(item, str)
        }
        rejected = {
            str(key): _json_clone(item)
            for key, item in value.items()
            if key not in accepted
        }
        return accepted, rejected or None
    return _json_clone(value), None


def _plan_resource_selection(
    config: dict[str, Any],
    old_interface: MaaFWInterface,
    new_interface: MaaFWInterface,
    *,
    orphans: dict[str, Any],
    manual_actions: list[dict[str, Any]],
    warnings: list[str],
) -> None:
    info = config.get("Info")
    if not isinstance(info, dict):
        return
    selected = info.get("Resource")
    if not isinstance(selected, str) or not selected.strip():
        return
    selected = selected.strip()
    if any(resource.name == selected for resource in new_interface.resource):
        return

    old_resource = next(
        (resource for resource in old_interface.resource if resource.name == selected),
        None,
    )
    target = _match_resource(old_resource, new_interface)
    if target is not None:
        info["Resource"] = target.name
        return

    orphan = {
        "name": selected,
        "definition": (
            old_resource.model_dump(mode="json") if old_resource is not None else None
        ),
        "reason": "resource-not-found-in-target-interface",
    }
    orphans["resources"].append(orphan)
    manual_actions.append(
        {
            "kind": "select-resource",
            "value": selected,
            "reason": "resource-not-found-in-target-interface",
        }
    )
    warnings.append(
        f"目标资源不再声明 resource {selected!r}，原选择已保留且需要用户确认"
    )


def _match_resource(old_resource: Any, new_interface: MaaFWInterface) -> Any:
    if old_resource is None:
        return None
    old_paths = tuple(old_resource.path)
    by_path = [
        resource
        for resource in new_interface.resource
        if tuple(resource.path) == old_paths
    ]
    if len(by_path) == 1:
        return by_path[0]
    return None


def _coerce_interface(
    value: MaaFWInterface | Mapping[str, Any] | str | Path,
) -> MaaFWInterface:
    if isinstance(value, (str, Path)):
        source_root = _normalize_source_root(value)
        return load_interface_model(_find_interface_base(source_root))
    if isinstance(value, MaaFWInterface) or hasattr(value, "model_dump"):
        payload = value.model_dump(mode="json", by_alias=True)
    elif isinstance(value, Mapping):
        payload = dict(value)
    else:
        raise TypeError("M9A interface must be a path, JSON object or stable DTO")
    return MaaFWInterface.model_validate(payload)


def _normalize_source_root(source_path: str | Path) -> Path:
    source = Path(source_path).resolve()
    if source.is_file():
        if source.name not in {"interface.json", "interface.jsonc"}:
            raise ValueError(
                "M9A resource file must be interface.json or interface.jsonc"
            )
        source = source.parent
    if not source.is_dir():
        raise ValueError(f"M9A resource directory does not exist: {source}")
    return source


def _find_interface_base(source_root: Path) -> Path:
    for candidate in (source_root, source_root / "assets"):
        if (candidate / "interface.json").is_file() or (
            candidate / "interface.jsonc"
        ).is_file():
            return candidate
    raise ValueError(
        "M9A resource does not contain interface.json or interface.jsonc "
        "at the release root or assets/"
    )


def _read_runtime_requirements(source_root: Path) -> list[str]:
    candidates = [source_root / "requirements.txt"]
    if source_root.name.casefold() == "assets":
        candidates.append(source_root.parent / "requirements.txt")
    else:
        candidates.append(source_root / "assets" / "requirements.txt")
    requirements_path = next(
        (path for path in candidates if path.is_file()),
        None,
    )
    if requirements_path is None:
        return []

    requirements: list[str] = []
    for raw_line in requirements_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "--")):
            continue
        requirements.append(line)
    return requirements


def _find_requirement(requirements: list[str], name: str) -> str | None:
    normalized_name = name.casefold().replace("_", "-")
    for requirement in requirements:
        distribution = requirement.split(";", 1)[0].strip()
        distribution = distribution.split("[", 1)[0]
        for separator in ("===", "==", "~=", ">=", "<=", "!=", ">", "<", "@"):
            distribution = distribution.split(separator, 1)[0]
        if distribution.strip().casefold().replace("_", "-") == normalized_name:
            return requirement
    return None


def _require_m9a_interface(interface: MaaFWInterface) -> None:
    if interface.name.strip().casefold() != "m9a":
        raise ValueError(
            f"resource does not declare the M9A ProjectInterface: {interface.name!r}"
        )


def _require_interface_version(interface: MaaFWInterface) -> str:
    version = str(interface.version or "").strip()
    if not version:
        raise ValueError(
            "M9A ProjectInterface does not declare version; "
            "directory names are not a trusted resource version source"
        )
    return version


def _decode_snapshot(value: Any) -> tuple[dict[str, Any], bool, bool]:
    if isinstance(value, Mapping):
        return _json_clone(value), False, True
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError:
            return {}, True, False
        if not isinstance(decoded, Mapping):
            return {}, True, False
        return _json_clone(decoded), True, True
    return {}, False, False


def _locate_plugin_config(
    config: dict[str, Any],
) -> tuple[dict[str, Any], str | None]:
    plugin_data = config.get("PluginData")
    if not isinstance(plugin_data, dict):
        return config, None
    if "Config" not in plugin_data:
        raise ValueError(
            "PluginScriptConfig wrapper is missing PluginData.Config; "
            "refusing to treat host fields as plugin configuration"
        )

    raw_value = plugin_data.get("Config")
    if isinstance(raw_value, dict):
        return raw_value, "mapping"
    if isinstance(raw_value, str):
        try:
            decoded = json.loads(raw_value)
        except json.JSONDecodeError as exc:
            raise ValueError("PluginData.Config is not valid JSON") from exc
        if not isinstance(decoded, dict):
            raise TypeError("PluginData.Config must contain a JSON object")
        return decoded, "json-string"
    raise TypeError("PluginData.Config must be a JSON object or encoded JSON object")


def _store_plugin_config_scope(
    config: dict[str, Any],
    plugin_config: dict[str, Any],
    encoding: str | None,
) -> None:
    if encoding is None:
        return
    plugin_data = config["PluginData"]
    plugin_data["Config"] = (
        json.dumps(plugin_config, ensure_ascii=False)
        if encoding == "json-string"
        else plugin_config
    )


def _unique_tasks_by_entry(tasks: list[MaaFWTask]) -> dict[str, MaaFWTask]:
    counts: dict[str, int] = {}
    for task in tasks:
        counts[task.entry] = counts.get(task.entry, 0) + 1
    return {task.entry: task for task in tasks if counts[task.entry] == 1}


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _bool_mapping(value: Any) -> dict[str, bool]:
    return (
        {str(key): bool(item) for key, item in value.items() if isinstance(key, str)}
        if isinstance(value, Mapping)
        else {}
    )


def _string_list(value: Any) -> list[str]:
    return (
        [item for item in value if isinstance(item, str)]
        if isinstance(value, list)
        else []
    )


def _object_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    return [value] if value is not None else []


def _ordered_unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


def _remove_empty_orphan_sections(orphans: dict[str, Any]) -> None:
    for key in list(orphans):
        if orphans[key] in (None, [], {}):
            orphans.pop(key)


def _json_clone(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False))
    except (TypeError, ValueError) as exc:
        raise TypeError(
            "M9A resource upgrade contract accepts JSON values only"
        ) from exc


__all__ = [
    "RESOURCE_PROFILE_SCHEMA_VERSION",
    "RESOURCE_UPGRADE_PLAN_SCHEMA_VERSION",
    "describe_m9a_resource",
    "plan_m9a_resource_upgrade",
]
