from pathlib import Path

import commercepilot


def test_import_local_package() -> None:
    """Verify pytest imports the package from this checkout."""
    backend = Path(__file__).resolve().parents[1]
    expected = backend / "commercepilot" / "__init__.py"
    assert Path(commercepilot.__file__).resolve() == expected
