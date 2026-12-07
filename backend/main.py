"""阜阳师范大学学生期末考试平台 —— 后端主程序。"""
import hashlib
import json
import os
import random
import re
import uuid
from datetime import datetime

from fastapi import Cookie, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import exporters, parsers, planner, knowledge
from .auth import create_session, drop_session, make_password, user_by_token, verify_password
from .database import (
    DB_PATH, EXPORT_DIR, MATERIAL_DIR, UPLOAD_DIR, execute, get_conn, init_db, query_all, query_one,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
MAX_UPLOAD = 30 * 1024 * 1024

app = FastAPI(title="阜阳师范大学学生期末考试平台", version="1.0")
init_db()


# ------------------------------------------------------------------ 工具
def current_user(session: str = Cookie(default=None), authorization: str = Header(default=None)):
    token = session
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    user = user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    return user


def norm_text(text):
    if not text:
        return ""
    text = str(text).strip().lower()
    return re.sub(r"[\s,，.。;；:：、'\"“”‘’()（）]", "", text)


def grade_question(q, user_answer):
    """返回 (得分比例, 是否需要人工复核)"""
    ua = (user_answer or "").strip()
    ans = (q["answer"] or "").strip()
    if not ua:
        return 0.0, False
    if q["type"] in ("single", "judge"):
        return (1.0 if ua.strip().upper() == ans.upper() else 0.0), False
    if q["type"] == "multiple":
        pick = "".join(sorted(set(re.findall(r"[A-H]", ua.upper()))))
        key = "".join(sorted(set(re.findall(r"[A-H]", ans.upper()))))
        return (1.0 if pick and pick == key else 0.0), False
    if q["type"] == "fill":
        alts = [a for a in re.split(r"[;；|/]", ans) if a.strip()]
        hit = any(norm_text(a) == norm_text(ua) for a in alts)
        return (1.0 if hit else 0.0), (not hit)
    keywords = [k for k in re.split(r"[、,，;；|/]", ans) if k.strip()]
    if not keywords:
        return 0.0, True
    hit = sum(1 for k in keywords if norm_text(k) in norm_text(ua))
    return round(hit / len(keywords), 3), True


def build_suggestions(type_stats, knowledge_stats, overview):
    tips = []
    weak_types = [t for t in type_stats if t["rate"] < 70]
    label = {"single": "单项选择", "multiple": "多项选择", "judge": "判断", "fill": "填空", "short": "简答"}
    if overview.get("attempts", 0) == 0:
        return ["还没有考试记录，先去考试大厅完成一套试卷，系统会据此生成针对性的复习建议。"]
    if overview["avg_score"] >= 85:
        tips.append("整体平均分较高，说明基础比较扎实，可以把重心放在易错的细节题和综合应用题上。")
    elif overview["avg_score"] >= 60:
        tips.append("整体水平刚过及格线，建议先把错题按知识点归类，逐块补齐短板。")
    else:
        tips.append("平均分偏低，建议回归教材和课件，先保证基础概念类题目不失分。")
    if weak_types:
        names = "、".join(label.get(t["type"], t["type"]) for t in weak_types)
        tips.append(f"{names}题得分率偏低，建议按题型做专项训练，每天 20 题并当天订正。")
    if knowledge_stats:
        worst = [k for k in knowledge_stats if k["rate"] < 70][:3]
        if worst:
            names = "、".join(f"{k['knowledge']}（{k['rate']:.0f}%）" for k in worst)
            tips.append(f"薄弱知识点集中在：{names}，建议对照课件重新梳理一遍，再做同类题巩固。")
    tips.append("坚持使用错题本：每周重做一次历史错题，连续两次全对方可从错题本移除。")
    tips.append("考前一周按真实考试时长完整做 2 套模拟卷，训练答题节奏和时间分配。")
    return tips


# ------------------------------------------------------------------ 数据模型
class LoginIn(BaseModel):
    student_no: str
    password: str


class RegisterIn(BaseModel):
    student_no: str
    name: str
    password: str
    major: str | None = None
    class_name: str | None = None


class AnswerIn(BaseModel):
    question_id: int
    answer: str = ""


class GeneratePaperIn(BaseModel):
    course_id: int | None = None
    title: str = "期末模拟卷"
    duration: int = 90
    counts: dict = {}
    save_as_paper: bool = False


class ExportIn(BaseModel):
    attempt_id: int | None = None


# ------------------------------------------------------------------ 认证
@app.post("/api/auth/login")
def login(data: LoginIn):
    user = query_one("SELECT * FROM users WHERE student_no = ?", (data.student_no.strip(),))
    if not user or not verify_password(data.password, user["password_hash"], user["salt"]):
        raise HTTPException(status_code=400, detail="学号或密码不正确")
    token = create_session(user["id"])
    from fastapi.responses import JSONResponse
    resp = JSONResponse({"ok": True, "token": token, "user": _public_user(user)})
    resp.set_cookie("session", token, max_age=7 * 24 * 3600, httponly=True, samesite="lax")
    return resp


@app.post("/api/auth/register")
def register(data: RegisterIn):
    if len(data.password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")
    if len(data.student_no.strip()) < 6:
        raise HTTPException(status_code=400, detail="请输入正确的学号")
    if query_one("SELECT id FROM users WHERE student_no = ?", (data.student_no.strip(),)):
        raise HTTPException(status_code=400, detail="该学号已注册，请直接登录")
    pwd_hash, salt = make_password(data.password)
    uid = execute(
        "INSERT INTO users(student_no,name,password_hash,salt,college,major,class_name) VALUES(?,?,?,?,?,?,?)",
        (data.student_no.strip(), data.name.strip(), pwd_hash, salt,
         "计算机与信息工程学院", data.major, data.class_name),
    )
    token = create_session(uid)
    from fastapi.responses import JSONResponse
    resp = JSONResponse({"ok": True, "token": token, "user": _public_user(query_one("SELECT * FROM users WHERE id=?", (uid,)))})
    resp.set_cookie("session", token, max_age=7 * 24 * 3600, httponly=True, samesite="lax")
    return resp


@app.post("/api/auth/logout")
def logout(session: str = Cookie(default=None), authorization: str = Header(default=None)):
    drop_session(session)
    if authorization and authorization.lower().startswith("bearer "):
        drop_session(authorization[7:].strip())
    from fastapi.responses import JSONResponse
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("session")
    return resp


def _public_user(user):
    return {
        "id": user["id"],
        "student_no": user["student_no"],
        "name": user["name"],
        "college": user["college"],
        "major": user["major"],
        "class_name": user["class_name"],
    }


@app.get("/api/me")
def me(user=Depends(current_user)):
    return _public_user(user)


# ------------------------------------------------------------------ 首页数据
@app.get("/api/dashboard")
def dashboard(user=Depends(current_user)):
    attempts = query_all(
        "SELECT a.*, p.title, p.total_score, c.name AS course FROM attempts a "
        "JOIN papers p ON p.id = a.paper_id LEFT JOIN courses c ON c.id = p.course_id "
        "WHERE a.user_id = ? AND a.status = 'submitted' ORDER BY a.submitted_at DESC",
        (user["id"],),
    )
    scores = [a["score"] for a in attempts]
    imports = query_all("SELECT * FROM imports WHERE user_id = ? ORDER BY id DESC", (user["id"],))
    banks = query_all("SELECT COUNT(*) AS c FROM questions WHERE bank_id IN (SELECT id FROM question_banks WHERE user_id = ? OR user_id IS NULL)", (user["id"],))
    question_count = query_one("SELECT COUNT(*) AS c FROM questions")["c"]
    return {
        "attempts": len(attempts),
        "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
        "best_score": round(max(scores), 1) if scores else 0,
        "pass_count": sum(1 for a in attempts if a["score"] >= a["total_score"] * 0.6),
        "recent": attempts[:5],
        "import_count": len(imports),
        "parsed_questions": sum(i["parsed_count"] or 0 for i in imports),
        "total_questions": question_count,
        "imports": imports[:5],
    }


@app.get("/api/courses")
def courses(user=Depends(current_user)):
    rows = query_all(
        "SELECT c.*, (SELECT COUNT(*) FROM questions q WHERE q.course_id = c.id) AS question_count, "
        "(SELECT COUNT(*) FROM papers p WHERE p.course_id = c.id) AS paper_count FROM courses c ORDER BY c.id"
    )
    return rows


@app.get("/api/papers")
def papers(user=Depends(current_user)):
    rows = query_all(
        "SELECT p.*, c.name AS course, c.teacher, "
        "(SELECT COUNT(*) FROM paper_questions pq WHERE pq.paper_id = p.id) AS question_count "
        "FROM papers p LEFT JOIN courses c ON c.id = p.course_id WHERE p.status = 'published' ORDER BY p.id"
    )
    for row in rows:
        done = query_all(
            "SELECT id, score, submitted_at, status FROM attempts WHERE user_id = ? AND paper_id = ? ORDER BY id DESC",
            (user["id"], row["id"]),
        )
        row["attempts"] = done
        ongoing = next((a for a in done if a["status"] == "ongoing"), None)
        row["ongoing_attempt_id"] = ongoing["id"] if ongoing else None
        submitted = [a for a in done if a["status"] == "submitted"]
        row["best_score"] = max((a["score"] for a in submitted), default=None)
    return rows


# ------------------------------------------------------------------ 考试
def _paper_questions(paper_id):
    return query_all(
        "SELECT q.*, pq.seq AS seq, COALESCE(pq.score, q.score) AS score "
        "FROM paper_questions pq JOIN questions q ON q.id = pq.question_id "
        "WHERE pq.paper_id = ? ORDER BY pq.seq",
        (paper_id,),
    )


@app.post("/api/papers/{paper_id}/start")
def start_paper(paper_id: int, user=Depends(current_user)):
    paper = query_one("SELECT * FROM papers WHERE id = ?", (paper_id,))
    if not paper:
        raise HTTPException(status_code=404, detail="试卷不存在")
    ongoing = query_one(
        "SELECT * FROM attempts WHERE user_id = ? AND paper_id = ? AND status = 'ongoing' ORDER BY id DESC",
        (user["id"], paper_id),
    )
    if ongoing:
        return {"attempt_id": ongoing["id"], "resumed": True}
    submitted = query_one(
        "SELECT id FROM attempts WHERE user_id = ? AND paper_id = ? AND status='submitted'",
        (user["id"], paper_id),
    )
    if submitted:
        raise HTTPException(status_code=400, detail="该试卷已交卷，可在成绩记录中查看")
    attempt_id = execute(
        "INSERT INTO attempts(user_id,paper_id,status,started_at) VALUES(?,?,'ongoing',datetime('now','localtime'))",
        (user["id"], paper_id),
    )
    return {"attempt_id": attempt_id, "resumed": False}


def _remaining_seconds(attempt, paper):
    try:
        started = datetime.strptime(attempt["started_at"], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return paper["duration_min"] * 60
    used = (datetime.now() - started).total_seconds()
    return max(0, int(paper["duration_min"] * 60 - used))


@app.get("/api/attempts/{attempt_id}")
def get_attempt(attempt_id: int, user=Depends(current_user)):
    attempt = query_one("SELECT * FROM attempts WHERE id = ? AND user_id = ?", (attempt_id, user["id"]))
    if not attempt:
        raise HTTPException(status_code=404, detail="考试记录不存在")
    paper = query_one(
        "SELECT p.*, c.name AS course FROM papers p LEFT JOIN courses c ON c.id = p.course_id WHERE p.id = ?",
        (attempt["paper_id"],),
    )
    if attempt["status"] == "ongoing" and _remaining_seconds(attempt, paper) <= 0:
        _submit(attempt, paper)
        attempt = query_one("SELECT * FROM attempts WHERE id = ?", (attempt_id,))
    questions = []
    if attempt["status"] == "ongoing":
        saved = {r["question_id"]: r["user_answer"] for r in query_all(
            "SELECT question_id, user_answer FROM attempt_answers WHERE attempt_id = ?", (attempt_id,))}
        for q in _paper_questions(attempt["paper_id"]):
            questions.append({
                "id": q["id"],
                "seq": q["seq"],
                "type": q["type"],
                "stem": q["stem"],
                "options": json.loads(q["options"]) if q["options"] else [],
                "score": q["score"],
                "saved_answer": saved.get(q["id"], ""),
            })
    return {
        "attempt": {k: attempt[k] for k in ("id", "status", "started_at", "submitted_at", "score", "time_used")},
        "paper": {"id": paper["id"], "title": paper["title"], "course": paper["course"],
                  "course_id": paper["course_id"], "pass_score": paper["pass_score"],
                  "duration_min": paper["duration_min"], "total_score": paper["total_score"]},
        "questions": questions,
        "remaining": _remaining_seconds(attempt, paper) if attempt["status"] == "ongoing" else 0,
    }


@app.post("/api/attempts/{attempt_id}/answer")
def save_answer(attempt_id: int, data: AnswerIn, user=Depends(current_user)):
    attempt = query_one("SELECT * FROM attempts WHERE id = ? AND user_id = ?", (attempt_id, user["id"]))
    if not attempt or attempt["status"] != "ongoing":
        raise HTTPException(status_code=400, detail="考试已结束，无法保存答案")
    execute(
        "INSERT INTO attempt_answers(attempt_id,question_id,user_answer) VALUES(?,?,?) "
        "ON CONFLICT(attempt_id,question_id) DO UPDATE SET user_answer = excluded.user_answer",
        (attempt_id, data.question_id, data.answer),
    )
    return {"ok": True}


def _submit(attempt, paper):
    questions = _paper_questions(attempt["paper_id"])
    saved = {r["question_id"]: r["user_answer"] for r in query_all(
        "SELECT question_id, user_answer FROM attempt_answers WHERE attempt_id = ?", (attempt["id"],))}
    total = 0.0
    for q in questions:
        ua = saved.get(q["id"], "")
        ratio, review = grade_question(q, ua)
        got = round(ratio * float(q["score"]), 2)
        total += got
        execute(
            "INSERT INTO attempt_answers(attempt_id,question_id,user_answer,is_correct,score,need_review) "
            "VALUES(?,?,?,?,?,?) ON CONFLICT(attempt_id,question_id) DO UPDATE SET "
            "user_answer=excluded.user_answer, is_correct=excluded.is_correct, score=excluded.score, "
            "need_review=excluded.need_review",
            (attempt["id"], q["id"], ua, 1 if ratio >= 0.999 else 0, got, 1 if review else 0),
        )
    started = attempt["started_at"]
    try:
        used = int((datetime.now() - datetime.strptime(started, "%Y-%m-%d %H:%M:%S")).total_seconds())
    except Exception:
        used = 0
    execute(
        "UPDATE attempts SET status='submitted', submitted_at=datetime('now','localtime'), "
        "score=?, auto_score=?, time_used=? WHERE id=?",
        (round(total, 2), round(total, 2), max(0, used), attempt["id"]),
    )
    conn = get_conn()
    try:
        planner.update_mastery(conn, attempt["user_id"], attempt["id"])
        conn.commit()
    finally:
        conn.close()
    return round(total, 2)


@app.post("/api/attempts/{attempt_id}/submit")
def submit(attempt_id: int, user=Depends(current_user)):
    attempt = query_one("SELECT * FROM attempts WHERE id = ? AND user_id = ?", (attempt_id, user["id"]))
    if not attempt:
        raise HTTPException(status_code=404, detail="考试记录不存在")
    if attempt["status"] != "ongoing":
        raise HTTPException(status_code=400, detail="该场考试已交卷")
    paper = query_one("SELECT * FROM papers WHERE id = ?", (attempt["paper_id"],))
    score = _submit(attempt, paper)
    return {"ok": True, "score": score}


@app.get("/api/attempts/{attempt_id}/result")
def result(attempt_id: int, user=Depends(current_user)):
    attempt = query_one("SELECT * FROM attempts WHERE id = ? AND user_id = ?", (attempt_id, user["id"]))
    if not attempt:
        raise HTTPException(status_code=404, detail="考试记录不存在")
    if attempt["status"] != "submitted":
        raise HTTPException(status_code=400, detail="尚未交卷")
    paper = query_one(
        "SELECT p.*, c.name AS course FROM papers p LEFT JOIN courses c ON c.id = p.course_id WHERE p.id = ?",
        (attempt["paper_id"],),
    )
    rows = query_all(
        "SELECT q.*, pq.seq, COALESCE(pq.score, q.score) AS full_score, aa.user_answer, aa.is_correct, "
        "aa.score AS got_score, aa.need_review FROM paper_questions pq "
        "JOIN questions q ON q.id = pq.question_id "
        "LEFT JOIN attempt_answers aa ON aa.question_id = q.id AND aa.attempt_id = ? "
        "WHERE pq.paper_id = ? ORDER BY pq.seq",
        (attempt_id, attempt["paper_id"]),
    )
    questions, type_map = [], {}
    for r in rows:
        opts = json.loads(r["options"]) if r["options"] else []
        item = {
            "id": r["id"], "seq": r["seq"], "type": r["type"], "stem": r["stem"], "options": opts,
            "answer": r["answer"], "analysis": r["analysis"], "knowledge": r["knowledge"],
            "user_answer": r["user_answer"] or "", "is_correct": r["is_correct"],
            "got_score": r["got_score"] or 0, "full_score": r["full_score"], "need_review": r["need_review"],
        }
        questions.append(item)
        stat = type_map.setdefault(item["type"], {"type": item["type"], "count": 0, "got": 0.0, "full": 0.0})
        stat["count"] += 1
        stat["got"] += float(item["got_score"])
        stat["full"] += float(item["full_score"])

    type_stats = []
    for stat in type_map.values():
        stat["rate"] = round(stat["got"] / stat["full"] * 100, 1) if stat["full"] else 0
        type_stats.append(stat)
    order = ["single", "multiple", "judge", "fill", "short"]
    type_stats.sort(key=lambda s: order.index(s["type"]) if s["type"] in order else 9)

    knowledge, wrong = {}, []
    for q in questions:
        if q["knowledge"]:
            k = knowledge.setdefault(q["knowledge"], {"knowledge": q["knowledge"], "count": 0, "correct": 0})
            k["count"] += 1
            if float(q["got_score"]) >= float(q["full_score"]) * 0.999:
                k["correct"] += 1
        if float(q["got_score"]) < float(q["full_score"]) * 0.999:
            wrong.append(q)
    knowledge_stats = []
    for k in knowledge.values():
        k["rate"] = round(k["correct"] / k["count"] * 100, 1) if k["count"] else 0
        knowledge_stats.append(k)
    knowledge_stats.sort(key=lambda k: k["rate"])

    overview = {
        "attempts": 1,
        "avg_score": attempt["score"],
        "best_score": attempt["score"],
        "pass_rate": 100 if attempt["score"] >= paper["pass_score"] else 0,
    }
    return {
        "attempt": {k: attempt[k] for k in ("id", "started_at", "submitted_at", "score", "time_used")},
        "paper": {"id": paper["id"], "title": paper["title"], "course": paper["course"],
                  "course_id": paper["course_id"], "total_score": paper["total_score"],
                  "pass_score": paper["pass_score"]},
        "questions": questions,
        "type_stats": type_stats,
        "knowledge_stats": knowledge_stats,
        "wrong_count": len(wrong),
        "suggestions": build_suggestions(type_stats, knowledge_stats, overview),
    }


@app.get("/api/records")
def records(user=Depends(current_user)):
    rows = query_all(
        "SELECT a.id, a.status, a.score, a.started_at, a.submitted_at, a.time_used, "
        "p.title, p.total_score, p.pass_score, c.name AS course FROM attempts a "
        "JOIN papers p ON p.id = a.paper_id LEFT JOIN courses c ON c.id = p.course_id "
        "WHERE a.user_id = ? ORDER BY a.id DESC",
        (user["id"],),
    )
    return rows


# ------------------------------------------------------------------ 题库导入
def _safe_ext(filename: str) -> str:
    return os.path.splitext(filename)[1].lower().lstrip(".")


MIME_EXT = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.ms-excel": "xlsx",
    "application/pdf": "pdf",
    "text/plain": "txt",
    "text/csv": "csv",
    "text/markdown": "md",
}


@app.post("/api/import/upload")
async def upload_import(
    file: UploadFile = File(...),
    course_id: int | None = Form(None),
    bank_name: str | None = Form(None),
    user=Depends(current_user),
):
    filename = file.filename or "未命名文件"
    ext = _safe_ext(filename)
    if ext not in parsers.PARSERS:
        ext = MIME_EXT.get((file.content_type or "").lower(), ext)
    if ext not in parsers.PARSERS:
        raise HTTPException(status_code=400, detail=f"不支持 .{ext} 格式，可用格式：{'、'.join(parsers.SUPPORTED_EXT)}")
    if "." not in filename:
        filename = f"{filename}.{ext}"
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(status_code=400, detail="文件超过 30MB，请拆分后再导入")
    if not data:
        raise HTTPException(status_code=400, detail="文件内容为空")

    digest = hashlib.sha256(data).hexdigest()
    stored_name = f"{datetime.now():%Y%m%d%H%M%S}_{uuid.uuid4().hex[:8]}.{ext}"
    stored_path = os.path.join(UPLOAD_DIR, stored_name)
    with open(stored_path, "wb") as f:
        f.write(data)

    if course_id:
        course = query_one("SELECT * FROM courses WHERE id = ?", (course_id,))
    else:
        course = None
        for c in query_all("SELECT * FROM courses"):
            if c["name"] and (c["name"] in filename or c["name"].replace("（", "(") in filename):
                course = c
                break
        if not course:
            name = "通识题库"
            course = query_one("SELECT * FROM courses WHERE name = ?", (name,))
            if not course:
                cid = execute("INSERT INTO courses(name,code,teacher,credit) VALUES(?,?,?,?)",
                              (name, "GEN001", "—", 2))
                course = query_one("SELECT * FROM courses WHERE id = ?", (cid,))

    import_id = execute(
        "INSERT INTO imports(user_id,filename,stored_name,file_path,file_type,size_bytes,sha256,status,created_at) "
        "VALUES(?,?,?,?,?,?,?,?,datetime('now','localtime'))",
        (user["id"], filename, stored_name, stored_path, ext, len(data), digest, "parsing"),
    )

    try:
        questions = parsers.parse_file(stored_path, ext)
    except Exception as exc:  # noqa: BLE001
        execute("UPDATE imports SET status='failed', message=? WHERE id=?", (f"解析失败：{exc}", import_id))
        return {"ok": False, "import_id": import_id, "parsed": 0,
                "message": f"文件已留存，但解析失败：{exc}"}

    if not questions:
        execute(
            "UPDATE imports SET status='empty', message=?, file_path=? WHERE id=?",
            ("未识别到题目，请检查格式（题号、选项、答案是否齐全）", stored_path, import_id),
        )
        return {"ok": False, "import_id": import_id, "parsed": 0,
                "message": "文件已留存，但没有识别到题目。请参考 README 中的题库格式示例。"}

    bank_id = execute(
        "INSERT INTO question_banks(user_id,course_id,name,source_import_id,description) VALUES(?,?,?,?,?)",
        (user["id"], course["id"], bank_name or f"{filename} 导入题库", import_id, f"来源文件：{filename}"),
    )
    conn = get_conn()
    for q in questions:
        conn.execute(
            "INSERT INTO questions(bank_id,course_id,type,stem,options,answer,analysis,score,difficulty,knowledge) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (bank_id, course["id"], q["type"], q["stem"], q["options"], q["answer"],
             q["analysis"], q["score"], q["difficulty"], q["knowledge"]),
        )
    conn.commit()
    conn.close()
    execute(
        "UPDATE imports SET status='success', parsed_count=?, bank_id=?, message=? WHERE id=?",
        (len(questions), bank_id, f"归入课程：{course['name']}", import_id),
    )
    return {"ok": True, "import_id": import_id, "parsed": len(questions), "bank_id": bank_id,
            "course": course["name"]}


@app.get("/api/import/records")
def import_records(user=Depends(current_user)):
    rows = query_all(
        "SELECT i.*, c.name AS course, b.name AS bank_name FROM imports i "
        "LEFT JOIN question_banks b ON b.id = i.bank_id "
        "LEFT JOIN courses c ON c.id = b.course_id WHERE i.user_id = ? ORDER BY i.id DESC",
        (user["id"],),
    )
    for r in rows:
        r.pop("file_path", None)
    return rows


@app.get("/api/import/{import_id}/download")
def download_import(import_id: int, user=Depends(current_user)):
    row = query_one("SELECT * FROM imports WHERE id = ? AND user_id = ?", (import_id, user["id"]))
    if not row or not os.path.exists(row["file_path"]):
        raise HTTPException(status_code=404, detail="原始文件不存在")
    return FileResponse(row["file_path"], filename=row["filename"])


@app.get("/api/import/{import_id}/questions")
def import_questions(import_id: int, user=Depends(current_user)):
    row = query_one("SELECT * FROM imports WHERE id = ? AND user_id = ?", (import_id, user["id"]))
    if not row:
        raise HTTPException(status_code=404, detail="导入记录不存在")
    rows = query_all("SELECT * FROM questions WHERE bank_id = ? LIMIT 200", (row["bank_id"],))
    for r in rows:
        r["options"] = json.loads(r["options"]) if r["options"] else []
    return rows


@app.get("/api/banks")
def banks(user=Depends(current_user)):
    rows = query_all(
        "SELECT b.*, c.name AS course, (SELECT COUNT(*) FROM questions q WHERE q.bank_id = b.id) AS count "
        "FROM question_banks b LEFT JOIN courses c ON c.id = b.course_id "
        "WHERE b.user_id = ? OR b.user_id IS NULL ORDER BY b.id DESC",
        (user["id"],),
    )
    return rows


# ------------------------------------------------------------------ 智能生成
def _collect_questions(course_id, counts):
    pool = query_all(
        "SELECT * FROM questions WHERE course_id = ? OR ? IS NULL", (course_id, course_id)
    )
    picked = []
    for qtype, num in counts.items():
        if not num:
            continue
        candidates = [q for q in pool if q["type"] == qtype]
        random.shuffle(candidates)
        picked.extend(candidates[: int(num)])
    order = ["single", "multiple", "judge", "fill", "short"]
    picked.sort(key=lambda q: order.index(q["type"]) if q["type"] in order else 9)
    return picked


@app.post("/api/generate/paper")
def generate_paper(data: GeneratePaperIn, user=Depends(current_user)):
    course = query_one("SELECT * FROM courses WHERE id = ?", (data.course_id,)) if data.course_id else {
        "id": None, "name": "综合"}
    counts = {k: int(v) for k, v in data.counts.items() if int(v or 0) > 0}
    if not counts:
        raise HTTPException(status_code=400, detail="请至少选择一种题型的题量")
    picked = _collect_questions(data.course_id, counts)
    if not picked:
        raise HTTPException(status_code=400, detail="题库中没有符合条件的题目，先导入题库或调整组卷条件")

    total_questions = len(picked)
    full = 100.0
    for q in picked:
        q["options"] = json.loads(q["options"]) if q["options"] else []
        q["score"] = round(full / total_questions, 1)

    filename = f"{course['name']}_{data.title}_{datetime.now():%Y%m%d%H%M%S}.docx".replace(" ", "")
    out_path = os.path.join(EXPORT_DIR, filename)
    exporters.export_paper_docx(out_path, {"title": data.title, "duration_min": data.duration,
                                           "total_score": 100}, course, picked, include_answer=True)
    export_id = execute(
        "INSERT INTO exports(user_id,kind,filename,file_path) VALUES(?,?,?,?)",
        (user["id"], "智能组卷", filename, out_path),
    )
    paper_id = None
    if data.save_as_paper:
        paper_id = execute(
            "INSERT INTO papers(course_id,title,description,duration_min,total_score,pass_score,status) "
            "VALUES(?,?,?,?,?,?,?)",
            (data.course_id, f"{course['name']} {data.title}（智能组卷）",
             "由平台按题库自动抽取题目生成", data.duration, 100, 60, "published"),
        )
        for seq, q in enumerate(picked, start=1):
            execute("INSERT INTO paper_questions(paper_id,question_id,seq,score) VALUES(?,?,?,?)",
                    (paper_id, q["id"], seq, q["score"]))
    return {"ok": True, "export_id": export_id, "filename": filename, "count": total_questions,
            "paper_id": paper_id, "questions": [
                {"seq": i, "type": q["type"], "stem": q["stem"], "score": q["score"]}
                for i, q in enumerate(picked, start=1)
            ]}


@app.post("/api/generate/report")
def generate_report(data: ExportIn, user=Depends(current_user)):
    if data.attempt_id:
        attempt = query_one("SELECT * FROM attempts WHERE id = ? AND user_id = ?", (data.attempt_id, user["id"]))
        if not attempt:
            raise HTTPException(status_code=404, detail="考试记录不存在")
        res = result(data.attempt_id, user)
        overview = {"attempts": 1, "avg_score": res["attempt"]["score"], "best_score": res["attempt"]["score"],
                    "pass_rate": 100 if res["attempt"]["score"] >= res["paper"]["pass_score"] else 0}
        wrong_items = [q for q in res["questions"]
                       if float(q["got_score"]) < float(q["full_score"]) * 0.999]
        suggestions = res["suggestions"]
        type_stats = res["type_stats"]
        knowledge_stats = res["knowledge_stats"]
        title = f"{res['paper']['title']}"
    else:
        attempts = query_all(
            "SELECT a.*, p.title, p.total_score, p.pass_score, c.name AS course FROM attempts a "
            "JOIN papers p ON p.id = a.paper_id LEFT JOIN courses c ON c.id = p.course_id "
            "WHERE a.user_id = ? AND a.status='submitted' ORDER BY a.id DESC", (user["id"],))
        if not attempts:
            raise HTTPException(status_code=400, detail="还没有已完成的考试，无法生成报告")
        scores = [a["score"] for a in attempts]
        overview = {"attempts": len(attempts), "avg_score": round(sum(scores) / len(scores), 1),
                    "best_score": max(scores),
                    "pass_rate": 100 * sum(1 for a in attempts if a["score"] >= a["pass_score"]) / len(attempts)}
        rows = query_all(
            "SELECT q.*, aa.user_answer, aa.score AS got_score, pq.score AS full_score FROM attempt_answers aa "
            "JOIN questions q ON q.id = aa.question_id JOIN paper_questions pq ON pq.question_id = q.id AND pq.paper_id = "
            "(SELECT paper_id FROM attempts WHERE id = aa.attempt_id) WHERE aa.attempt_id IN "
            "(SELECT id FROM attempts WHERE user_id = ?) AND aa.score < pq.score * 0.999 ORDER BY aa.id DESC LIMIT 30",
            (user["id"],))
        wrong_items = []
        for r in rows:
            wrong_items.append({
                "stem": r["stem"], "options": json.loads(r["options"]) if r["options"] else [],
                "user_answer": r["user_answer"], "answer": r["answer"], "analysis": r["analysis"],
            })
        type_stats = _aggregate_type_stats(user["id"])
        knowledge_stats = _aggregate_knowledge_stats(user["id"])
        suggestions = build_suggestions(type_stats, knowledge_stats, overview)
        title = "全部考试"

    safe_title = re.sub(r"[\\/:*?\"<>|]", "", f"{user['name']}_{title}_学情分析报告")
    filename = f"{safe_title}_{datetime.now():%Y%m%d%H%M%S}.docx"
    out_path = os.path.join(EXPORT_DIR, filename)
    exporters.export_report_docx(out_path, user, overview, type_stats, knowledge_stats, wrong_items, suggestions)
    export_id = execute("INSERT INTO exports(user_id,kind,filename,file_path) VALUES(?,?,?,?)",
                        (user["id"], "学情分析报告", filename, out_path))
    return {"ok": True, "export_id": export_id, "filename": filename}


def _aggregate_type_stats(user_id):
    rows = query_all(
        "SELECT q.type, COUNT(*) AS count, SUM(aa.score) AS got, SUM(pq.score) AS full "
        "FROM attempt_answers aa JOIN questions q ON q.id = aa.question_id "
        "JOIN attempts a ON a.id = aa.attempt_id "
        "JOIN paper_questions pq ON pq.question_id = q.id AND pq.paper_id = a.paper_id "
        "WHERE a.user_id = ? AND a.status='submitted' GROUP BY q.type", (user_id,))
    stats = []
    for r in rows:
        full = float(r["full"] or 0)
        got = float(r["got"] or 0)
        stats.append({"type": r["type"], "count": r["count"], "got": got, "full": full,
                      "rate": round(got / full * 100, 1) if full else 0})
    order = ["single", "multiple", "judge", "fill", "short"]
    stats.sort(key=lambda s: order.index(s["type"]) if s["type"] in order else 9)
    return stats


def _aggregate_knowledge_stats(user_id):
    rows = query_all(
        "SELECT q.knowledge, COUNT(*) AS count, SUM(CASE WHEN aa.score >= pq.score * 0.999 THEN 1 ELSE 0 END) AS correct "
        "FROM attempt_answers aa JOIN questions q ON q.id = aa.question_id "
        "JOIN attempts a ON a.id = aa.attempt_id "
        "JOIN paper_questions pq ON pq.question_id = q.id AND pq.paper_id = a.paper_id "
        "WHERE a.user_id = ? AND a.status='submitted' AND q.knowledge IS NOT NULL AND q.knowledge <> '' "
        "GROUP BY q.knowledge", (user_id,))
    stats = []
    for r in rows:
        stats.append({"knowledge": r["knowledge"], "count": r["count"], "correct": r["correct"],
                      "rate": round(r["correct"] / r["count"] * 100, 1) if r["count"] else 0})
    stats.sort(key=lambda s: s["rate"])
    return stats


@app.post("/api/generate/stats")
def generate_stats(user=Depends(current_user)):
    rows = query_all(
        "SELECT a.id, a.score, a.submitted_at, a.time_used, p.title, p.total_score, p.pass_score, "
        "c.name AS course FROM attempts a JOIN papers p ON p.id = a.paper_id "
        "LEFT JOIN courses c ON c.id = p.course_id WHERE a.user_id = ? AND a.status='submitted' ORDER BY a.id",
        (user["id"],))
    if not rows:
        raise HTTPException(status_code=400, detail="还没有已完成的考试")
    data_rows = []
    for r in rows:
        data_rows.append({
            "title": r["title"], "course": r["course"] or "", "submitted_at": r["submitted_at"] or "",
            "minutes": round((r["time_used"] or 0) / 60), "score": r["score"],
            "total": r["total_score"], "pass": r["pass_score"],
        })
    filename = f"{user['name']}_成绩分析_{datetime.now():%Y%m%d%H%M%S}.xlsx"
    out_path = os.path.join(EXPORT_DIR, filename)
    exporters.export_stats_xlsx(out_path, user, data_rows, _aggregate_type_stats(user["id"]),
                                _aggregate_knowledge_stats(user["id"]))
    export_id = execute("INSERT INTO exports(user_id,kind,filename,file_path) VALUES(?,?,?,?)",
                        (user["id"], "成绩分析表", filename, out_path))
    return {"ok": True, "export_id": export_id, "filename": filename}


@app.get("/api/exports")
def export_list(user=Depends(current_user)):
    rows = query_all("SELECT id, kind, filename, created_at FROM exports WHERE user_id = ? ORDER BY id DESC LIMIT 50",
                     (user["id"],))
    return rows


@app.get("/api/download/{export_id}")
def download_export(export_id: int, user=Depends(current_user)):
    row = query_one("SELECT * FROM exports WHERE id = ? AND user_id = ?", (export_id, user["id"]))
    if not row or not os.path.exists(row["file_path"]):
        raise HTTPException(status_code=404, detail="文件不存在或已过期")
    return FileResponse(row["file_path"], filename=row["filename"])


# ------------------------------------------------------------------ 本校化复习
def _mastery_map(user_id, course_id=None):
    sql = ("SELECT k.name, s.mastery, s.attempts, s.correct FROM user_kp_stats s "
           "JOIN knowledge_points k ON k.id = s.kp_id WHERE s.user_id = ?")
    args = [user_id]
    if course_id:
        sql += " AND k.course_id = ?"
        args.append(course_id)
    out = {}
    for r in query_all(sql, tuple(args)):
        out[r["name"]] = r
    return out


@app.get("/api/schools")
def schools(user=Depends(current_user)):
    return query_all("SELECT * FROM schools ORDER BY id")


@app.get("/api/home")
def home(user=Depends(current_user)):
    """首页聚合：学校、今日任务、课程掌握度、错题数。"""
    school = query_one("SELECT * FROM schools ORDER BY id LIMIT 1")
    plan = query_one(
        "SELECT p.*, c.name AS course FROM study_plans p LEFT JOIN courses c ON c.id = p.course_id "
        "WHERE p.user_id = ? AND p.status = 'active' ORDER BY p.id DESC LIMIT 1", (user["id"],))
    today = []
    if plan:
        day = planner.today_index(plan)
        plan["today_index"] = day
        today = [
            dict(r, done=bool(r["done"]))
            for r in query_all(
                "SELECT * FROM plan_tasks WHERE plan_id = ? AND day_index = ? ORDER BY id",
                (plan["id"], day))
        ]
    courses_rows = query_all(
        "SELECT c.*, "
        "(SELECT COUNT(*) FROM knowledge_points k WHERE k.course_id = c.id) AS kp_count, "
        "(SELECT COUNT(*) FROM materials m WHERE m.course_id = c.id) AS material_count, "
        "(SELECT COUNT(*) FROM user_kp_stats s JOIN knowledge_points k ON k.id = s.kp_id "
        " WHERE k.course_id = c.id AND s.user_id = ?) AS practiced_count, "
        "(SELECT ROUND(AVG(s.mastery), 1) FROM user_kp_stats s JOIN knowledge_points k ON k.id = s.kp_id "
        " WHERE k.course_id = c.id AND s.user_id = ?) AS mastery "
        "FROM courses c ORDER BY c.id", (user["id"], user["id"]))
    for c in courses_rows:
        c["mastery"] = c["mastery"] or 0
    mistakes = query_one(
        "SELECT COUNT(*) AS c FROM user_question_stats WHERE user_id = ? AND wrong > 0 AND mastered = 0",
        (user["id"],))["c"]
    return {
        "school": school,
        "plan": plan,
        "today_tasks": today,
        "courses": courses_rows,
        "mistake_count": mistakes,
    }


@app.get("/api/courses/{course_id}")
def course_detail(course_id: int, user=Depends(current_user)):
    course = query_one("SELECT * FROM courses WHERE id = ?", (course_id,))
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    materials = query_all(
        "SELECT id, filename, file_type, chars, knowledge_count, question_count, created_at, status "
        "FROM materials WHERE course_id = ? ORDER BY id DESC", (course_id,))
    mastery = _mastery_map(user["id"], course_id)
    kps = query_all(
        "SELECT * FROM knowledge_points WHERE course_id = ? ORDER BY chapter, importance DESC, id",
        (course_id,))
    chapters, order = [], []
    for kp in kps:
        st = mastery.get(kp["name"])
        item = {
            "id": kp["id"], "name": kp["name"], "summary": kp["summary"],
            "importance": kp["importance"], "chapter": kp["chapter"],
            "mastery": st["mastery"] if st else None,
            "attempts": st["attempts"] if st else 0,
        }
        if kp["chapter"] not in order:
            order.append(kp["chapter"])
            chapters.append({"chapter": kp["chapter"], "items": []})
        chapters[order.index(kp["chapter"])]["items"].append(item)
    practiced = [v for v in mastery.values()]
    stats = {
        "kp_total": len(kps),
        "practiced": len(practiced),
        "mastery": round(sum(v["mastery"] for v in practiced) / len(practiced), 1) if practiced else 0,
        "question_count": query_one("SELECT COUNT(*) AS c FROM questions WHERE course_id = ?", (course_id,))["c"],
    }
    return {"course": course, "materials": materials, "chapters": chapters, "stats": stats,
            "plans": query_all("SELECT * FROM study_plans WHERE user_id = ? AND course_id = ? "
                               "ORDER BY id DESC", (user["id"], course_id))}


@app.post("/api/materials/upload")
async def upload_material(course_id: int = Form(...), file: UploadFile = File(...),
                          user=Depends(current_user)):
    """上传教材/PPT/讲义/真题原文，抽取知识点并自动出题。"""
    if not query_one("SELECT id FROM courses WHERE id = ?", (course_id,)):
        raise HTTPException(status_code=404, detail="课程不存在")
    filename = file.filename or "未命名文件"
    ext = _safe_ext(filename)
    if ext not in ("txt", "md", "docx", "pptx", "pdf", "xlsx", "csv"):
        raise HTTPException(status_code=400, detail="仅支持 txt / md / docx / pptx / pdf / xlsx / csv")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(status_code=400, detail="文件不能超过 30MB")
    if not raw:
        raise HTTPException(status_code=400, detail="文件为空")

    digest = hashlib.sha256(raw).hexdigest()
    stored = f"{digest[:16]}_{uuid.uuid4().hex[:6]}.{ext}"
    path = os.path.join(MATERIAL_DIR, stored)
    with open(path, "wb") as f:
        f.write(raw)

    try:
        text = parsers.extract_text(path, ext)
    except Exception as exc:
        text = ""
        err = str(exc)
    else:
        err = ""
    if not text.strip():
        status = "failed"
    else:
        status = "parsed"

    mid = execute(
        "INSERT INTO materials(user_id,course_id,filename,stored_name,file_path,file_type,size_bytes,"
        "chars,status,message) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (user["id"], course_id, filename, stored, path, ext, len(raw), len(text), status, err),
    )
    kp_n = q_n = 0
    if status == "parsed":
        conn = get_conn()
        try:
            kp_n, q_n = knowledge.build_course_knowledge(conn, course_id, mid, text)
            conn.commit()
        finally:
            conn.close()
        execute("UPDATE materials SET knowledge_count = ?, question_count = ? WHERE id = ?",
                (kp_n, q_n, mid))
    return {
        "ok": status == "parsed", "material_id": mid, "status": status,
        "chars": len(text), "knowledge_count": kp_n, "question_count": q_n, "error": err,
    }


@app.get("/api/materials")
def material_list(user=Depends(current_user)):
    return query_all(
        "SELECT m.*, c.name AS course FROM materials m LEFT JOIN courses c ON c.id = m.course_id "
        "WHERE m.user_id = ? ORDER BY m.id DESC", (user["id"],))


@app.delete("/api/materials/{material_id}")
def delete_material(material_id: int, user=Depends(current_user)):
    row = query_one("SELECT * FROM materials WHERE id = ? AND user_id = ?", (material_id, user["id"]))
    if not row:
        raise HTTPException(status_code=404, detail="资料不存在")
    execute("DELETE FROM materials WHERE id = ?", (material_id,))
    return {"ok": True}


@app.post("/api/plan/generate")
def make_plan(data: dict, user=Depends(current_user)):
    course_id = int(data.get("course_id") or 0)
    exam_date = (data.get("exam_date") or "").strip()
    minutes = int(data.get("daily_minutes") or 60)
    if not query_one("SELECT id FROM courses WHERE id = ?", (course_id,)):
        raise HTTPException(status_code=404, detail="课程不存在")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", exam_date):
        raise HTTPException(status_code=400, detail="考试日期格式应为 2026-12-25")
    conn = get_conn()
    try:
        execute("UPDATE study_plans SET status='archived' WHERE user_id = ? AND course_id = ? "
                "AND status='active'", (user["id"], course_id))
        plan_id = planner.generate_plan(conn, user["id"], course_id, exam_date, minutes)
        conn.commit()
    finally:
        conn.close()
    if not plan_id:
        raise HTTPException(status_code=400, detail="该课程还没有知识点，请先上传讲义或教材")
    return {"ok": True, "plan_id": plan_id}


@app.get("/api/plans")
def plan_list(user=Depends(current_user)):
    rows = query_all(
        "SELECT p.*, c.name AS course FROM study_plans p LEFT JOIN courses c ON c.id = p.course_id "
        "WHERE p.user_id = ? ORDER BY p.id DESC", (user["id"],))
    for r in rows:
        r["today_index"] = planner.today_index(r)
        r["done_count"] = query_one("SELECT COUNT(*) AS c FROM plan_tasks WHERE plan_id = ? AND done = 1",
                                    (r["id"],))["c"]
        r["task_count"] = query_one("SELECT COUNT(*) AS c FROM plan_tasks WHERE plan_id = ?",
                                    (r["id"],))["c"]
    return rows


@app.get("/api/plans/{plan_id}")
def plan_detail(plan_id: int, user=Depends(current_user)):
    plan = query_one(
        "SELECT p.*, c.name AS course FROM study_plans p LEFT JOIN courses c ON c.id = p.course_id "
        "WHERE p.id = ? AND p.user_id = ?", (plan_id, user["id"]))
    if not plan:
        raise HTTPException(status_code=404, detail="计划不存在")
    plan["today_index"] = planner.today_index(plan)
    tasks = query_all("SELECT * FROM plan_tasks WHERE plan_id = ? ORDER BY day_index, id", (plan_id,))
    days, order = [], []
    for t in tasks:
        if t["day_index"] not in order:
            order.append(t["day_index"])
            days.append({"day_index": t["day_index"], "tasks": []})
        days[order.index(t["day_index"])]["tasks"].append(t)
    return {"plan": plan, "days": days}


@app.post("/api/plan-tasks/{task_id}/toggle")
def toggle_task(task_id: int, user=Depends(current_user)):
    row = query_one(
        "SELECT t.* FROM plan_tasks t JOIN study_plans p ON p.id = t.plan_id "
        "WHERE t.id = ? AND p.user_id = ?", (task_id, user["id"]))
    if not row:
        raise HTTPException(status_code=404, detail="任务不存在")
    execute("UPDATE plan_tasks SET done = ? WHERE id = ?", (0 if row["done"] else 1, task_id))
    return {"ok": True, "done": not row["done"]}


@app.post("/api/practice/start")
def start_practice(data: dict, user=Depends(current_user)):
    """按课程或单个知识点即时组一套专项练习，复用考试机制。"""
    course_id = int(data.get("course_id") or 0)
    kp_id = int(data.get("kp_id") or 0) or None
    count = max(3, min(int(data.get("count") or 10), 40))
    kp = None
    if kp_id:
        kp = query_one("SELECT * FROM knowledge_points WHERE id = ?", (kp_id,))
        if not kp:
            raise HTTPException(status_code=404, detail="知识点不存在")
        course_id = kp["course_id"]

    sql = "SELECT * FROM questions WHERE course_id = ?"
    args = [course_id]
    if kp_id:
        sql += " AND knowledge_id = ?"
        args.append(kp_id)
    sql += " ORDER BY RANDOM() LIMIT ?"
    args.append(count)
    qs = query_all(sql, tuple(args))
    if not qs:
        raise HTTPException(status_code=400, detail="该范围下还没有题目")

    title = f"专项练习 · {kp['name']}" if kp else "随机组卷练习"
    total = sum(float(q["score"]) for q in qs)
    paper_id = execute(
        "INSERT INTO papers(course_id,title,description,duration_min,total_score,pass_score,status,kind) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (course_id, title, "系统按知识点自动组卷", max(10, len(qs) * 2), total, 0, "hidden", "practice"),
    )
    for seq, q in enumerate(qs, start=1):
        execute("INSERT INTO paper_questions(paper_id,question_id,seq,score) VALUES(?,?,?,?)",
                (paper_id, q["id"], seq, q["score"]))
    attempt_id = execute(
        "INSERT INTO attempts(user_id,paper_id,status,started_at) VALUES(?,?,?,datetime('now','localtime'))",
        (user["id"], paper_id, "ongoing"),
    )
    return {"ok": True, "paper_id": paper_id, "attempt_id": attempt_id, "question_count": len(qs)}


@app.get("/api/mistakes")
def mistakes(course_id: int = 0, user=Depends(current_user)):
    sql = ("SELECT s.question_id, s.attempts, s.correct, s.wrong, s.mastered, s.last_at, "
           "q.type, q.stem, q.options, q.answer, q.analysis, q.course_id, q.knowledge, "
           "c.name AS course FROM user_question_stats s "
           "JOIN questions q ON q.id = s.question_id LEFT JOIN courses c ON c.id = q.course_id "
           "WHERE s.user_id = ? AND s.wrong > 0")
    args = [user["id"]]
    if course_id:
        sql += " AND q.course_id = ?"
        args.append(course_id)
    sql += " ORDER BY s.mastered, s.last_at DESC"
    rows = query_all(sql, tuple(args))
    for r in rows:
        r["options"] = json.loads(r["options"]) if r["options"] else []
    return rows


@app.post("/api/mistakes/{question_id}/master")
def master_mistake(question_id: int, user=Depends(current_user)):
    row = query_one("SELECT * FROM user_question_stats WHERE user_id = ? AND question_id = ?",
                    (user["id"], question_id))
    if not row:
        raise HTTPException(status_code=404, detail="记录不存在")
    execute("UPDATE user_question_stats SET mastered = ? WHERE user_id = ? AND question_id = ?",
            (0 if row["mastered"] else 1, user["id"], question_id))
    return {"ok": True, "mastered": not row["mastered"]}


@app.post("/api/export/outline")
def export_outline(data: dict, user=Depends(current_user)):
    course_id = int(data.get("course_id") or 0)
    course = query_one("SELECT * FROM courses WHERE id = ?", (course_id,))
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    detail = course_detail(course_id, user)
    if not detail["chapters"]:
        raise HTTPException(status_code=400, detail="该课程还没有知识点，请先上传资料")
    mastery = {k: v["mastery"] for k, v in _mastery_map(user["id"], course_id).items()}
    filename = f"{user['name']}_{course['name']}_复习提纲_{datetime.now():%Y%m%d_%H%M%S}.docx"
    out_path = os.path.join(EXPORT_DIR, filename)
    exporters.export_outline_docx(out_path, course, detail["chapters"], mastery, detail["stats"])
    export_id = execute(
        "INSERT INTO exports(user_id,kind,filename,file_path) VALUES(?,?,?,?)",
        (user["id"], "复习提纲", filename, out_path))
    return {"ok": True, "export_id": export_id, "filename": filename}


@app.post("/api/export/mistakes")
def export_mistakes(course_id: int = 0, user=Depends(current_user)):
    items = mistakes(course_id, user)
    scope = "全部课程"
    if course_id:
        c = query_one("SELECT name FROM courses WHERE id = ?", (course_id,))
        scope = c["name"] if c else scope
    for it in items:
        it["wrong_count"] = it["wrong"]
        last = query_one(
            "SELECT user_answer FROM attempt_answers aa JOIN attempts a ON a.id = aa.attempt_id "
            "WHERE a.user_id = ? AND aa.question_id = ? ORDER BY aa.id DESC LIMIT 1",
            (user["id"], it["question_id"]))
        it["my_answer"] = last["user_answer"] if last else ""
    filename = f"{user['name']}_错题本_{datetime.now():%Y%m%d_%H%M%S}.docx"
    out_path = os.path.join(EXPORT_DIR, filename)
    exporters.export_mistakes_docx(out_path, user, items, scope)
    export_id = execute(
        "INSERT INTO exports(user_id,kind,filename,file_path) VALUES(?,?,?,?)",
        (user["id"], "错题本", filename, out_path))
    return {"ok": True, "export_id": export_id, "filename": filename}


# ------------------------------------------------------------------ 静态页面
@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/health")
def health():
    return {"ok": True, "time": datetime.now().isoformat(), "db": DB_PATH}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")