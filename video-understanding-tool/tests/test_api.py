from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    """为每个用例注入独立的临时视频目录。"""

    settings = Settings(
        MODEL_API_KEY="test-key",
        VIDEO_BASE_URL="https://example.com/videos/",
        VIDEO_STORAGE_PATH=tmp_path,
    )

    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_root_healthcheck(client: TestClient) -> None:
    """根路径返回健康状态。"""

    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_videos(client: TestClient, tmp_path: Path) -> None:
    """视频列表接口返回当前目录内文件。"""

    sample = tmp_path / "demo.mp4"
    sample.write_bytes(b"video")

    response = client.get("/api/v1/videos")
    assert response.status_code == 200
    payload = response.json()
    assert payload["items"][0]["name"] == "demo.mp4"


def test_upload_video(client: TestClient, tmp_path: Path) -> None:
    """上传接口会把文件保存到挂载目录。"""

    response = client.post(
        "/api/v1/upload",
        files={"file": ("upload.mp4", b"binary-video", "video/mp4")},
    )

    assert response.status_code == 201
    assert (tmp_path / "upload.mp4").read_bytes() == b"binary-video"


@pytest.mark.asyncio
async def test_analyze_rejects_invalid_path() -> None:
    """请求模型前先阻止路径穿越。"""

    from app.routers.video import AnalyzeRequest

    with pytest.raises(ValueError):
        AnalyzeRequest(video_name="../secret.mp4")
