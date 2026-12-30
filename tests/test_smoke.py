import hashlib
from zipfile import ZipFile

import pytest

pytest_plugins = ["pytester"]


@pytest.fixture
def project(pytester):
    pytester.makeconftest("""
        from pytest_qgsmith import Desktop

        def check(self, plugin, *, reload):
            assert (plugin.plugin_id, plugin.version) == ('test-plugin', '1.0')
            assert (self.profile.plugins / plugin.plugin_id / '__init__.py').is_file()
            assert reload

        Desktop.check_plugin = check
    """)
    source = pytester.path / "test-plugin"
    source.mkdir()
    (source / "__init__.py").write_text("")
    (source / "metadata.txt").write_text("[general]\nname=Test\nversion=1.0\n")
    path = pytester.path / "plugin.zip"
    with ZipFile(path, "w") as archive:
        for file in source.iterdir():
            archive.write(file, f"test-plugin/{file.name}")
    return pytester


@pytest.mark.parametrize("zipped", [True, False])
def test_smoke_only(project, zipped):
    project.makepyfile('raise RuntimeError("unexpected collection")')
    args = ["test-plugin"]
    if zipped:
        data = (project.path / "plugin.zip").read_bytes()
        args = ["plugin.zip", "--qgis-sha256", hashlib.sha256(data).hexdigest().upper()]
    result = project.runpytest_subprocess(
        "--qgis-smoke", "--qgis-reload", "--qgis-plugin", *args
    )
    result.assert_outcomes(passed=1)


def test_explicit_tests(project):
    project.makepyfile("""
        def test_fixture(qgis_plugin):
            assert qgis_plugin.plugin_id == 'test-plugin'

        def test_disabled(qgis_desktop):
            assert False
    """)
    result = project.runpytest_subprocess(
        "--qgis-smoke", "--qgis-reload", "--qgis-plugin", "test-plugin", "."
    )
    result.assert_outcomes(passed=2, skipped=1)


@pytest.mark.parametrize(
    "args",
    [
        ["--qgis-smoke"],
        ["--qgis-reload"],
        ["--qgis-plugin", "plugin.zip"],
        ["--qgis-plugin", "test-plugin", "--qgis-sha256", "0" * 64],
        ["--qgis-plugin", "missing"],
    ],
)
def test_usage(project, args):
    assert project.runpytest_subprocess(*args).ret == pytest.ExitCode.USAGE_ERROR


def test_wrong_digest(project):
    result = project.runpytest_subprocess(
        "--qgis-smoke", "--qgis-plugin", "plugin.zip", "--qgis-sha256", "0" * 64
    )
    result.assert_outcomes(errors=1)
