import json
from types import SimpleNamespace

from automas_maafw_interface.models import MaaFWOption, MaaFWOptionCase
from automas_script_maafw_pack_m9a.migration import _build_user_payload


def _m9a_interface() -> SimpleNamespace:
    """M9A interface 的最小替身。

    关键点：M9A 的 ``task.name`` 是中文，``entry`` 才是
    Psychube / Limbo / Lucidscape（对照宿主
    ``app/task/M9A/AutoProxy.py::ENTRY_FALLBACK_NAMES``）。
    """

    return SimpleNamespace(
        task=[
            SimpleNamespace(name="启动游戏", entry="StartUp", label=None),
            SimpleNamespace(name="每日心相", entry="Psychube", label=None),
            SimpleNamespace(name="自动深眠", entry="Limbo", label=None),
            SimpleNamespace(name="自动醒梦", entry="Lucidscape", label=None),
            SimpleNamespace(name="领取奖励", entry="Award", label=None),
        ],
        option={
            "关卡选择": MaaFWOption(
                type="select",
                cases=[
                    MaaFWOptionCase(name="第一章"),
                    MaaFWOptionCase(name="第二章"),
                ],
            )
        },
    )


def test_user_migration_does_not_emit_script_connection_overrides() -> None:
    payload = _build_user_payload(
        raw_user={
            "Info": {
                "Name": "M9A 用户",
                "Controller": "legacy-adb",
                "Resource": "legacy-resource",
            },
            "Task": {"Queue": []},
            "Data": {},
            "Notify": {},
        },
        interface=SimpleNamespace(task=[], option={}),
    )

    assert payload["Info"] == {"Name": "M9A 用户"}
    assert "Controller" not in payload["Info"]
    assert "Resource" not in payload["Info"]


def test_user_migration_translates_legacy_queue_into_task_snapshot() -> None:
    """r6 的 ``Task.Queue`` 必须翻译成 runner 唯一消费的 ``Task.TaskSnapshot``。

    runner 端只读 ``Task.TaskSnapshot``
    （automas_script_maafw/runner_task.py::_build_run_plan），
    整个 automas_script_maafw 包不存在任何对 ``Task.Queue`` 的读取，
    所以翻译一旦丢失，用户的勾选顺序与逐任务 option 会静默清空。
    """

    payload = _build_user_payload(
        raw_user={
            "Info": {"Name": "M9A 用户"},
            "Task": {
                "Queue": [
                    {"name": "启动游戏", "entry": "StartUp"},
                    {"name": "自动深眠", "entry": "Limbo"},
                    {
                        "name": "每日心相",
                        "entry": "Psychube",
                        "options": [{"name": "关卡选择", "index": 1}],
                    },
                ]
            },
            "Data": {},
            "Notify": {},
        },
        interface=_m9a_interface(),
    )

    snapshot = json.loads(payload["Task"]["TaskSnapshot"])
    # 保留队列顺序，启动/关闭这类保留任务不进快照
    assert snapshot["taskOrder"][:2] == ["自动深眠", "每日心相"]
    assert set(snapshot["taskOrder"]) == {
        "启动游戏",
        "每日心相",
        "自动深眠",
        "自动醒梦",
        "领取奖励",
    }
    assert snapshot["taskChecked"] == {
        "启动游戏": False,
        "每日心相": True,
        "自动深眠": True,
        "自动醒梦": False,
        "领取奖励": False,
    }
    # option 按 index 还原成 case 名，而不是丢弃
    assert snapshot["taskOptions"]["每日心相"] == {"关卡选择": "第二章"}
    assert payload["Task"]["SelectedPreset"] == ""


def test_user_migration_translates_period_dates_into_records_by_task_name() -> None:
    """周期日期必须翻译成按 ``task.name`` 索引的 ``Data.PeriodTaskRecords``。

    runner 端 ``_filter_period_once_tasks`` 用 ``records[period].get(task.name)``
    比对，键必须是 task.name（中文），不能是 entry。
    """

    payload = _build_user_payload(
        raw_user={
            "Info": {"Name": "M9A 用户"},
            "Task": {"Queue": []},
            "Data": {
                "LastPsychubeDate": "2026-07-26",
                "LastLimboMonth": "2026-07",
                "LastLucidscapeMonth": "2026-06",
            },
            "Notify": {},
        },
        interface=_m9a_interface(),
    )

    records = json.loads(payload["Data"]["PeriodTaskRecords"])
    assert records["daily"] == {"每日心相": "2026-07-26"}
    assert records["weekly"] == {}
    assert records["monthly"] == {"自动深眠": "2026-07", "自动醒梦": "2026-06"}


def test_user_migration_period_records_fall_back_to_epoch_defaults() -> None:
    """旧配置缺字段时落到远古日期，保证升级当天仍会跑一次周期任务。"""

    payload = _build_user_payload(
        raw_user={
            "Info": {"Name": "M9A 用户"},
            "Task": {"Queue": []},
            "Data": {},
            "Notify": {},
        },
        interface=_m9a_interface(),
    )

    records = json.loads(payload["Data"]["PeriodTaskRecords"])
    assert records["daily"] == {"每日心相": "2000-01-01"}
    assert records["monthly"] == {"自动深眠": "2000-01", "自动醒梦": "2000-01"}


def test_user_migration_notify_payload_stays_within_authoritative_root() -> None:
    """迁移产物的 Notify 组不得带上权威根没有的字段（如 CustomWebhooks）。"""

    payload = _build_user_payload(
        raw_user={
            "Info": {"Name": "M9A 用户"},
            "Task": {"Queue": []},
            "Data": {},
            "Notify": {
                "Enabled": True,
                "IfServerChan": True,
                "ServerChanKey": "sct-key",
                "CustomWebhooks": {"a": {"Url": "https://example.invalid"}},
            },
        },
        interface=_m9a_interface(),
    )

    assert "CustomWebhooks" not in payload["Notify"]
    assert payload["Notify"] == {
        "Enabled": True,
        "IfServerChan": True,
        "ServerChanKey": "sct-key",
    }
