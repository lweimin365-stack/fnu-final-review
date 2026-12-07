"""知识点抽取与 AI 出题引擎。

从课件 / 教材 / 讲义原文中抽取“术语—定义”对，形成课程知识点；
再围绕每个知识点自动生成填空、判断、单选三类题目，实现“上传资料 → 生成题库”。

说明：本引擎是本地规则 + 语义模板实现，不依赖外部大模型，离线可用；
若后续接入 LLM，只需替换 extract_definitions / questions_for_kp 两个函数即可。
"""
import hashlib
import json
import random
import re

CHAPTER_RE = re.compile(r"^\s*(第\s*[一二三四五六七八九十百零\d]+\s*[章节讲篇部]|\d+(?:\.\d+){0,3}\s*[、.．]?\s*\S)")
PAGE_RE = re.compile(r"^【第(\d+)页】$")
SENT_SPLIT = re.compile(r"[。！？!?；;\n]")

BAD_TERM_WORDS = ("这", "那", "它", "其", "此", "该", "我们", "他们", "你们", "本章", "本节", "如图", "如表", "下图", "下表")

DEF_PATTERNS = [
    re.compile(r"^(?P<term>[^，。；、：:（）()\s]{2,22}?)(?:是指|指的是|定义为|被定义为)(?P<def>.{6,140})$"),
    re.compile(r"^(?P<term>[^，。；、：:（）()\s]{2,22}?)是(?P<def>.{6,140})$"),
    re.compile(r"^(?P<term>[^，。；、：:（）()\s]{2,22}?)称为(?P<def>.{6,140})$"),
    re.compile(r"^(?P<def>.{6,120}?)称为(?P<term>[^，。；、：:（）()\s]{2,22})$"),
]


def _clean(text: str) -> str:
    text = (text or "").replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def _valid_term(term: str) -> bool:
    term = term.strip(" 　“”\"'《》()（）[]【】-—·:：")
    if not (2 <= len(term) <= 22):
        return False
    if any(w in term for w in BAD_TERM_WORDS):
        return False
    if term.endswith(("的", "了", "和", "与", "及", "或")):
        return False
    if re.fullmatch(r"[\d.\-%]+", term):
        return False
    return True


def extract_definitions(text: str, max_items: int = 120):
    """返回 [{chapter, term, definition}]，按出现顺序去重。"""
    items, seen = [], set()
    chapter = "课程总览"

    for raw_line in (text or "").splitlines():
        line = _clean(raw_line)
        if not line:
            continue
        if len(line) <= 40 and CHAPTER_RE.match(line) and "。" not in line:
            chapter = re.sub(r"^\s*", "", line)[:40]
            continue
        if PAGE_RE.match(line):
            continue
        for sentence in SENT_SPLIT.split(line):
            sentence = sentence.strip(" 　，,")
            if not (8 <= len(sentence) <= 200):
                continue
            for pattern in DEF_PATTERNS:
                m = pattern.match(sentence)
                if not m:
                    continue
                term = m.group("term").strip(" 　“”\"'《》()（）【】:：")
                definition = m.group("def").strip(" 　，,。；")
                if not _valid_term(term) or len(definition) < 6:
                    continue
                key = term.lower()
                if key in seen:
                    break
                seen.add(key)
                items.append({
                    "chapter": chapter,
                    "term": term,
                    "definition": sentence,
                    "summary": definition[:160],
                })
                break
            if len(items) >= max_items:
                return items
    return items


def _trim(text: str, limit: int = 58) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _fingerprint(qtype: str, stem: str) -> str:
    return hashlib.md5(f"{qtype}|{stem}".encode("utf-8")).hexdigest()


