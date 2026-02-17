FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
ENV UV_SYSTEM_PYTHON=1
WORKDIR /app

COPY pyproject.toml uv.lock* ./
COPY . .

# 의존성 설치 (uv.lock 없거나 구버전이면 uv sync가 lock 생성/갱신)
RUN uv sync --frozen --no-install-project 2>/dev/null || uv sync --no-install-project

# 실행 시 작업 디렉터리가 /app 이므로 src 임포트 가능
CMD ["uv", "run", "python", "src/crawler/main.py"]
