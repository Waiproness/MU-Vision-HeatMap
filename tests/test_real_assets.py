"""Offline regression checks for the API asset pipeline."""
from pathlib import Path
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from tools import fetch_valorant_assets as assets
from tools.generate_synthetic_minimap import SIZE, compose, load_assets


def test_download_mapping(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Use killStreamIcon for weapons, skip missing maps and preserve existing icons."""
    base = "https://media.valorant-api.com/"
    rows = {
        "agents": [{"displayName": "KAY/O", "displayIcon": base+"kayo.png"}],
        "maps": [{"displayName": "The Range", "displayIcon": None}],
        "weapons": [{"displayName": "Ghost", "displayIcon": base+"wrong.png",
                     "killStreamIcon": base+"feed.png"}],
    }
    requests = []
    image = np.zeros((40, 40, 4), np.uint8)
    image[10:30, 15:25] = (20, 40, 80, 255)
    png = cv2.imencode(".png", image)[1].tobytes()

    def fake_fetch(url: str) -> Mock:
        """Supply metadata and track each actual image request."""
        if url.startswith(base):
            requests.append(url)
            return Mock(content=png)
        endpoint = url.split("/")[-1].split("?")[0]
        response = Mock()
        response.json.return_value = {"data": rows[endpoint]}
        return response

    monkeypatch.setattr(assets, "ASSETS", tmp_path)
    monkeypatch.setattr(assets, "fetch", fake_fetch)
    monkeypatch.setattr("sys.argv", ["fetch_valorant_assets.py"])
    assets.main()
    assets.main()
    assert requests == [base+"kayo.png", base+"feed.png"]
    assert (tmp_path / "weapons/ghost.png").read_bytes() == png
    icons = load_assets(tmp_path / "agents", True, False)
    assert icons["kayo"].shape == (20, 10, 4)
    board = np.zeros((SIZE, SIZE, 3), np.uint8)
    frame, labels = compose(board, list(icons.values()), np.random.default_rng(42))
    assert frame.shape == (400, 400, 3)
    for label in labels:
        assert 24 <= float(label.split()[3]) * 400 <= 36
    monkeypatch.setattr("sys.argv", ["fetch_valorant_assets.py", "--overwrite"])
    assets.main()
    assert len(requests) == 4


def test_bad_png_preserves_original(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject HTML responses even if the HTTP status is successful."""
    path = tmp_path / "icon.png"
    path.write_bytes(b"previous")
    monkeypatch.setattr(assets, "fetch", lambda url: Mock(content=b"<html>"))
    assert not assets.download((path, "https://media.valorant-api.com/icon.png"))
    assert path.read_bytes() == b"previous"
