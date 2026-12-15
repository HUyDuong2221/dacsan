FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Backend chạy bằng user "app" (uid 10001), không chạy bằng root. Container khởi động bằng root chỉ để trao cho app quyền
# các thư mục dữ liệu (volume tạo từ bản cũ chạy bằng root), rồi chuyển hẳn sang app.
# `docker compose exec backend ...` vẫn vào bằng root (chạy pytest, lệnh reset 2FA).
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app && printf '%s\n' \
      '#!/bin/sh' \
      'set -e' \
      'if [ "$(id -u)" = 0 ]; then' \
      '  for d in "${MEDIA_DIR:-/data/media}" "${PRIVATE_DIR:-/data/private}"; do' \
      '    mkdir -p "$d"' \
      '    find "$d" ! -user app -exec chown -h app:app {} +' \
      '  done' \
      '  b="${BACKUP_DIR:-/backups}"' \
      '  if [ -d "$b" ]; then find "$b" -maxdepth 1 ! -user app -exec chown -h app:app {} +; fi' \
      '  export HOME=/home/app USER=app' \
      '  exec setpriv --reuid=app --regid=app --init-groups "$@"' \
      'fi' \
      'exec "$@"' \
      > /usr/local/bin/docker-entrypoint && chmod 755 /usr/local/bin/docker-entrypoint
COPY alembic.ini .
COPY app ./app
COPY tests ./tests
EXPOSE 8000
ENTRYPOINT ["docker-entrypoint"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
