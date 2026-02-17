# Nginx 설정

## 역할

- 포트 80 수신.
- `/api/` → PocketBase (8090)로 프록시.
- 그 외 경로 → FastAPI (8000)로 프록시.

## 예시 (snippet)

```nginx
server {
    listen 80;
    server_name _;

    location /api/ {
        proxy_pass http://pocketbase:8090/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://fastapi:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

- 실제 파일은 `nginx/nginx.conf` 등으로 두고, docker-compose에서 마운트.
