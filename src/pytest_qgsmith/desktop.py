from __future__ import annotations

import inspect
import json
import math
import os
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Concatenate, ParamSpec, TypeVar

from ._lifecycle import plugin_cycle
from .profiles import Plugin, Profile

if TYPE_CHECKING:
    from qgis.gui import QgisInterface

P = ParamSpec("P")
R = TypeVar("R")


class Desktop:
    """Run trusted scenarios in a real QGIS Desktop using a test profile."""

    def __init__(self, profile: Profile):
        self.profile = profile

    def check_plugin(
        self, plugin: Plugin, *, reload: bool = False, timeout: float = 90
    ) -> None:
        """Exercise a plugin installed in this profile and check Desktop shutdown.

        With reload, run a second load/start/unload cycle in the same process.
        The timeout applies to each cycle and separately to shutdown.
        """
        directory = self.profile.plugins / plugin.plugin_id
        with self.session(timeout=timeout) as session:
            for cycle in range(1, 3 if reload else 2):
                session.run(
                    plugin_cycle,
                    plugin.plugin_id,
                    plugin.version,
                    str(directory),
                    cycle,
                )

    @contextmanager
    def session(self, *, timeout: float = 45) -> Iterator[Session]:
        """Keep one process for sequential commands until the context exits.

        :param timeout: Seconds per command and separately for shutdown.
        """
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Expected a finite positive timeout")
        with self.profile.use():
            job = Path(tempfile.mkdtemp(dir=self.profile.root))
            with (job / "qgis.log").open("wb") as log:
                command, env = launch_options(job, self.profile.environment())
                process = subprocess.Popen(
                    command,
                    cwd=self.profile.root,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                session = Session(job, process, timeout)
                try:
                    yield session
                finally:
                    session.close()

    def run(
        self,
        scenario: Callable[Concatenate[QgisInterface, P], R],
        /,
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> R:
        """Run one scenario in a fresh process and wait for a clean exit."""
        with self.session() as session:
            return session.run(scenario, *args, **kwargs)


class Session:
    """Exchange JSON data with one Desktop process on its GUI thread."""

    def __init__(self, job: Path, process: subprocess.Popen, timeout: float):
        self.job = job
        self.process = process
        self.timeout = timeout
        self.lock = Lock()
        self.closed = False
        self.sequence = 0

    def run(
        self,
        scenario: Callable[Concatenate[QgisInterface, P], R],
        /,
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> R:
        """Call a module-level scenario with the real iface and JSON arguments.

        :raises TimeoutError: If the command times out. The session cannot be reused.
        :raises AssertionError: If the scenario raises an exception inside QGIS.
        """
        if (
            not inspect.isfunction(scenario)
            or scenario.__qualname__ != scenario.__name__
        ):
            raise TypeError("Expected a module-level scenario function")
        request = {
            "file": str(Path(inspect.getfile(scenario)).resolve()),
            "name": scenario.__name__,
            "args": list(args),
            "kwargs": kwargs,
        }
        payload = json.dumps(request, allow_nan=False)
        if json.loads(payload) != request:
            raise TypeError("Desktop arguments must round-trip through JSON")
        if not self.lock.acquire(blocking=False):
            raise RuntimeError("Desktop command already running")
        try:
            if self.closed:
                raise RuntimeError("Desktop session closed")
            result = self.job / f"{self.sequence + 1}.json"
            temporary = self.job / "request.tmp"
            temporary.write_text(payload)
            temporary.replace(self.job / "request.json")
            self.sequence += 1
            deadline = time.monotonic() + self.timeout
            while not result.exists():
                self._check_callback()
                if self.process.poll() is not None:
                    self.closed = True
                    raise RuntimeError(
                        f"QGIS exited ({self.process.returncode}): {self.job / 'qgis.log'}"
                    )
                if time.monotonic() >= deadline:
                    self.closed = True
                    self.process.kill()
                    self.process.wait()
                    raise TimeoutError(
                        f"{scenario.__name__}: session stopped, no retry; {self.job}"
                    )
                time.sleep(0.02)
            self._check_callback()
            report = json.loads(result.read_text())
            if "error" in report:
                raise AssertionError(
                    f"{scenario.__name__} on QGIS {report['version']}:\n{report['error']}"
                )
            return report["value"]
        finally:
            self.lock.release()

    def _check_callback(self) -> None:
        failure = self.job / "callback.error"
        if failure.exists():
            self.closed = True
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()
            raise AssertionError(f"Desktop callback failed: {failure.read_text()}")

    def close(self) -> None:
        """Request shutdown and verify that QGIS closed normally."""
        if self.closed:
            return
        self.closed = True
        try:
            (self.job / "stop").touch()
            code = self.process.wait(timeout=self.timeout)
            self._check_callback()
            if code or not (self.job / "closing").exists():
                raise RuntimeError(
                    f"Unexpected QGIS exit ({code}): {self.job / 'qgis.log'}"
                )
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()


def launch_options(job: Path, env: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    root = job.parent
    runtime = root / "runtime"
    runtime.mkdir(mode=0o700, exist_ok=True)
    env.update(
        QT_QPA_PLATFORM=os.environ.get("QGSMITH_DESKTOP_QPA", "offscreen"),
        XDG_RUNTIME_DIR=str(runtime),
        DESKTOP_JOB=str(job),
    )
    probe = Path(__file__).with_name("desktop_probe.py")
    command = [
        "qgis",
        "--nologo",
        "--noversioncheck",
        "--noplugins",
        "--profiles-path",
        str(root),
        "--profile",
        "default",
        "--code",
        str(probe),
    ]
    return command, env
