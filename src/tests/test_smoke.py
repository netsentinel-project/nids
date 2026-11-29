import src.core
import src.models


def test_smoke() -> None:
    """Verify core and models packages are importable."""
    assert src.core is not None and src.models is not None
    assert True
