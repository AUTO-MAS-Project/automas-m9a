from automas_script_maafw_pack_m9a.service import M9APackService


def test_pack_fallback_metadata_uses_current_m9a_entries() -> None:
    definition = M9APackService().get_definition()

    assert definition.default_controller is None
    assert definition.default_resource is None
    assert definition.default_preset is None
    assert definition.resource_contract_version == 1
    assert definition.resource_version_source == "projectInterface"
    assert definition.resource_service_key == "maafw.pack.m9a.v1"
    assert definition.resource_upgrade_mode == "plan-only"
    assert "create_only_migration" not in definition.capabilities
    assert not hasattr(M9APackService(), "create_migration_draft")
    assert [(rule.task, rule.period) for rule in definition.period_rules] == [
        ("Psychube", "daily"),
        ("Limbo", "monthly"),
        ("Lucidscape", "monthly"),
    ]
    assert definition.default_task_queue == [
        "StartUp",
        "Psychube",
        "Limbo",
        "Lucidscape",
        "Awards",
        "Close1999",
    ]
    assert definition.reserved_task_semantics == {
        "Psychube": {"period": "daily", "label": "每日心相"},
        "Limbo": {"period": "monthly", "label": "自动深眠"},
        "Lucidscape": {"period": "monthly", "label": "自动醒梦"},
    }
    assert "SleepDream" not in definition.model_dump_json()
