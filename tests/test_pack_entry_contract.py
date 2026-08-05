from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACK_ROOT = ROOT / "packages" / "automas_script_maafw_pack_m9a"
PLUGIN_SOURCE = (
    PACK_ROOT
    / "src"
    / "automas_script_maafw_pack_m9a"
    / "plugin.py"
)


def test_m9a_entry_declares_standalone_creatable_maafw_type() -> None:
    source = PLUGIN_SOURCE.read_text(encoding="utf-8")

    assert 'type_key="M9A"' in source
    assert 'display_name="M9A"' in source
    assert 'editor_kind="plugin:automas_script_maafw"' in source
    assert 'icon_path="automas_script_maafw_pack_m9a:assets/m9a.png"' in source
    assert '"framework": "maafw"' in source
    assert '"creatable": True' in source
    assert '"create_group": "specialized"' in source
    assert '"client": {' in source
    assert '"create": {' in source
    assert '"description": "重返未来：1999 自动化脚本"' in source
    assert '"keywords": ["m9a", "1999", "重返未来"]' in source
    assert "migrate_legacy_m9a_config" not in source
    assert "legacy_config_migrator" not in source


def test_m9a_icon_is_packaged_as_package_data() -> None:
    icon_path = (
        PACK_ROOT
        / "src"
        / "automas_script_maafw_pack_m9a"
        / "assets"
        / "m9a.png"
    )
    pyproject = (PACK_ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert icon_path.is_file()
    assert icon_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert 'assets/*.png' in pyproject
