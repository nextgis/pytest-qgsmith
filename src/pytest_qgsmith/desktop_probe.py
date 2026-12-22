"""Entry point for QGIS --code. Only run trusted local scenarios."""

import json
import os
import runpy
import sys
import traceback
from pathlib import Path

import qgis.utils as plugins
from qgis.core import Qgis, QgsApplication
from qgis.PyQt.QtCore import QThread, QTimer
from qgis.utils import iface as desktop_iface

assert desktop_iface is not None
iface = desktop_iface

job = Path(os.environ["DESKTOP_JOB"])
sequence = 0


def callback_failed(kind, error, trace):
    temporary = job / "callback.tmp"
    temporary.write_text("".join(traceback.format_exception(kind, error, trace)))
    temporary.replace(job / "callback.error")


def finish():
    thread = QThread.currentThread()
    if (
        thread is None
        or thread.loopLevel() != 1
        or QgsApplication.taskManager().activeTasks()
    ):
        return
    commands.stop()
    (job / "closing").touch()
    iface.mainWindow().close()


def run():
    global sequence
    if (job / "stop").exists():
        finish()
        return
    path = job / "request.json"
    if not path.exists():
        return
    commands.stop()
    sequence += 1
    report = {"version": Qgis.version()}
    try:
        request = json.loads(path.read_text())
        path.unlink()
        if not __debug__:
            raise RuntimeError("Desktop assertions disabled")
        profile = (job.parent / "profiles/default").resolve()
        assert Path(QgsApplication.qgisSettingsDirPath()).resolve() == profile
        root = profile / "python/plugins"
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        if str(root) not in plugins.plugin_paths:
            plugins.plugin_paths.insert(0, str(root))
        if sequence == 1:
            sys.excepthook = callback_failed
            plugins.updateAvailablePlugins()
        scenario = runpy.run_path(request["file"])[request["name"]]
        value = scenario(iface, *request["args"], **request["kwargs"])
        decoded = json.loads(json.dumps(value, allow_nan=False))
        if decoded != value:
            raise TypeError("Desktop results must round-trip through JSON")
        report["value"] = decoded
    except Exception:  # noqa: BLE001 - relay callback failures to the parent pytest process
        report["error"] = traceback.format_exc()
    finally:
        temporary = job / "response.tmp"
        temporary.write_text(json.dumps(report))
        temporary.replace(job / f"{sequence}.json")
        commands.start(20)


commands = QTimer(iface.mainWindow())
commands.timeout.connect(run)
iface.initializationCompleted.connect(lambda: commands.start(20))
