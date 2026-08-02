from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import (
    M9ANotificationContent,
    M9APackDefinition,
    M9APeriodRule,
)
from .resource_upgrade import (
    describe_m9a_resource,
    plan_m9a_resource_upgrade,
)

PERIOD_RULES = [
    M9APeriodRule(task="Psychube", period="daily"),
    M9APeriodRule(task="Limbo", period="monthly"),
    M9APeriodRule(task="Lucidscape", period="monthly"),
]

DEFAULT_TASK_QUEUE = [
    "StartUp",
    "Psychube",
    "Limbo",
    "Lucidscape",
    "Awards",
    "Close1999",
]

RESERVED_TASK_SEMANTICS = {
    "Psychube": {"period": "daily", "label": "每日心相"},
    "Limbo": {"period": "monthly", "label": "自动深眠"},
    "Lucidscape": {"period": "monthly", "label": "自动醒梦"},
}


class M9APackService:
    """maafw.pack.m9a.v1 service."""

    def get_definition(self) -> M9APackDefinition:
        return M9APackDefinition(
            key="m9a",
            display_name="M9A",
            project_repo="MAA1999/M9A",
            interface_path="interface.json",
            supported_controllers=["adb", "win32"],
            # Controller, resource and preset names are supplied by the live
            # ProjectInterface. M9A release values are case-sensitive and may
            # differ between resource versions, so fallback metadata must not
            # invent selections that the imported interface does not expose.
            default_controller=None,
            default_resource=None,
            default_preset=None,
            default_task_queue=DEFAULT_TASK_QUEUE,
            period_rules=PERIOD_RULES,
            reserved_task_semantics=RESERVED_TASK_SEMANTICS,
            icon="automas_script_maafw_pack_m9a:assets/m9a.png",
            notes="M9A 专项插件包 — 重返未来：1999 自动化",
            framework="maafw",
            capabilities=[
                "period_rules",
                "notification_translation",
                "resource_profile_v1",
                "resource_upgrade_plan_v1",
            ],
        )

    def describe_resource(self, source_path: str) -> dict[str, Any]:
        """Return a JSON-only M9A resource profile for project-store import."""

        return describe_m9a_resource(source_path)

    def plan_resource_upgrade(
        self,
        old_interface: Any,
        new_interface: Any,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """Plan an in-plugin resource-version upgrade without mutating config.

        This contract is separate from non-plugin-to-plugin migration.  The
        latter remains the responsibility of an external migration tool.
        """

        return plan_m9a_resource_upgrade(old_interface, new_interface, config)

    def translate_notification(
        self,
        result: Any,
        *,
        script_name: str = "M9A",
        user_name: str = "",
        started_at: str | None = None,
        ended_at: str | None = None,
    ) -> M9ANotificationContent:
        payload = _to_mapping(result)
        success = bool(payload.get("success"))
        completed_tasks = [
            str(item)
            for item in payload.get("completedTasks", [])
            if str(item).strip()
        ]
        failed_task = str(payload.get("failedTask") or "").strip()
        error_message = str(payload.get("errorMessage") or "").strip()

        subject = user_name or script_name or "M9A"
        title = f"{subject} 的 M9A 任务已完成" if success else f"{subject} 的 M9A 任务未完成"
        lines = []
        if started_at or ended_at:
            lines.append(f"开始时间: {started_at or '-'}")
            lines.append(f"结束时间: {ended_at or datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        if completed_tasks:
            lines.append("已完成任务: " + ", ".join(completed_tasks))
        else:
            lines.append("已完成任务: 无")
        if failed_task:
            lines.append(f"失败任务: {failed_task}")
        if error_message:
            lines.append(f"失败原因: {error_message}")
        if not error_message and not success:
            lines.append("失败原因: MaaFW runner 未返回成功状态")
        return M9ANotificationContent(title=title, text="\n".join(lines))

def _to_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        data = value.model_dump(mode="json")
        return data if isinstance(data, dict) else {}
    if hasattr(value, "__dict__"):
        return {
            key: item
            for key, item in vars(value).items()
            if not key.startswith("_")
        }
    return {}
