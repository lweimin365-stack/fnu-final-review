"""复习计划生成与掌握度更新。"""
import math
from datetime import datetime, timedelta


def generate_plan(conn, user_id, course_id, exam_date, daily_minutes=60, days=None):
    kps = [dict(r) for r in conn.execute(
        "SELECT id, name, summary, chapter FROM knowledge_points WHERE course_id = ? "
        "ORDER BY chapter, id", (course_id,)).fetchall()]
    if not kps:
        return None

    if not days:
        try:
            target = datetime.strptime(exam_date, "%Y-%m-%d")
            days = (target - datetime.now()).days
        except Exception:
            days = 14
    days = max(2, min(int(days or 14), 60))

    plan_id = conn.execute(
        "INSERT INTO study_plans(user_id,course_id,exam_date,days,daily_minutes,status) VALUES(?,?,?,?,?,?)",
        (user_id, course_id, exam_date, days, daily_minutes, "active"),
    ).lastrowid

    study_days = max(1, min(days - 1, len(kps)))
    per_day = max(1, math.ceil(len(kps) / study_days))
    qcount = max(6, min(24, int(daily_minutes / 3)))

    day = 0
    for d in range(study_days):
        chunk = kps[d * per_day:(d + 1) * per_day]
        if not chunk:
            continue
        day = d + 1
        for kp in chunk:
            conn.execute(
                "INSERT INTO plan_tasks(plan_id,day_index,kind,title,detail,kp_id,question_count) "
                "VALUES(?,?,?,?,?,?,?)",
                (plan_id, day, "study", f"精读：{kp['name']}",
                 kp["summary"] or "对照课件理解该知识点的定义与适用场景", kp["id"], 0),
            )
        conn.execute(
            "INSERT INTO plan_tasks(plan_id,day_index,kind,title,detail,kp_id,question_count) "
            "VALUES(?,?,?,?,?,?,?)",
            (plan_id, day, "practice", f"{len(chunk)} 个知识点专项练习",
             f"系统会从这些知识点下自动抽题，约 {qcount} 题", chunk[0]["id"], qcount),
        )

    last_day = (day or study_days) + 1
    conn.execute(
        "INSERT INTO plan_tasks(plan_id,day_index,kind,title,detail,kp_id,question_count) "
        "VALUES(?,?,?,?,?,?,?)",
        (plan_id, last_day, "mock", "整套模拟考", "按真实考试时长完成一套试卷，训练节奏", None, 0),
    )
    conn.execute(
        "INSERT INTO plan_tasks(plan_id,day_index,kind,title,detail,kp_id,question_count) "
        "VALUES(?,?,?,?,?,?,?)",
        (plan_id, last_day, "review", "错题重做", "把所有错题再过一遍，连续两次做对方可标记掌握", None, 0),
    )
    conn.execute("UPDATE study_plans SET days = ? WHERE id = ?", (last_day, plan_id))
    return plan_id


def today_index(plan):
    """按开始日期推算今天是计划第几天（未记录开始日期时按创建日期）。"""
    try:
        start = datetime.strptime(plan.get("created_at") or "", "%Y-%m-%d %H:%M:%S")
    except Exception:
        return 1
    diff = (datetime.now() - start).days + 1
    return max(1, min(diff, plan.get("days") or 1))


def update_mastery(conn, user_id, attempt_id):
    """交卷后更新知识点掌握度与题目对错统计。"""
    rows = conn.execute(
        "SELECT q.id AS qid, q.knowledge_id, aa.is_correct, aa.score, pq.score AS full "
        "FROM attempt_answers aa JOIN questions q ON q.id = aa.question_id "
        "JOIN attempts a ON a.id = aa.attempt_id "
        "JOIN paper_questions pq ON pq.question_id = q.id AND pq.paper_id = a.paper_id "
        "WHERE aa.attempt_id = ?", (attempt_id,)).fetchall()

    for r in rows:
        correct = 1 if (r["score"] or 0) >= (r["full"] or 0) * 0.999 else 0
        conn.execute(
            "INSERT INTO user_question_stats(user_id,question_id,attempts,correct,wrong,last_at) "
            "VALUES(?,?,1,?,?,datetime('now','localtime')) "
            "ON CONFLICT(user_id,question_id) DO UPDATE SET attempts = attempts + 1, "
            "correct = correct + excluded.correct, wrong = wrong + excluded.wrong, "
            "last_at = datetime('now','localtime')",
            (user_id, r["qid"], correct, 1 - correct),
        )
        if not r["knowledge_id"]:
            continue
        conn.execute(
            "INSERT INTO user_kp_stats(user_id,kp_id,attempts,correct,mastery,updated_at) "
            "VALUES(?,?,1,?,?,datetime('now','localtime')) "
            "ON CONFLICT(user_id,kp_id) DO UPDATE SET attempts = attempts + 1, "
            "correct = correct + excluded.correct, updated_at = datetime('now','localtime')",
            (user_id, r["knowledge_id"], correct, 100 if correct else 0),
        )
        conn.execute(
            "UPDATE user_kp_stats SET mastery = ROUND(correct * 100.0 / attempts, 1) "
            "WHERE user_id = ? AND kp_id = ?", (user_id, r["knowledge_id"]),
        )