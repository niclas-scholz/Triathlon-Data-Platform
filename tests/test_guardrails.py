from __future__ import annotations

import tomllib

from triathlon_data_platform.config import PROJECT_ROOT


def test_no_notebooks_or_pandas() -> None:
    notebooks = list(PROJECT_ROOT.rglob("*.ipynb"))
    assert not [
        path for path in notebooks if ".venv" not in path.parts and ".git" not in path.parts
    ]

    pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = " ".join(pyproject["project"]["dependencies"]).lower()
    assert "pandas" not in dependencies
    assert "dbt" not in dependencies
    assert "sqlalchemy" not in dependencies

    for path in (PROJECT_ROOT / "src").rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        assert "import pandas" not in text
        assert "from pandas" not in text


def test_lfs_attribute_exists() -> None:
    attributes = (PROJECT_ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "data/raw/*.csv filter=lfs" in attributes
