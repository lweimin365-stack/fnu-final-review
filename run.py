"""启动脚本：启动服务并自动打开浏览器。"""
import os
import threading
import webbrowser

import uvicorn

PORT = int(os.environ.get("EXAM_PORT", "8000"))
URL = f"http://127.0.0.1:{PORT}"


def open_browser():
    try:
        webbrowser.open(URL)
    except Exception:
        pass


if __name__ == "__main__":
    print("=" * 56)
    print("  阜阳师范大学学生期末考试平台")
    print(f"  访问地址：{URL}")
    print("  演示账号：2021115071 / 123456")
    print("  按 Ctrl + C 停止服务")
    print("=" * 56)
    threading.Timer(1.5, open_browser).start()
    uvicorn.run("backend.main:app", host="127.0.0.1", port=PORT, log_level="info")