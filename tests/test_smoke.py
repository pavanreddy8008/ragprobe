import ragprobe


def test_package_imports():
    """Checks that the package installs and imports correctly."""
    assert ragprobe.hello() == "Hello from ragprobe!"