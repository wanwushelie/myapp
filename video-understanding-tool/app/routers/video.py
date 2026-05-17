import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field, field_validator

from app.config import Settings, get_settings
from app.services.model_api import SiliconFlowAPIError, analyze_video

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["video"])
DEFAULT_PROMPT = "请描述这个视频的内容。"


class AnalyzeRequest(BaseModel):
    """视频分析请求体。"""

    video_name: str = Field(..., description="视频文件在存储目录中的相对路径")
    prompt: str = Field(default=DEFAULT_PROMPT, description="分析提示词")

    @field_validator("video_name")
    @classmethod
    def validate_video_name(cls, value: str) -> str:
        """拒绝空字符串、绝对路径和路径穿越。"""

        cleaned = value.strip().replace("\\", "/")
        if not cleaned:
            raise ValueError("video_name 不能为空")
        path = Path(cleaned)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("video_name 必须是安全的相对路径")
        return cleaned

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        """当传入空提示词时回退到默认提示词。"""

        cleaned = value.strip()
        return cleaned or DEFAULT_PROMPT


class AnalyzeResponse(BaseModel):
    """视频分析结果。"""

    video_name: str
    video_url: str
    prompt: str
    model: str
    result: str
    usage: dict | None = None
    trace_id: str | None = None


class VideoItem(BaseModel):
    """视频列表项。"""

    name: str
    url: str
    size_bytes: int


class VideoListResponse(BaseModel):
    """视频列表响应。"""

    items: list[VideoItem]


class UploadResponse(BaseModel):
    """视频上传响应。"""

    filename: str
    saved_path: str
    video_url: str
    size_bytes: int


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_video_endpoint(
    request: AnalyzeRequest,
    settings: Settings = Depends(get_settings),
) -> AnalyzeResponse:
    """根据视频公网地址调用云端模型完成理解。"""

    video_path = settings.video_storage_path / request.video_name
    if not video_path.exists() or not video_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="视频文件不存在")

    video_url = f"{settings.normalized_video_base_url}{request.video_name}"

    try:
        result = await analyze_video(video_url=video_url, prompt=request.prompt, settings=settings)
    except SiliconFlowAPIError as exc:
        logger.warning("视频分析失败: %s", exc.message)
        raise HTTPException(
            status_code=exc.status_code,
            detail={
                "message": exc.message,
                "payload": exc.payload,
            },
        ) from exc

    return AnalyzeResponse(
        video_name=request.video_name,
        video_url=video_url,
        prompt=request.prompt,
        model=result["model"],
        result=result["content"],
        usage=result.get("usage"),
        trace_id=result.get("trace_id"),
    )


@router.get("/videos", response_model=VideoListResponse)
async def list_videos(settings: Settings = Depends(get_settings)) -> VideoListResponse:
    """列出存储目录中的视频文件，便于客户端选择。"""

    storage_path = settings.video_storage_path
    storage_path.mkdir(parents=True, exist_ok=True)

    items: list[VideoItem] = []
    for file_path in sorted(storage_path.rglob("*")):
        if file_path.is_file():
            relative_name = file_path.relative_to(storage_path).as_posix()
            items.append(
                VideoItem(
                    name=relative_name,
                    url=f"{settings.normalized_video_base_url}{relative_name}",
                    size_bytes=file_path.stat().st_size,
                )
            )

    return VideoListResponse(items=items)


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> UploadResponse:
    """上传视频文件到挂载目录，便于后续直接分析。"""

    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传文件名不能为空")

    safe_path = Path(filename.replace("\\", "/"))
    if safe_path.is_absolute() or ".." in safe_path.parts:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件路径不合法")

    destination = settings.video_storage_path / safe_path
    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        content = await file.read()
        destination.write_bytes(content)
    except OSError as exc:
        logger.exception("保存上传文件失败")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="保存文件失败") from exc
    finally:
        await file.close()

    relative_name = destination.relative_to(settings.video_storage_path).as_posix()
    return UploadResponse(
        filename=filename,
        saved_path=str(destination),
        video_url=f"{settings.normalized_video_base_url}{relative_name}",
        size_bytes=destination.stat().st_size,
    )
