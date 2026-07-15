"""Regression test for icon substitution in this template.

This template only ships a placeholder ``icon.ico`` (see
``{{ cookiecutter.format }}/icon.ico``); Briefcase's ``create`` command is
responsible for overwriting it with the real icon an app declares in its own
``pyproject.toml``. This script renders a throwaway test app against the
checked-out copy of this template and confirms that substitution actually
happened, catching regressions where the generic placeholder would otherwise
silently ship inside the MSI, Start Menu/Desktop shortcuts, and Add/Remove
Programs entry.

Must run on Windows (Briefcase refuses to create Windows apps elsewhere).
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER_ICON = REPO_ROOT / "{{ cookiecutter.format }}" / "icon.ico"

APP_NAME = "icon_substitution_check"
FORMAL_NAME = "Icon Substitution Check"

PYPROJECT_TOML = f"""\
[tool.briefcase]
project_name = "{FORMAL_NAME}"
bundle = "com.example"
version = "0.0.1"
author = "Test"
author_email = "test@example.com"
license = "MIT"

[tool.briefcase.app.{APP_NAME}]
formal_name = "{FORMAL_NAME}"
description = "Regression test fixture for icon substitution"
icon = "test-icon"
console_app = true
sources = ["src/{APP_NAME}"]
requires = []

[tool.briefcase.app.{APP_NAME}.windows]
template = "{REPO_ROOT.as_posix()}"
"""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if not PLACEHOLDER_ICON.exists():
        print(f"ERROR: placeholder icon not found at {PLACEHOLDER_ICON}")
        return 1
    placeholder_hash = sha256(PLACEHOLDER_ICON)

    with tempfile.TemporaryDirectory() as tmp:
        project_dir = Path(tmp) / APP_NAME
        package_dir = project_dir / "src" / APP_NAME
        package_dir.mkdir(parents=True)
        (package_dir / "__init__.py").write_text("")
        (package_dir / "__main__.py").write_text(
            "def main():\n    pass\n\n\nif __name__ == '__main__':\n    main()\n"
        )
        (project_dir / "pyproject.toml").write_text(PYPROJECT_TOML)

        # A distinctive, single-color icon guaranteed to differ from the
        # committed placeholder.
        Image.new("RGBA", (512, 512), (10, 200, 30, 255)).save(
            project_dir / "test-icon.png"
        )

        result = subprocess.run(
            [sys.executable, "-m", "briefcase", "create", "windows", "app", "--no-input"],
            cwd=project_dir,
        )
        if result.returncode != 0:
            print("ERROR: `briefcase create windows app` failed; see output above.")
            return 1

        candidates = sorted((project_dir / "build").rglob("icon.ico"))
        if not candidates:
            print("ERROR: no icon.ico was generated under build/ at all.")
            return 1

        failed = False
        for generated_icon in candidates:
            if sha256(generated_icon) == placeholder_hash:
                print(
                    f"ERROR: {generated_icon} is byte-identical to the committed "
                    "placeholder icon.ico - the app's custom icon was not "
                    "substituted."
                )
                failed = True
        if failed:
            return 1

    print("OK: generated icon.ico differs from the placeholder; substitution works.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
