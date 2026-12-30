import re
from pathlib import Path

import pytest

from .desktop import Desktop
from .executor import ProcessingExecutor
from .profiles import Plugin, Profile


@pytest.fixture
def qgis_profile(tmp_path: Path) -> Profile:
    """Provide a fresh profile shared by this test's CLI and Desktop fixtures."""
    return Profile(tmp_path / "qgis")


@pytest.fixture
def qgis_plugin(pytestconfig: pytest.Config, qgis_profile: Profile) -> Plugin:
    """Install the requested plugin in the same profile as Desktop and Processing."""
    path = pytestconfig.getoption("--qgis-plugin")
    if path is None:
        pytest.fail("qgis_plugin requires --qgis-plugin", pytrace=False)
    if path.is_dir():
        return qgis_profile.install_source(path)
    return qgis_profile.install_zip(
        path, sha256=pytestconfig.getoption("--qgis-sha256")
    )


@pytest.fixture
def qgis_process(qgis_profile: Profile) -> ProcessingExecutor:
    """Run plugin algorithms via the qgis_process executable on PATH."""
    return ProcessingExecutor(qgis_profile)


@pytest.fixture
def qgis_desktop(request, qgis_profile: Profile) -> Desktop:
    """Provide a Desktop controller only when explicitly enabled."""
    if not _desktop_enabled(request.config, request.node):
        pytest.skip("requires --run-qgis-desktop")
    return Desktop(qgis_profile)


def pytest_configure(config: pytest.Config) -> None:
    _configure_plugin(config)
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
    group = parser.getgroup("qgsmith")
    group.addoption(
        "--qgis-plugin", type=Path, help="Trusted plugin ZIP or prepared directory"
    )
    group.addoption("--qgis-sha256", help="Expected SHA-256 of the trusted ZIP")
    group.addoption(
        "--qgis-smoke",
        action="store_true",
        help="Run the built-in Desktop lifecycle test",
    )
    group.addoption(
        "--qgis-reload",
        action="store_true",
        help="Repeat the smoke cycle in the same Desktop",
    )
    parser.addoption(
        "--run-qgis-desktop",
        action="store_true",
        help="Run isolated QGIS Desktop cases",
    )


_SMOKE = Path(__file__).with_name("_smoke.py").resolve()


def _configure_plugin(config: pytest.Config) -> None:
    path = config.getoption("--qgis-plugin")
    digest = config.getoption("--qgis-sha256")
    smoke = config.getoption("--qgis-smoke")
    if config.getoption("--qgis-reload") and not smoke:
        raise pytest.UsageError("--qgis-reload requires --qgis-smoke")
    if path is None:
        if smoke or digest is not None:
            raise pytest.UsageError("Supply --qgis-plugin with a ZIP or directory")
        return
    path = path.absolute()
    config.option.qgis_plugin = path
    if path.is_dir():
        if digest is not None:
            raise pytest.UsageError("--qgis-sha256 applies only to ZIP files")
    elif not path.is_file() or path.suffix.lower() != ".zip":
        raise pytest.UsageError(f"Expected a plugin ZIP or directory: {path}")
    elif not re.fullmatch("[0-9a-fA-F]{64}", digest or ""):
        raise pytest.UsageError("A ZIP requires --qgis-sha256 with 64 hex digits")
    else:
        config.option.qgis_sha256 = digest.lower()
    if smoke:
        if config.args_source != pytest.Config.ArgsSource.ARGS:
            config.args.clear()
        config.args.append(
            "pytest_qgsmith._smoke" if config.option.pyargs else str(_SMOKE)
        )


def _desktop_enabled(config: pytest.Config, item: pytest.Item) -> bool:
    return config.getoption("--run-qgis-desktop") or (
        config.getoption("--qgis-smoke") and item.path.resolve() == _SMOKE
    )


def pytest_collection_modifyitems(config, items):
    for item in items:
        marks = {marker.name for marker in item.iter_markers()}
        if "qgis_desktop" in marks and not _desktop_enabled(config, item):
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
