"""The library installs as a package.

The plugin's launchers put ``plugins/k-mem/lib`` on ``sys.path`` themselves, so
nothing in the plugin path exercises ``pyproject.toml``. A repo that imports
``kmem`` from its own CI does, and a broken package config would fail only
there, on a machine nobody is watching. Building the wheel here keeps that
failure in this suite.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    # Build from a copy. setuptools writes build/ and *.egg-info into the
    # source tree it is given, and a test must not leave those in the repo.
    src = tmp_path_factory.mktemp("src")
    for rel in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy(ROOT / rel, src / rel)
    shutil.copytree(ROOT / "plugins" / "k-mem" / "lib", src / "plugins" / "k-mem" / "lib",
                    ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    out = tmp_path_factory.mktemp("wheel")
    proc = subprocess.run(
        # Build the way a consumer does: isolated, so pip provisions the backend
        # from [build-system] requires. `--no-build-isolation` borrows the
        # ambient setuptools, which a 3.13 venv no longer ships, so the first
        # draft of this test failed on the runner for a reason no user can hit.
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", str(out), str(src)],
        capture_output=True,
        text=True,
        timeout=600,
    )
    # A build failure is the finding, never a skip: skipping here is how a
    # broken package config would stay green in this suite.
    assert proc.returncode == 0, proc.stderr.strip()[-600:]
    wheels = list(out.glob("k_mem-*.whl"))
    assert len(wheels) == 1, wheels
    return wheels[0]


def test_wheel_carries_the_package(wheel: Path) -> None:
    names = zipfile.ZipFile(wheel).namelist()
    assert "kmem/__init__.py" in names
    assert "kmem/context/compiler.py" in names, "the resolver is what a consumer imports"
    assert "kmem/hooks/read_gate.py" in names
    assert not any(n.startswith("plugins/") or n.startswith("lib/") for n in names), (
        "package-dir must strip the plugin path, or `import kmem` fails"
    )


def test_wheel_declares_the_console_script(wheel: Path) -> None:
    zf = zipfile.ZipFile(wheel)
    entry = next(n for n in zf.namelist() if n.endswith("entry_points.txt"))
    assert "kmem = kmem.cli:main" in zf.read(entry).decode()


def test_wheel_version_matches_the_package(wheel: Path) -> None:
    sys.path.insert(0, str(ROOT / "plugins" / "k-mem" / "lib"))
    from kmem import __version__

    assert f"k_mem-{__version__}-" in wheel.name, (wheel.name, __version__)


TEMPLATES = ROOT / "plugins" / "k-mem" / "lib" / "kmem" / "templates"


def test_wheel_carries_every_template(wheel: Path) -> None:
    # The templates are data, not modules: `packages.find` leaves them out
    # unless pyproject declares them, and 0.1.8 shipped a wheel with none.
    names = set(zipfile.ZipFile(wheel).namelist())
    expected = sorted("kmem/templates/" + p.relative_to(TEMPLATES).as_posix() for p in TEMPLATES.rglob("*") if p.is_file())
    assert expected, "no templates in the source tree"
    missing = [n for n in expected if n not in names]
    assert not missing, missing


def test_installed_wheel_runs_init(wheel: Path, tmp_path: Path) -> None:
    # The path to the templates must resolve inside site-packages too, not
    # only in the source tree the plugin's launchers run. 0.1.8 resolved it
    # two folders up from the module, which in site-packages is lib/pythonX.Y/.
    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, capture_output=True, timeout=300)
    bindir = venv / ("Scripts" if sys.platform == "win32" else "bin")
    proc = subprocess.run(
        [str(bindir / "python"), "-m", "pip", "install", "--no-deps", "-q", str(wheel)],
        capture_output=True, text=True, timeout=600,
    )
    assert proc.returncode == 0, proc.stderr.strip()[-600:]

    root = tmp_path / "fresh_app"
    root.mkdir()
    (root / "README.md").write_text("# fresh\n")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(root)]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
        subprocess.run(git + args, check=True, capture_output=True, timeout=30)

    env = {k: v for k, v in os.environ.items() if not k.startswith(("KMEM_", "PYTHON")) and k != "CLAUDE_PLUGIN_DATA"}
    env["KMEM_DATA_DIR"] = str(tmp_path / "kmem-data")
    env["DEVFLOW_STATE_PATH"] = str(tmp_path / "no-devflow.json")

    doctor = subprocess.run([str(bindir / "kmem"), "doctor"], cwd=str(root), env=env, capture_output=True, text=True, timeout=120)
    templates_row = next(line for line in doctor.stdout.splitlines() if "templates" in line)
    assert "site-packages" in templates_row and "(ok)" in templates_row, templates_row

    proc = subprocess.run([str(bindir / "kmem"), "init"], cwd=str(root), env=env, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, (proc.stdout + proc.stderr).strip()[-600:]
    assert (root / "docs/project_notes/STATE.md").is_file()
    assert (root / ".claude/adr_map.json").is_file()
    assert "fresh_app" in (root / "CLAUDE.md").read_text(encoding="utf-8")
