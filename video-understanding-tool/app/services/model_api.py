import logging
from typing import Any

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


class SiliconFlowAPIError(Exception):
    """封装第三方模型接口调用失败信息。"""

    def __init__(self, message: str, status_code: int = 502, payload: Any | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.payload = payload


async def analyze_video(
    video_url: str,
    prompt: str,
    settings: Settings,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """按 SiliconFlow 多模态规范调用视频理解接口。"""

    if not settings.model_api_key:
        raise SiliconFlowAPIError("MODEL_API_KEY 未配置，无法调用视频理解模型。", status_code=500)

    payload: dict[str, Any] = {
        "model": settings.model_name,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "video_url",
                        "video_url": {
                            "url": video_url,
                            "detail": settings.video_detail,
                            "max_frames": settings.video_max_frames,
                            "fps": settings.video_fps,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "max_tokens": settings.max_tokens,
        "stream": False,
    }

    headers = {
        "Authorization": f"Bearer {settings.model_api_key}",
        "Content-Type": "application/json",
    }

    async def _send(request_client: httpx.AsyncClient) -> httpx.Response:
        return await request_client.post(
            settings.model_api_url,
            json=payload,
            headers=headers,
            timeout=settings.request_timeout,
        )

    try:
        if client is None:
            async with httpx.AsyncClient() as managed_client:
                response = await _send(managed_client)
        else:
            response = await _send(client)
    except httpx.TimeoutException as exc:
        logger.exception("调用 SiliconFlow 超时")
        raise SiliconFlowAPIError("调用 SiliconFlow 超时，请稍后重试。", status_code=504) from exc
    except httpx.HTTPError as exc:
        logger.exception("调用 SiliconFlow 网络异常")
        raise SiliconFlowAPIError(f"调用 SiliconFlow 网络异常: {exc}", status_code=502) from exc

    trace_id = response.headers.get("x-siliconcloud-trace-id")

    try:
        response_data = response.json()
    except ValueError as exc:
        logger.exception("SiliconFlow 返回了非 JSON 响应")
        raise SiliconFlowAPIError(
            "SiliconFlow 返回了无法解析的响应。",
            status_code=502,
            payload={"raw_text": response.text, "trace_id": trace_id},
        ) from exc

    if response.status_code >= 400:
        logger.error("SiliconFlow 返回错误: %s", response_data)
        error_message = _extract_error_message(response_data) or "SiliconFlow 请求失败。"
        raise SiliconFlowAPIError(
            f"{error_message}",
            status_code=response.status_code,
            payload={"response": response_data, "trace_id": trace_id},
        )

    content = _extract_content(response_data)
    if content is None:
        logger.error("SiliconFlow 响应缺少 content 字段: %s", response_data)
        raise SiliconFlowAPIError(
            "SiliconFlow 响应中未找到可用的分析结果。",
            status_code=502,
            payload={"response": response_data, "trace_id": trace_id},
        )

    return {
        "content": content,
        "model": response_data.get("model", settings.model_name),
        "usage": response_data.get("usage"),
        "trace_id": trace_id,
        "raw_response": response_data,
        "request_payload": payload,
    }


def _extract_content(response_data: dict[str, Any]) -> str | None:
    """从兼容 OpenAI 的响应中提取文本结果。"""

    choices = response_data.get("choices")
    if not choices:
        return None

    message = choices[0].get("message", {})
    content = message.get("content")

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_value = item.get("text")
                if isinstance(text_value, str):
                    parts.append(text_value)
        if parts:
            return "\n".join(parts).strip()

    return None


def _extract_error_message(response_data: dict[str, Any]) -> str | None:
    """兼容不同错误响应结构，尽量提取清晰报错。"""

    error = response_data.get("error")
    if isinstance(error, dict):
        message = error.get("message")
        if isinstance(message, str):
            return message
    if isinstance(error, str):
        return error

    message = response_data.get("message")
    if isinstance(message, str):
        return message

    return None
