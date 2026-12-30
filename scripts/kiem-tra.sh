#!/usr/bin/env bash
# Kiểm tra trước khi phát hành: kiểm thử backend, kiểm tra kiểu, build production, rà thư viện frontend.
# Chạy ở máy có Docker (máy lập trình Windows: chạy trong WSL), từ thư mục gốc dự án:  bash scripts/kiem-tra.sh
# Chỉ tạo image tạm rồi xóa; không đụng tới container, volume hay dữ liệu đang chạy.
set -u
cd "$(dirname "$0")/.." || exit 2
BE=dacsan-kiemtra-be FE=dacsan-kiemtra-fe FEDEPS=dacsan-kiemtra-fedeps
fail=0
step() { # tên lệnh...
  local name=$1; shift
  echo "=== $name"
  if "$@"; then echo "--- ĐẠT: $name"; else echo "--- LỖI: $name"; fail=1; fi
}

step "build image backend" docker build -q -t $BE -f deploy/docker/backend/Dockerfile backend
step "kiểm thử backend" docker run --rm $BE python -m pytest -q -p no:cacheprovider
step "cài thư viện frontend" docker build -q --target deps -t $FEDEPS -f deploy/docker/frontend/Dockerfile frontend
step "kiểm tra kiểu" docker run --rm -v "$PWD/frontend/src:/app/src:ro" -v "$PWD/frontend/tsconfig.json:/app/tsconfig.json:ro" \
  $FEDEPS npx tsc --noEmit --incremental false
step "build production" docker build -q --target run -t $FE -f deploy/docker/frontend/Dockerfile frontend
echo "=== rà thư viện frontend (chỉ báo cáo, không làm hỏng lượt kiểm tra)"
docker run --rm $FEDEPS sh -c 'npm audit --omit=dev 2>&1 | tail -n 3'

docker image rm -f $BE $FE $FEDEPS >/dev/null 2>&1
[ $fail -eq 0 ] && echo "TẤT CẢ ĐẠT" || echo "CÓ BƯỚC LỖI"
exit $fail
