import hashlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZipInfo

import pytest

from pytest_qgsmith import Profile


@pytest.mark.parametrize("name", ["my-plugin", "QGIS3-getWKT", "SRTM-Downloader"])
def test_hyphenated_plugin_id(qgis_profile: Profile, tmp_path: Path, name: str):
    source = tmp_path / name
    source.mkdir()
    (source / "__init__.py").write_text("")
    (source / "metadata.txt").write_text("[general]\nname=Test\nversion=1\n")
    assert qgis_profile.install_source(source).plugin_id == name
    path = tmp_path / "release.zip"
    with ZipFile(path, "w") as package:
        for file in source.iterdir():
            package.write(file, f"{name}/{file.name}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert qgis_profile.install_zip(path, sha256=digest).plugin_id == name
    assert (qgis_profile.plugins / name / "metadata.txt").is_file()
    assert not (qgis_profile.plugins / name.replace("-", "_")).exists()


@pytest.mark.parametrize("name", ["my.plugin", "-plugin", "my plugin", "1plugin"])
def test_invalid_module_name(qgis_profile: Profile, tmp_path: Path, name: str):
    source = tmp_path / name
    source.mkdir()
    with pytest.raises(ValueError, match="standalone plugin directory"):
        qgis_profile.install_source(source)
    path = tmp_path / "release.zip"
    with ZipFile(path, "w") as package:
        package.writestr(f"{name}/__init__.py", "")
        package.writestr(f"{name}/metadata.txt", "[general]\nname=Test\nversion=1\n")
    with pytest.raises(ValueError, match="Invalid plugin module"):
        qgis_profile.install_zip(
            path, sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )


def archive(path: Path, version: str, extra: str = "") -> str:
    with ZipFile(path, "w") as package:
        package.writestr(
            "sample/metadata.txt", f"[general]\nname=Sample\nversion={version}\n"
        )
        package.writestr("sample/__init__.py", "")
        if extra == "link":
            link = ZipInfo("sample/alias")
            link.external_attr = 0o120777 << 16
            package.writestr(link, "metadata.txt")
        elif extra:
            package.writestr(extra, "")
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def installed(qgis_profile: Profile, tmp_path: Path) -> Profile:
    old = tmp_path / "old.zip"
    plugin = qgis_profile.install_zip(
        old, sha256=archive(old, "1", "sample/obsolete.py")
    )
    assert (plugin.plugin_id, plugin.version) == ("sample", "1")
    return qgis_profile


def test_replace_only_plugin(installed: Profile, tmp_path: Path) -> None:
    settings = installed.plugins.parents[1] / "settings.ini"
    settings.write_text("keep")
    other = installed.plugins / "other"
    other.mkdir()
    path = tmp_path / "new.zip"
    plugin = installed.install_zip(path, sha256=archive(path, "2"))
    assert plugin.version == "2"
    assert not (installed.plugins / "sample/obsolete.py").exists()
    assert settings.read_text() == "keep" and other.is_dir()


@pytest.mark.parametrize(
    "extra",
    [
        "../escape",
        "sample/../escape",
        "other/code",
        "sample/Metadata.txt",
        "link",
        "bad-hash",
        "bad-zip",
        "missing-version",
    ],
)
def test_invalid_candidate(installed: Profile, tmp_path: Path, extra: str) -> None:
    path = tmp_path / "new.zip"
    if extra == "bad-zip":
        path.write_bytes(b"corrupt")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    elif extra == "bad-hash":
        archive(path, "2")
        digest = "0" * 64
    elif extra == "missing-version":
        digest = archive(path, "")
    else:
        digest = archive(path, "2", extra)
    with pytest.raises((ValueError, BadZipFile)):
        installed.install_zip(path, sha256=digest)
    assert (installed.plugins / "sample/obsolete.py").exists()
    assert not (installed.root / "escape").exists()


def test_restore_after_failed_rename(
    installed: Profile, tmp_path: Path, monkeypatch
) -> None:
    path = tmp_path / "new.zip"
    digest = archive(path, "2")
    rename = Path.rename

    def fail_install(source, target):
        if source.name == "sample" and target.parent == installed.plugins:
            raise PermissionError("simulated replacement failure")
        return rename(source, target)

    monkeypatch.setattr(Path, "rename", fail_install)
    with pytest.raises(PermissionError, match="replacement failure"):
        installed.install_zip(path, sha256=digest)
    assert (installed.plugins / "sample/obsolete.py").exists()
