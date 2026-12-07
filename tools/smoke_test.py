"""端到端冒烟测试：登录 → 考试 → 交卷 → 导入题库 → 生成文件 → 下载。

用法：先启动服务（python run.py 或 uvicorn），再执行
    python tools/smoke_test.py [http://127.0.0.1:8000]
"""
import json
import os
import sys
import urllib.request
import uuid
from http.cookiejar import CookieJar

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "示例题库文件")

jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def request(path, data=None, method=None, headers=None, raw=False):
    url = BASE + path
    body = None
    hdrs = headers or {}
    if data is not None and not raw:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    elif data is not None:
        body = data
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method or ("POST" if body else "GET"))
    with opener.open(req, timeout=30) as resp:
        content = resp.read()
        if resp.headers.get("content-type", "").startswith("application/json"):
            return json.loads(content.decode())
        return {"_bytes": len(content), "_type": resp.headers.get("content-type")}


def multipart_upload(path, file_path, fields=None):
    boundary = "----smoke" + uuid.uuid4().hex
    filename = os.path.basename(file_path)
    with open(file_path, "rb") as f:
        content = f.read()
    parts = []
    for k, v in (fields or {}).items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
                 f"Content-Type: application/octet-stream\r\n\r\n".encode())
    parts.append(content)
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    body = b"".join(parts)
    return request(path, data=body, method="POST",
                   headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, raw=True)


def main():
    print("1) 登录")
    login = request("/api/auth/login", {"student_no": "2021115071", "password": "123456"})
    print("   用户:", login["user"]["name"], login["user"]["student_no"])

    print("2) 获取试卷")
    papers = request("/api/papers")
    print("   试卷数:", len(papers), [p["title"] for p in papers])

    target = papers[0]
    print("3) 开始考试:", target["title"])
    start = request(f"/api/papers/{target['id']}/start", {})
    aid = start["attempt_id"]
    attempt = request(f"/api/attempts/{aid}")
    print("   题目数:", len(attempt["questions"]), "剩余秒:", attempt["remaining"])

    for q in attempt["questions"]:
        answer = {"single": "A", "multiple": "AB", "judge": "T", "fill": "1024",
                  "short": "传染性 潜伏性 破坏性 安装杀毒软件 定期备份重要数据"}.get(q["type"], "A")
        request(f"/api/attempts/{aid}/answer", {"question_id": q["id"], "answer": answer})

    print("4) 交卷")
    sub = request(f"/api/attempts/{aid}/submit", {})
    print("   得分:", sub["score"])
    result = request(f"/api/attempts/{aid}/result")
    print("   错题:", result["wrong_count"], "题型统计:", len(result["type_stats"]), "建议:", len(result["suggestions"]))

    print("5) 导入示例题库")
    if os.path.isdir(SAMPLES):
        for name in sorted(os.listdir(SAMPLES)):
            if not name.startswith("示例题库_"):
                continue
            res = multipart_upload("/api/import/upload", os.path.join(SAMPLES, name))
            print(f"   {name}: ok={res.get('ok')} 题数={res.get('parsed')} 课程={res.get('course')}")
    else:
        print("   跳过，未找到示例题库目录")

    print("6) 智能组卷")
    gen = request("/api/generate/paper", {
        "course_id": None, "title": "冒烟测试卷", "duration": 60,
        "counts": {"single": 5, "multiple": 2, "judge": 3, "fill": 2, "short": 1},
        "save_as_paper": False,
    })
    print("   生成:", gen["filename"], "题目数:", gen["count"])

    print("7) 生成学情报告与成绩表")
    rep = request("/api/generate/report", {})
    stats = request("/api/generate/stats", {})
    print("   报告:", rep["filename"])
    print("   成绩表:", stats["filename"])

    print("8) 下载校验")
    for item in (("paper", gen["export_id"]), ("report", rep["export_id"]), ("stats", stats["export_id"])):
        data = request(f"/api/download/{item[1]}")
        print(f"   {item[0]}: {data.get('_bytes')} 字节")

    print("9) 本校化链路：课程 → 上传讲义 → 知识点")
    home = request("/api/home")
    print("   学校:", home["school"]["name"], "课程:", len(home["courses"]),
          "错题:", home["mistake_count"])
    course_id = home["courses"][0]["id"]
    detail = request(f"/api/courses/{course_id}")
    print("   课程:", detail["course"]["name"], "章节:", len(detail["chapters"]),
          "知识点:", detail["stats"]["kp_total"], "题库:", detail["stats"]["question_count"])

    lecture = os.path.join(SAMPLES, "示例讲义_操作系统.txt")
    if os.path.exists(lecture):
        mat = multipart_upload("/api/materials/upload", lecture, {"course_id": str(course_id)})
        print(f"   讲义上传: ok={mat['ok']} 字符={mat['chars']} 知识点={mat['knowledge_count']} 新题={mat['question_count']}")
    else:
        print("   跳过讲义上传，未找到示例讲义")

    print("10) 生成复习计划")
    plan = request("/api/plan/generate", {"course_id": course_id, "exam_date": "2026-12-25", "daily_minutes": 60})
    pdetail = request(f"/api/plans/{plan['plan_id']}")
    print("   计划天数:", pdetail["plan"]["days"], "日程块:", len(pdetail["days"]),
          "今天:", pdetail["plan"]["today_index"])

    print("11) 知识点专项练习")
    prac = request("/api/practice/start", {"course_id": course_id, "count": 8})
    pat = request(f"/api/attempts/{prac['attempt_id']}")
    for q in pat["questions"]:
        request(f"/api/attempts/{prac['attempt_id']}/answer",
                {"question_id": q["id"], "answer": {"single": "A", "multiple": "AB", "judge": "T",
                                                    "fill": "操作系统", "short": "进程 资源 调度"}.get(q["type"], "A")})
    psub = request(f"/api/attempts/{prac['attempt_id']}/submit", {})
    print("   练习提交:", psub["score"], "分")

    print("12) 错题本与掌握度")
    mis = request("/api/mistakes")
    print("   错题数:", len(mis), "首题:", (mis[0]["stem"][:24] + "…") if mis else "-")
    if mis:
        request(f"/api/mistakes/{mis[0]['question_id']}/master", {})
        after = request("/api/mistakes")
        print("   标记掌握后待攻克:", sum(1 for m in after if not m["mastered"]))
    home2 = request("/api/home")
    print("   掌握度:", [(c["name"], c["mastery"]) for c in home2["courses"]])

    print("13) 导出复习提纲与错题本")
    outline = request("/api/export/outline", {"course_id": course_id})
    mistakebook = request("/api/export/mistakes", {})
    print("   提纲:", outline["filename"])
    print("   错题本:", mistakebook["filename"])
    for item in (("outline", outline["export_id"]), ("mistakes", mistakebook["export_id"])):
        data = request(f"/api/download/{item[1]}")
        print(f"   {item[0]}: {data.get('_bytes')} 字节")

    print("\n全部流程通过 ✅")


if __name__ == "__main__":
    main()