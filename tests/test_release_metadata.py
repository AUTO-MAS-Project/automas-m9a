from __future__ import annotations

import re
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACK_PROJECT = ROOT / "packages" / "automas_script_maafw_pack_m9a" / "pyproject.toml"
META_PROJECT = ROOT / "packages" / "automas_m9a" / "pyproject.toml"
META_README = ROOT / "packages" / "automas_m9a" / "README.md"
ROOT_README = ROOT / "README.md"
PUBLISH_WORKFLOW = ROOT / ".github" / "workflows" / "publish.yml"

PACK_DEPENDENCIES = {
    "automas-maafw-interface>=0.2.0",
    "automas-script-maafw>=0.1.13",
    "pydantic>=2",
}
META_DEPENDENCIES = {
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


def _toml(path: Path) -> dict:
    with path.open("rb") as stream:
        return tomllib.load(stream)


def test_release_versions_and_dev2_dependency_floors_are_in_sync() -> None:
    pack = _toml(PACK_PROJECT)
    meta = _toml(META_PROJECT)

    assert pack["project"]["version"] == "0.1.6"
    assert meta["project"]["version"] == "0.1.6"
    assert set(pack["project"]["dependencies"]) == PACK_DEPENDENCIES
    assert set(meta["project"]["dependencies"]) == META_DEPENDENCIES
    # Managed and Project Store are intentionally deferred until the host
    # contract is available; 0.1.6 must not expose an installable extra.
    assert "optional-dependencies" not in meta["project"]
    assert not any(
        dependency.startswith(("automas-maafw-project-store", "automas-script-maafw-managed"))
        for dependency in meta["project"]["dependencies"]
    )
    assert meta["tool"]["setuptools"]["packages"] == []
    assert "entry-points" not in meta["project"]


def test_release_docs_and_workflow_defer_managed_and_preserve_publish_order() -> None:
    package_readme = META_README.read_text(encoding="utf-8")
    root_readme = ROOT_README.read_text(encoding="utf-8")
    workflow = PUBLISH_WORKFLOW.read_text(encoding="utf-8")

    assert 'automas-m9a[managed]' not in package_readme
    assert 'automas-m9a[managed]' not in root_readme
    assert "延期" in package_readme
    assert "延期" in root_readme
    assert root_readme.index("automas-script-maafw-pack-m9a` 0.1.6") < root_readme.index(
        "automas-m9a` 0.1.6"
    )

    assert "uv run pytest" in workflow
    assert "python -m build" in workflow
    assert "python -m twine check --strict" in workflow
    assert "--dry-run --ignore-installed --no-cache-dir" in workflow
    assert "RUNNER_TEMP" in workflow
    assert "Refusing to reuse existing artifact directory" in workflow
    assert "actions/upload-artifact@v4" in workflow
    assert "actions/download-artifact@v4" in workflow
    assert "needs: prepare" in workflow
    assert '"${PACK_NAME}==${RELEASE_VERSION}"' in workflow
    assert "skip-existing: false" in workflow
    assert "id-token: write" in workflow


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
