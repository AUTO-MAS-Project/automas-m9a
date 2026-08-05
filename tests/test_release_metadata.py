from __future__ import annotations

import re
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACK_PROJECT = ROOT / "packages" / "automas_script_maafw_pack_m9a" / "pyproject.toml"
META_PROJECT = ROOT / "packages" / "automas_m9a" / "pyproject.toml"


def _toml(path: Path) -> dict:
    with path.open("rb") as stream:
        return tomllib.load(stream)


def test_release_versions_and_dev2_dependency_floors_are_in_sync() -> None:
    pack = _toml(PACK_PROJECT)
    meta = _toml(META_PROJECT)

    assert pack["project"]["version"] == "0.1.6"
    assert meta["project"]["version"] == "0.1.6"
    assert set(pack["project"]["dependencies"]) >= {
        "automas-maafw-interface>=0.2.0",
        "automas-script-maafw>=0.1.13",
        "pydantic>=2",
    }
    assert set(meta["project"]["dependencies"]) >= {
        "automas-maafw-interface>=0.2.0",
        "automas-maafw-project-update>=0.2.3",
        "automas-maafw-agent-env>=0.1.4",
        "automas-maafw-runner>=0.4.0",
        "automas-maafw-runtime-pool>=0.2.0",
        "automas-maafw-controller-adb>=0.1.1",
        "automas-maafw-controller-win32>=0.1.2",
        "automas-script-maafw>=0.1.13",
        "automas-script-maafw-pack-m9a>=0.1.6",
    }
    assert set(meta["project"]["optional-dependencies"]["managed"]) == {
        "automas-maafw-project-store>=0.2.2",
        "automas-script-maafw-managed>=0.3.0",
    }
    assert "automas-maafw-project-store>=0.2.2" not in meta["project"]["dependencies"]
    assert "automas-script-maafw-managed>=0.3.0" not in meta["project"]["dependencies"]
    assert meta["tool"]["setuptools"]["packages"] == []
    assert "entry-points" not in meta["project"]


def test_uv_lock_matches_workspace_release_versions_when_present() -> None:
    lock_path = ROOT / "uv.lock"
    if not lock_path.is_file():
        # MaaFW 相关候选尚未全部发布时，不能用本地 path source 伪造发布仓锁文件。
        # 等待正式发布依赖可由 PyPI 解析后再提交锁文件。
        return
    lock_text = lock_path.read_text(encoding="utf-8")
    for package in ("automas-m9a", "automas-script-maafw-pack-m9a"):
        pattern = (
            rf'\[\[package\]\]\s+name = "{re.escape(package)}"\s+'
            r'version = "0\.1\.6"'
        )
        assert re.search(pattern, lock_text)
    assert 'name = "automas-maafw-runtime-pool"' in lock_text
