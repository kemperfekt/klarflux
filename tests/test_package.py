import klarflux


def test_package_exposes_version() -> None:
    assert klarflux.__version__ == "1.0.0rc1"
