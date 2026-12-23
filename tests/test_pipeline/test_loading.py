import hashlib
import io
import zipfile
from unittest import mock

import pytest

from pyscrew.config import ScenarioConfig
from pyscrew.pipeline.loading import ChecksumError, load_data


def _mock_download(content):
    """Create a mocked streaming response that serves the given bytes."""
    response = mock.MagicMock()
    response.headers = {"content-length": str(len(content))}
    response.iter_content.return_value = [content]
    return response


@pytest.fixture
def archive():
    """Minimal scenario archive as bytes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zip_file:
        zip_file.writestr("labels.csv", "run_id\n1\n")
        zip_file.writestr("json/001_test/run.json", "{}")
    return buffer.getvalue()


def test_load_data(tmp_path, archive):
    """Test that an archive is downloaded with a timeout, verified and extracted."""
    config = ScenarioConfig("s05", cache_dir=tmp_path)
    checksum = hashlib.md5(archive, usedforsecurity=False).hexdigest()

    with (
        mock.patch.object(ScenarioConfig, "get_md5_checksum", return_value=checksum),
        mock.patch("requests.get", return_value=_mock_download(archive)) as get,
    ):
        load_data(config)

    assert get.call_args.kwargs["timeout"] is not None
    extracted = list((tmp_path / "extracted").iterdir())
    assert len(extracted) == 1
    assert (extracted[0] / "labels.csv").is_file()
    assert (extracted[0] / "json" / "001_test" / "run.json").is_file()


def test_load_data_rejects_wrong_checksum(tmp_path, archive):
    """Test that an archive with an unexpected checksum is rejected and removed."""
    config = ScenarioConfig("s05", cache_dir=tmp_path)

    with mock.patch("requests.get", return_value=_mock_download(archive)):
        with pytest.raises(ChecksumError):
            load_data(config)

    assert not list((tmp_path / "archives").iterdir())
