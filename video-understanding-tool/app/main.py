import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.video import router as video_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")

# 为本地调试和前后端分离场景放开跨域限制。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册视频分析相关接口。
app.include_router(video_router)


@app.get("/")
async def root() -> dict[str, str | bool]:
    """返回服务健康状态，便于部署后快速检查。"""

    return {
        "name": settings.app_name,
        "status": "ok",
        "debug": settings.debug,
    }
