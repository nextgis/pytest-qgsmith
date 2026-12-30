"""Standalone Desktop scenario, also executed by runpy inside QGIS."""

import sys
import traceback
from pathlib import Path


def plugin_cycle(iface, name: str, version: str, directory: str, cycle: int) -> None:
    """Use the QGIS plugin manager functions and surface their caught exceptions."""
    from qgis import utils
    from qgis.core import Qgis
    from qgis.PyQt.QtCore import QT_VERSION_STR, QCoreApplication

    def report(error_type, error, tb, *args, **kwargs):
        raise AssertionError("".join(traceback.format_exception(error_type, error, tb)))

    stage = "discovery"
    original = utils.showException
    try:
        utils.showException = report
        utils.updateAvailablePlugins()
        if name not in utils.available_plugins or utils.isPluginLoaded(name):
            raise AssertionError("Expected an available, inactive plugin")
        stage = "metadata"
        actual = utils.pluginMetadata(name, "version")
        if actual != version:
            raise AssertionError(f"QGIS reported version {actual!r}")
        stage = "import"
        if not utils.loadPlugin(name):
            raise AssertionError("loadPlugin returned false")
        module = Path(sys.modules[name].__file__).resolve()
        if module.parent != Path(directory).resolve():
            raise AssertionError(f"Imported from unexpected location: {module}")
        stage = "classFactory / initGui"
        if not utils.startPlugin(name):
            raise AssertionError("startPlugin returned false")
        QCoreApplication.processEvents()
        if not utils.isPluginLoaded(name) or name not in utils.plugins:
            raise AssertionError("Plugin is not active after startup")
        stage = "unload"
        if not utils.unloadPlugin(name):
            raise AssertionError("unloadPlugin returned false")
        QCoreApplication.processEvents()
        if utils.isPluginLoaded(name) or name in utils.plugins:
            raise AssertionError("Plugin remains active after unload")
    except Exception as exc:
        raise AssertionError(
            f"{name} {version}, QGIS {Qgis.QGIS_VERSION}, Qt {QT_VERSION_STR}, "
            f"cycle {cycle}, stage {stage}: {exc}"
        ) from exc
    finally:
        utils.showException = original
