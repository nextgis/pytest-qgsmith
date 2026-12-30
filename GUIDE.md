# Testing QGIS plugins with pytest-qgsmith

| Goal | Start here |
| --- | --- |
| Check a release ZIP or a plugin directory | [Built-in smoke test](#test-a-plugin-without-writing-tests) |
| Test a Processing provider or use PyQGIS | [Fixtures and markers](#choose-the-smallest-runtime) |
| Interact with a running QGIS window | [Desktop scenarios](#desktop) |
| Run the project's own tests | [Development](#testing-this-package) |

## Install from source

This development preview requires Python 3.10+. Install the wheel in the
environment that runs pytest. Fixtures and markers register automatically.
The [qgsmith CLI](https://github.com/nextgis/qgsmith) is optional.

```bash
python -m pip install .
python -m pytest --help
```

## Test a plugin without writing tests

Run the built-in lifecycle test in QGIS Desktop using a trusted archive and
the SHA-256 from the build job, or a prepared directory containing `metadata.txt`:

```bash
python -m pytest --qgis-smoke --qgis-plugin dist/maps.zip --qgis-sha256 "$PLUGIN_SHA256"
python -m pytest --qgis-smoke --qgis-plugin build/maps --qgis-reload
```

With no explicit test paths, `--qgis-smoke` collects only the built-in test.
It checks discovery, version, import location, activation, unloading and Desktop
shutdown. `--qgis-reload` repeats activation and unloading in the same process.
Append `tests/` to include your own tests. Other Desktop tests still require
`--run-qgis-desktop`. The profile isolates settings; plugin code runs with
your account's permissions.

For your own tests, pass `--qgis-plugin` and, for ZIPs, `--qgis-sha256`.
Use `--run-qgis-desktop` with this example:

```python
import pytest

@pytest.mark.qgis_desktop
def test_plugin(qgis_desktop, qgis_plugin):
    qgis_desktop.check_plugin(qgis_plugin, reload=True)
```

## Choose the smallest runtime

| Fixture | Requirements | Lifetime |
| --- | --- | --- |
| `qgis_profile` | Python only | One temporary profile per test |
| `qgis_plugin` | `--qgis-plugin` | Installed in the test's `qgis_profile` |
| `qgis_process` | `qgis_process` on PATH with Python support | One CLI process per command |
| `qgis_desktop` | `qgis` on PATH and `--run-qgis-desktop` | Fresh process per `run` or one explicit session |
| `qgis_app` | PyQGIS in the pytest interpreter | Lazy application shared by tests in a worker |

Use `qgis_api`, `qgis_process` or `qgis_desktop` to select the runtime. Combine with `qgis_processing`, `qgis_package` and `qgis_upgrade` to select behavior. `-m` filters after collection. Keep PyQGIS imports local to scenarios and fixtures if other tests must collect without QGIS. Disable a competing pytest-qgis startup hook with `-p no:pytest_qgis` if installed.

```python
import pytest


@pytest.mark.qgis_process
@pytest.mark.qgis_processing
def test_catalog(qgis_profile, qgis_process, plugin_dir):
    plugin = qgis_profile.install_source(plugin_dir)
    qgis_process.enable(plugin.plugin_id)
    assert any(
        key.startswith(plugin.plugin_id + ":") for key in qgis_process.algorithms()
    )
```

Supply `plugin_dir` in the product's fixtures. The example assumes the provider ID matches the plugin directory. `qgis_process.run(algorithm_id, parameters)` sends JSON inputs via stdin and returns the output mapping.

## Desktop

If the smoke test times out, inspect `qgis.log` in the directory named by
the exception. On Linux, if the log says `No module named 'qgis'`, check
that Desktop can open its Python console. A virtual environment at the
front of `PATH` can hide the system PyQGIS installation. From a shell with
the normal system `PATH`, call the test interpreter by its full path:

```bash
"$PWD/.venv/bin/python" -m pytest --qgis-smoke --qgis-plugin ./maps --qgis-reload
```

### Run a scenario

Place scenarios in a standalone file, for example `scenarios.py`:

```python
def window_visible(iface):
    return iface.mainWindow().isVisible()
```

In the test module:

```python
import pytest
from scenarios import window_visible


@pytest.mark.qgis_desktop
def test_window(qgis_desktop):
    with qgis_desktop.session(timeout=45) as session:
        assert session.run(window_visible)
```

Run `python -m pytest -m qgis_desktop --run-qgis-desktop`. Desktop starts with `--noplugins`; load the plugin explicitly from a scenario. For headless Linux the default backend is `offscreen`. With Xvfb use `QGSMITH_DESKTOP_QPA=xcb xvfb-run -a python -m pytest --run-qgis-desktop`. Each call re-executes the scenario file. Use module-level functions and JSON-compatible arguments and results. A command timeout stops the process; commands are never retried automatically.

## Isolation and limits

Source and ZIP installations preserve hyphenated plugin IDs such as
`my-plugin`. QGIS loads these modules dynamically. Dotted names are rejected.

Use `qgis_profile.install_zip(path, sha256=expected_digest)` for trusted local archives. Installation replaces plugin code while preserving the profile. The CLI and Desktop share that profile sequentially. Do not install during an open session. The lock belongs to the profile instance. Installation does not exercise the Plugin Manager dialog or resolve dependencies. Only use trusted sources, archives and scenarios; temporary profiles are not a sandbox. Keep secrets out of arguments, reports and process logs.

`qgis_app` clears the project and restores settings after each test. Release owned tasks, signals, providers and widgets explicitly. Use a separate process for global changes such as resetting the authentication database. Do not create a plain QApplication before `qgis_app` in the same process.

## Testing this package

Install the wheel in a disposable environment with pytest >=9.0.3. Run `python -m pytest tests` for the Python-only suite. Run `python -m pytest integration --run-qgis-desktop` separately with system PyQGIS, pytest-qt and the matching `PYTEST_QT_API` (`pyqt5` or `pyqt6`). The CLI test uses a native algorithm to check transport, including invalid inputs; test your own provider in the product repository. The Desktop tests require no installed third-party plugins. Use `QT_QPA_PLATFORM=offscreen` for headless API tests and `QGSMITH_DESKTOP_QPA=xcb` with Xvfb when Desktop requires X11.
