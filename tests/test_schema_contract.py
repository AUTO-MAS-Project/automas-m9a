"""M9A schema 与宿主权威根的契约回归。

权威根定义在宿主 ``app/configuration/roots/script.py`` 的 ``M9AScript`` /
``M9AUser``。宿主写入校验点 ``app/configuration/v2/entry.py::set_many``
会对每个 ``group.field`` 做 ``field not in model_fields -> AttributeError``，
且是先全量校验再提交——一个越界字段会回滚整笔写入请求。因此插件广播出
去的 schema 必须是权威根的子集，默认值也必须与权威根一致。
"""

from __future__ import annotations

import json

from automas_script_maafw.schema import USER_GROUPS
from automas_script_maafw_pack_m9a.schema import (
    M9A_SCRIPT_GROUPS,
    M9A_USER_GROUPS,
)


# 逐字转录自宿主 app/configuration/roots/script.py::M9AUser。
# Info 继承 _BaseInfoGroup（Name/Status/RemainedDay/前后置脚本/Notes/Tag），
# Notify 是 _CommonNotifyGroup（六个字段，无 CustomWebhooks），
# 自定义 webhook 是独立集合 M9AUser.Notify_CustomWebhooks。
M9A_USER_ROOT_FIELDS: dict[str, frozenset[str]] = {
    "Info": frozenset(
        {
            "Name",
            "Status",
            "RemainedDay",
            "IfScriptBeforeTask",
            "ScriptBeforeTask",
            "IfScriptAfterTask",
            "ScriptAfterTask",
            "Notes",
            "Tag",
            "Resource",
            "Account",
            "Password",
            "Controller",
        }
    ),
    "Task": frozenset({"AvailableTasks", "Queue", "SelectedPreset", "TaskSnapshot"}),
    "Device": frozenset(
        {"AdbAddress", "HWnd", "PlayCoverAddress", "PlayCoverUuid"}
    ),
    "Data": frozenset(
        {
            "LastProxyDate",
            "LastPsychubeDate",
            "LastLimboMonth",
            "LastLucidscapeMonth",
            "ProxyTimes",
            "IfPassCheck",
            "LastProxyStatus",
            "PeriodTaskRecords",
        }
    ),
    "Notify": frozenset(
        {
            "Enabled",
            "IfSendStatistic",
            "IfSendMail",
            "ToAddress",
            "IfServerChan",
            "ServerChanKey",
        }
    ),
}


def _group(groups, key):
    return next(group for group in groups if group.key == key)


def _fields(groups, key):
    return {field.name: field for field in _group(groups, key).fields}


def test_user_schema_stays_within_authoritative_m9a_user_root() -> None:
    """M9A_USER_GROUPS 不得声明权威根上不存在的分组或字段。"""

    offenders: list[str] = []
    for group in M9A_USER_GROUPS:
        allowed = M9A_USER_ROOT_FIELDS.get(group.key)
        if allowed is None:
            offenders.append(f"M9AUser.{group.key}")
            continue
        offenders.extend(
            f"M9AUser.{group.key}.{field.name}"
            for field in group.fields
            if field.name not in allowed
        )

    assert offenders == []


def test_user_schema_drops_custom_webhooks_but_keeps_notify_surface() -> None:
    """上游 Notify.CustomWebhooks 必须被剔除，其余通知字段与顺序不变。"""

    upstream_notify = [field.name for field in _group(USER_GROUPS, "Notify").fields]
    assert "CustomWebhooks" in upstream_notify, "上游已不再声明该字段，本过滤可以移除"

    m9a_notify = [field.name for field in _group(M9A_USER_GROUPS, "Notify").fields]
    assert m9a_notify == [
        name for name in upstream_notify if name != "CustomWebhooks"
    ]
    assert m9a_notify == [
        "Enabled",
        "IfSendStatistic",
        "IfSendMail",
        "ToAddress",
        "IfServerChan",
        "ServerChanKey",
    ]


def test_user_schema_keeps_other_groups_identical_to_upstream() -> None:
    """除 Notify 外的用户分组必须与上游 MaaFW 表面逐字一致。"""

    upstream = {
        group.key: [field.name for field in group.fields]
        for group in USER_GROUPS
        if group.key != "Notify"
    }
    actual = {
        group.key: [field.name for field in group.fields]
        for group in M9A_USER_GROUPS
        if group.key != "Notify"
    }
    assert actual == upstream


def test_script_run_defaults_match_authoritative_m9a_root() -> None:
    """失败重试 / 单次超时必须是 M9A 传统值，不是上游 MaaFW 的 1 / 30。"""

    run_fields = _fields(M9A_SCRIPT_GROUPS, "Run")
    # app/configuration/roots/script.py::M9AScript.RunGroup
    assert run_fields["RunTimesLimit"].default == 3
    assert run_fields["RunTimeLimit"].default == 10


def test_script_period_task_defaults_are_empty_lists() -> None:
    """周期任务按 task.name 存储，schema 层不得写死 interface 的 entry 名。

    runner 端 ``_filter_period_once_tasks`` / ``_mark_period_tasks_completed``
    都是 ``task.name in daily_tasks`` 取交集，而 M9A 的 task.name 是中文
    （每日心相 / 自动深眠 / 自动醒梦），entry 才是 Psychube / Limbo /
    Lucidscape，写 entry 名一条都匹配不上；权威根默认同样是空列表。
    """

    run_fields = _fields(M9A_SCRIPT_GROUPS, "Run")
    for name in ("DailyOnceTasks", "WeeklyOnceTasks", "MonthlyOnceTasks"):
        assert run_fields[name].default == "[ ]"
        assert json.loads(run_fields[name].default) == []


def test_script_info_defaults_and_path_hint() -> None:
    info_fields = _fields(M9A_SCRIPT_GROUPS, "Info")
    # app/configuration/roots/script.py::M9AScript.InfoGroup.Name（中间有空格）
    assert info_fields["Name"].default == "新 M9A 脚本"
    assert info_fields["Path"].label == "M9A 项目路径"
    assert info_fields["Path"].placeholder == "选择包含 interface.json 的 M9A 项目目录"


def test_script_schema_keeps_upstream_group_and_field_layout() -> None:
    """M9A 只改默认值与 Path 文案，不得增删上游脚本字段。"""

    from automas_script_maafw.schema import SCRIPT_GROUPS

    upstream = {
        group.key: [field.name for field in group.fields] for group in SCRIPT_GROUPS
    }
    actual = {
        group.key: [field.name for field in group.fields]
        for group in M9A_SCRIPT_GROUPS
    }
    assert actual == upstream
