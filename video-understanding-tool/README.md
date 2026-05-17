# AI 视频理解工具

这是一个基于 FastAPI 的视频理解服务，用于把服务器上可公网访问的视频地址提交给 SiliconFlow 的 Qwen/Qwen3.5-4B 多模态模型完成分析。

## 功能说明

- 提供 `POST /api/v1/analyze`，按视频文件名拼装公网 URL 并调用模型接口
- 提供 `GET /api/v1/videos`，列出挂载目录中的视频文件
- 提供 `POST /api/v1/upload`，上传视频到挂载目录
- 支持 Docker / docker-compose 部署
- 使用环境变量管理第三方 API 和视频存储配置

## 目录结构

```text
video-understanding-tool/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── routers/
│   │   ├── __init__.py
│   │   └── video.py
│   └── services/
│       ├── __init__.py
│       └── model_api.py
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## 本地开发

1. 创建并激活虚拟环境
2. 安装依赖：

```bash
pip install -r requirements.txt
```

3. 复制环境变量模板：

```bash
copy .env.example .env
```

4. 根据实际情况修改 `.env` 中的 `MODEL_API_KEY`、`VIDEO_BASE_URL`、`VIDEO_STORAGE_PATH`
5. 启动服务：

```bash
uvicorn app.main:app --reload
```

## 接口示例

### 1. 分析视频

```http
POST /api/v1/analyze
Content-Type: application/json

{
  "video_name": "example.mp4",
  "prompt": "请描述这个视频的内容。"
}
```

### 2. 列出视频

```http
GET /api/v1/videos
```

### 3. 上传视频

```http
POST /api/v1/upload
Content-Type: multipart/form-data
file=@example.mp4
```

## Docker 部署

1. 在服务器项目目录准备 `.env`
2. 确保服务器的 `/data/videos` 已存在，并且 Nginx 已把它映射为 `https://mydomain.com/videos/`
3. 运行：

```bash
docker-compose up -d --build
```

## SiliconFlow 请求格式说明

本项目使用 `chat/completions` 接口，消息体采用多模态数组格式，核心片段如下：

```json
{
  "model": "Qwen/Qwen3.5-4B",
  "messages": [
    {
      "role": "user",
      "content": [
        {
          "type": "video_url",
          "video_url": {
            "url": "https://mydomain.com/videos/example.mp4",
            "detail": "high",
            "max_frames": 16,
            "fps": 1
          }
        },
        {
          "type": "text",
          "text": "请描述这个视频的内容。"
        }
      ]
    }
  ],
  "max_tokens": 1024
}
```

## 注意事项

- `video_name` 只允许相对路径，代码已阻止 `..` 路径穿越
- 远程模型必须能通过公网访问视频 URL
- 长视频建议控制 `fps` 和 `max_frames`，降低成本和延迟
