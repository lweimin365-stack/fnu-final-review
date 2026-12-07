@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动 阜阳师范大学学生期末考试平台 ...
python run.py
if errorlevel 1 (
  echo.
  echo 启动失败，请先执行：pip install -r requirements.txt
  pause
)