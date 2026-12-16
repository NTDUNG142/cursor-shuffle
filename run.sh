#!/usr/bin/env bash
set -e

cd "$(dirname "$(readlink -f "$0")")"

# 1. Đã có .venv cài sẵn PySide6 -> mở app ngay lập tức
if [ -x ".venv/bin/python" ] && .venv/bin/python -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
    exec .venv/bin/python main.py "$@"
fi

# 2. Máy đã có sẵn PySide6 ở môi trường hiện tại -> chạy thẳng, không cần tạo .venv
if python3 -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
    exec python3 main.py "$@"
fi

# 3. Chưa có -> tự tạo .venv và cài dependencies từ requirements.txt
echo "[Cursor Shuffle] First run: setting up local environment and installing dependencies..."

if [ ! -d ".venv" ]; then
    if ! python3 -m venv .venv; then
        rm -rf .venv
        echo "Error: Failed to create virtual environment."
        echo "Install python3-venv first (e.g. sudo apt install python3-venv), then run ./run.sh again."
        exit 1
    fi
fi

.venv/bin/python -m pip install --upgrade pip
if [ -f "requirements.txt" ]; then
    .venv/bin/python -m pip install -r requirements.txt
else
    .venv/bin/python -m pip install PySide6-Essentials
fi

exec .venv/bin/python main.py "$@"