def questions_for_kp(kp, peers, rng: random.Random):
    """围绕一个知识点生成 3~4 道题。kp 需含 name / definition / summary。"""
    out = []
    name, definition = kp["name"], kp["definition"]
    summary = kp.get("summary") or definition

    # 1) 填空：挖掉术语
    if name in definition:
        stem = definition.replace(name, "____", 1)
        if "____" in stem:
            out.append({
                "type": "fill", "stem": f"{stem}（填术语）",
                "options": [], "answer": name,
                "analysis": f"本题考查「{name}」的定义：{definition}",
                "score": 5, "difficulty": "中等",
            })

    # 2) 判断（正确）：原定义陈述
    out.append({
        "type": "judge", "stem": definition, "options": [], "answer": "T",
        "analysis": f"该表述与「{name}」的定义一致。",
        "score": 4, "difficulty": "简单",
    })

    # 3) 判断（错误）：把别人定义套到本术语上
    others = [p for p in peers if p["name"] != name and p["name"] in p["definition"]]
    if others:
        other = rng.choice(others)
        wrong = other["definition"].replace(other["name"], name, 1)
        out.append({
            "type": "judge", "stem": wrong, "options": [], "answer": "F",
            "analysis": f"该表述实际是「{other['name']}」的定义，与「{name}」不符。",
            "score": 4, "difficulty": "中等",
        })

    # 4) 单选：正确描述 vs 其他术语定义
    if len(others) >= 2:
        distractors = [_trim(p["summary"]) for p in others[:6]]
        rng.shuffle(distractors)
        distractors = list(dict.fromkeys(distractors))[:3]
        if len(distractors) == 3:
            correct_text = _trim(summary)
            opts = [correct_text] + distractors
            rng.shuffle(opts)
            options = [{"key": k, "text": t} for k, t in zip("ABCD", opts)]
            answer = next(o["key"] for o in options if o["text"] == correct_text)
            out.append({
                "type": "single",
                "stem": f"下列对「{name}」的表述正确的是（ ）。",
                "options": options, "answer": answer,
                "analysis": f"「{name}」：{definition}",
                "score": 5, "difficulty": "中等",
            })
    return out


def build_course_knowledge(conn, course_id: int, material_id: int, text: str,
                           max_kp: int = 40):
    """解析资料 → 写知识点 → 生成题目。返回 (知识点数, 生成题数)。"""
    items = extract_definitions(text, max_items=max_kp)
    if not items:
        return 0, 0

    existing = {r["name"] for r in conn.execute(
        "SELECT name FROM knowledge_points WHERE course_id = ?", (course_id,)).fetchall()}

    kps, inserted = [], 0
    for item in items:
        if item["term"] in existing:
            continue
        cur = conn.execute(
            "INSERT INTO knowledge_points(course_id, chapter, name, summary, definition, importance, source_material_id) "
            "VALUES(?,?,?,?,?,?,?)",
            (course_id, item["chapter"], item["term"], item["summary"], item["definition"], 2, material_id),
        )
        kps.append({"id": cur.lastrowid, "name": item["term"],
                    "definition": item["definition"], "chapter": item["chapter"]})
        inserted += 1

    if not kps:
        return 0, 0

    peers = [dict(r) for r in conn.execute(
        "SELECT id, name, summary, definition FROM knowledge_points WHERE course_id = ?",
        (course_id,)).fetchall()]

    rng = random.Random(course_id * 1000 + material_id)
    existing_stems = {r["stem"] for r in conn.execute(
        "SELECT stem FROM questions WHERE course_id = ?", (course_id,)).fetchall()}
    made = 0
    for kp in kps:
        definition = next(p["definition"] for p in peers if p["id"] == kp["id"])
        others = [p for p in peers if p["id"] != kp["id"]]
        for q in questions_for_kp({"name": kp["name"], "definition": definition}, others, rng):
            fp = _fingerprint(q["type"], q["stem"])
            if fp in existing_stems or q["stem"] in existing_stems:
                continue
            existing_stems.add(fp)
            existing_stems.add(q["stem"])
            conn.execute(
                "INSERT INTO questions(bank_id,course_id,type,stem,options,answer,analysis,score,"
                "difficulty,knowledge,knowledge_id,source,material_id) "
                "VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?)",
                (course_id, q["type"], q["stem"], json.dumps(q["options"], ensure_ascii=False),
                 q["answer"], q["analysis"], q["score"], q["difficulty"], kp["name"],
                 kp["id"], "ai", material_id),
            )
            made += 1
    return inserted, made