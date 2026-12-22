from pathlib import Path

import pytest

from .desktop import Desktop
from .executor import ProcessingExecutor
from .profiles import Profile


@pytest.fixture
def qgis_profile(tmp_path: Path) -> Profile:
    """Provide a fresh profile shared by this test's CLI and Desktop fixtures."""
    return Profile(tmp_path / "qgis")


@pytest.fixture
def qgis_process(qgis_profile: Profile) -> ProcessingExecutor:
    """Run plugin algorithms via the qgis_process executable on PATH."""
    return ProcessingExecutor(qgis_profile)


@pytest.fixture
def qgis_desktop(request, qgis_profile: Profile) -> Desktop:
    """Provide a Desktop controller only when explicitly enabled."""
    if not request.config.getoption("--run-qgis-desktop"):
        pytest.skip("requires --run-qgis-desktop")
    return Desktop(qgis_profile)


def pytest_configure(config: pytest.Config) -> None:
    for marker in (
        "qgis_api: exercises PyQGIS directly",
        "qgis_process: executes the qgis_process CLI",
        "qgis_processing: exercises Processing algorithms or providers",
        "qgis_desktop: requires a separate QGIS Desktop and --run-qgis-desktop",
        "qgis_package: checks a packaged plugin",
        "qgis_upgrade: checks persisted state across versions",
    ):
        config.addinivalue_line("markers", marker)


def pytest_addoption(parser):
    parser.addoption(
        "--run-qgis-desktop",
        action="store_true",
        help="Run isolated QGIS Desktop cases",
    )


def pytest_collection_modifyitems(config, items):
    for item in items:
        marks = {marker.name for marker in item.iter_markers()}
        if "qgis_desktop" in marks and not config.getoption("--run-qgis-desktop"):
            item.add_marker(pytest.mark.skip(reason="requires --run-qgis-desktop"))


@pytest.fixture(scope="session")
def _qgsmith_application(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        for key in PROFILE_OVERRIDES:
            patch.delenv(key, raising=False)
        for key, value in isolated_environment(tmp_path_factory.mktemp("api")).items():
            patch.setenv(key, value)
        from qgis.core import QgsApplication, QgsSettings
        from qgis.testing import start_app

        if QgsApplication.instance() is not None:
            raise RuntimeError("Another fixture already owns the Qt application")
        app = start_app()

        directory = Path(app.qgisSettingsDirPath()).resolve()
        if directory not in Path(QgsSettings().fileName()).resolve().parents:
            raise RuntimeError("Settings outside the temporary QGIS profile")
        yield app


@pytest.fixture
def qgis_app(_qgsmith_application):
    """Share a lazy QgsApplication and clean project and settings after the test."""
    from qgis.core import QgsProject, QgsSettings

    settings = QgsSettings()
    baseline = {key: settings.value(key) for key in settings.allKeys()}
    yield _qgsmith_application
    QgsProject.instance().clear()
    for key in set(settings.allKeys()) - baseline.keys():
        settings.remove(key)
    # QgsSettings can ignore a type-only change such as 7.0 -> 7.
    for key, value in baseline.items():
        if type(settings.value(key)) is not type(value):
            settings.remove(key)
    for key, value in baseline.items():
        current = settings.value(key)
        if (
            not settings.contains(key)
            or type(current) is not type(value)
            or current != value
        ):
            settings.setValue(key, value)
    settings.sync()


PROFILE_OVERRIDES = (
    "QGIS_OPTIONS_PATH",
    "QGIS_AUTH_DB_DIR_PATH",
    "QGIS_AUTH_DB_URI",
    "QGIS_AUTH_PASSWORD_FILE",
)


def isolated_environment(root: Path) -> dict:
    return {
        "HOME": str(root),
        "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_CACHE_HOME": str(root / "cache"),
        "XDG_DATA_HOME": str(root / "data"),
        "QT_QPA_PLATFORM": "offscreen",
        "QGIS_PLUGINPATH": "",
        "QGIS_CUSTOM_CONFIG_PATH": str(root / "profile"),
        "PYTHONNOUSERSITE": "1",
    }
