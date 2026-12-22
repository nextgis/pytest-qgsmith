import subprocess

import pytest


@pytest.mark.qgis_process
@pytest.mark.qgis_processing
def test_algorithm_protocol(qgis_process, tmp_path):
    algorithm = "native:creategrid"
    assert algorithm in qgis_process.algorithms()
    output = tmp_path / "test grid.geojson"
    inputs = {
        "TYPE": 0,
        "EXTENT": "0,2,0,2",
        "CRS": "EPSG:3857",
        "HSPACING": 1,
        "VSPACING": 1,
        "OUTPUT": str(output),
    }
    with pytest.raises(subprocess.CalledProcessError) as failure:
        qgis_process.run(algorithm, {**inputs, "HSPACING": -1})
    assert "HSPACING" in failure.value.stderr
    assert not output.exists()
    assert qgis_process.run(algorithm, inputs)["OUTPUT"] == str(output)
    assert output.is_file()
