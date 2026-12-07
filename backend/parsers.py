"""题库文件解析：支持 txt / md / docx / pptx / xlsx / csv / pdf。

解析约定（文本类文件，Word、PPT、TXT 通用）：
    1. 题干（单选题）
    A. 选项一
    B. 选项二
    答案：B
    解析：……
    分值：5
    难度：中等
    知识点：存储单位

题号、题型标记、答案、解析都是可选项，缺省时会自动推断题型。
"""
import csv
import io
import json
import re

CN_NUM = "一二三四五六七八九十"

TYPE_LABEL = {
    "single": "单选题",
    "multiple": "多选题",
    "judge": "判断题",
    "fill": "填空题",
    "short": "简答题",
}

TYPE_ALIAS = {
    "单选": "single", "单项选择": "single", "单选题": "single", "选择题": "single",
    "多选": "multiple", "多项选择": "multiple", "多选题": "multiple",
    "判断": "judge", "判断题": "judge", "正误": "judge",
    "填空": "fill", "填空题": "fill",
    "简答": "short", "简答题": "short", "论述": "short", "问答": "short", "名词解释": "short",
}

RE_QSTART = re.compile(r"^\s*[(（]?\s*(?:\d{1,3}|[一二三四五六七八九十]{1,3})\s*[.、,．:：)）]\s*")
RE_OPTION = re.compile(r"^\s*[(（]?\s*([A-Ha-h])\s*[.、,．:：)）]\s*(.+)$")
RE_ANSWER = re.compile(r"^\s*(?:答案|参考答案|正确答案|【答案】)\s*[:：]?\s*(.*)$")
RE_ANALYSIS = re.compile(r"^\s*(?:解析|答案解析|试题解析|分析|【解析】)\s*[:：]?\s*(.*)$")
RE_SCORE = re.compile(r"^\s*(?:分值|分数|本题分值|【分值】)\s*[:：]?\s*(\d+(?:\.\d+)?)")
RE_DIFF = re.compile(r"^\s*(?:难度|【难度】)\s*[:：]?\s*(\S+)")
RE_KNOW = re.compile(r"^\s*(?:知识点|考点|【知识点】)\s*[:：]?\s*(.+)")
RE_TYPE_TAG = re.compile(r"[（(【\[]?\s*(单选题|多选题|判断题|填空题|简答题|单项选择题|多项选择题|选择题)\s*[）)】\]]?")
INLINE_ANS = re.compile(r"(?:参考答案|正确答案|答案)\s*[:：]")
INLINE_ANA = re.compile(r"(?:答案解析|试题解析|解析|分析)\s*[:：]")


def _norm(text: str) -> str:
    if not text:
        return ""
    text = text.replace("　", " ").strip().lower()
    return re.sub(r"[\s,，.。;；:：、'\"“”‘’()（）]", "", text)


def _clean_type(text: str):
    if not text:
        return None
    text = text.strip()
    for key, val in TYPE_ALIAS.items():
        if text.startswith(key):
            return val
    return None


def _strip_qstart(line: str) -> str:
    return RE_QSTART.sub("", line, count=1).strip()


def _split_inline_options(line: str):
    """把 'A.甲 B.乙 C.丙' 这类写在同一行里的选项拆开。"""
    parts = re.split(r"\s+(?=[A-Ha-h]\s*[.、,．:：)）])", line)
    if len(parts) > 1:
        return parts
    return [line]


def _normalize_answer(qtype: str, answer: str, options):
    ans = (answer or "").strip()
    if not ans:
        return ""
    if qtype in ("single", "multiple"):
        letters = re.findall(r"[A-Ha-h]", ans.upper())
        letters = sorted(set(l.upper() for l in letters))
        return "".join(letters)
    if qtype == "judge":
        low = _norm(ans)
        if low in ("对", "正确", "是", "t", "true", "y", "yes", "√", "✓"):
            return "T"
        if low in ("错", "错误", "否", "f", "false", "n", "no", "×", "x", "✗"):
            return "F"
        if options:
            letters = re.findall(r"[A-Ha-h]", ans.upper())
            if letters:
                key = letters[0].upper()
                for opt in options:
                    if opt["key"] == key:
                        txt = _norm(opt["text"])
                        if txt.startswith(("正确", "对", "是", "真")):
                            return "T"
                        if txt.startswith(("错误", "错", "否", "假")):
                            return "F"
        return ""
    return ans


def _infer_type(stem: str, options, answer: str):
    tag = RE_TYPE_TAG.search(stem or "")
    if tag:
        mapped = _clean_type(tag.group(1))
        if mapped:
            return mapped
    if options:
        letters = re.findall(r"[A-Ha-h]", (answer or "").upper())
        if len(set(letters)) > 1:
            return "multiple"
        return "single"
    norm_ans = _norm(answer)
    if norm_ans in ("对", "错", "正确", "错误", "是", "否", "t", "f", "true", "false", "√", "×", "y", "n"):
        return "judge"
    if re.search(r"_{2,}|（\s*）|\(\s*\)|【\s*】", stem or ""):
        return "fill"
    return "short"


def _build_question(stem, options, answer, analysis, score, difficulty, knowledge):
    stem = re.sub(r"\s+", " ", stem or "").strip()
    if len(stem) < 3:
        return None
    qtype = _infer_type(stem, options, answer)
    norm_answer = _normalize_answer(qtype, answer, options)
    if not norm_answer and qtype == "fill":
        norm_answer = (answer or "").strip()
    if not norm_answer:
        # 没有答案的段落（标题、说明文字等）直接跳过，平台需要答案才能自动判分
        return None
    clean_stem = RE_TYPE_TAG.sub("", stem).strip()
    clean_stem = re.sub(r"\s{2,}", " ", clean_stem)
    return {
        "type": qtype,
        "stem": clean_stem,
        "options": options or [],
        "answer": norm_answer or (answer or "").strip(),
        "analysis": (analysis or "").strip(),
        "score": float(score) if score else 5.0,
        "difficulty": (difficulty or "中等").strip() or "中等",
        "knowledge": (knowledge or "").strip(),
    }


def _parse_block(lines):
    if not lines:
        return None
    lines = [l for l in lines if l is not None]
    if not lines:
        return None
    first_idx = 0
    while first_idx < len(lines) and not lines[first_idx].strip():
        first_idx += 1
    if first_idx >= len(lines):
        return None

    stem_parts = []
    options = []
    answer = analysis = ""
    score = None
    difficulty = knowledge = ""

    for i, raw in enumerate(lines[first_idx:]):
        line = raw.strip()
        if not line:
            continue
        # 兼容“题干。答案：B 解析：……”写在同一行的题库
        m_inline = INLINE_ANS.search(line)
        if m_inline and not RE_ANSWER.match(line):
            rest = line[m_inline.end():]
            m_ana = INLINE_ANA.search(rest)
            if m_ana:
                answer = answer or rest[:m_ana.start()].strip()
                analysis = analysis or rest[m_ana.end():].strip()
            else:
                answer = answer or rest.strip()
            line = line[: m_inline.start()].strip(" 　。;；,.，、")
            if not line:
                continue
        m_ans = RE_ANSWER.match(line)
        if m_ans and not RE_OPTION.match(line):
            answer = m_ans.group(1).strip()
            # 答案后可能还有内容，一般不会有
            continue
        m_ana = RE_ANALYSIS.match(line)
        if m_ana:
            analysis = m_ana.group(1).strip()
            continue
        m_score = RE_SCORE.match(line)
        if m_score:
            score = float(m_score.group(1))
            continue
        m_diff = RE_DIFF.match(line)
        if m_diff:
            difficulty = m_diff.group(1).strip()
            continue
        m_know = RE_KNOW.match(line)
        if m_know:
            knowledge = m_know.group(1).strip()
            continue
        m_opt = RE_OPTION.match(line)
        if m_opt:
            for chunk in _split_inline_options(line):
                mm = RE_OPTION.match(chunk.strip())
                if mm:
                    options.append({"key": mm.group(1).upper(), "text": mm.group(2).strip()})
            continue
        if options:
            # 选项的续行
            options[-1]["text"] += " " + line
        else:
            stem_parts.append(line)

    stem = _strip_qstart(" ".join(stem_parts)) if stem_parts else ""
    return _build_question(stem, options, answer, analysis, score, difficulty, knowledge)


def parse_text(text: str):
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [l.replace("\u3000", " ").rstrip() for l in text.split("\n")]
    blocks, cur = [], []
    for line in lines:
        stripped = line.strip()
        is_start = bool(RE_QSTART.match(stripped)) and not RE_OPTION.match(stripped)
        if is_start and any(x.strip() for x in cur):
            blocks.append(cur)
            cur = [line]
        elif is_start and not any(x.strip() for x in cur):
            cur = [line]
        else:
            if cur or stripped:
                cur.append(line)
    if any(x.strip() for x in cur):
        blocks.append(cur)

    questions = []
    for block in blocks:
        q = _parse_block(block)
        if q:
            questions.append(q)

    if not questions:
        # 兜底：按空行分段
        for chunk in re.split(r"\n\s*\n", text):
            q = _parse_block(chunk.split("\n"))
            if q:
                questions.append(q)
    return questions


def parse_txt(data: bytes):
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return parse_text(data.decode(enc))
        except UnicodeDecodeError:
            continue
    return parse_text(data.decode("utf-8", "ignore"))


def parse_docx(data: bytes):
    from docx import Document
    doc = Document(io.BytesIO(data))
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                lines.append(" ".join(cells))
    return parse_text("\n".join(lines))


def parse_pptx(data: bytes):
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    chunks = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = "".join(run.text for run in para.runs).strip()
                    if line:
                        chunks.append(line)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    cells = [c.text.strip() for c in row.cells]
                    if any(cells):
                        chunks.append(" ".join(cells))
    text = "\n".join(chunks)
    questions = parse_text(text)
    if questions:
        return questions
    # PPT 常按“一页一题”排版：每页当作一个题块
    per_slide = []
    for slide in prs.slides:
        buf = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    line = "".join(run.text for run in para.runs).strip()
                    if line:
                        buf.append(line)
        q = _parse_block(buf)
        if q:
            per_slide.append(q)
    return per_slide


def parse_pdf(data: bytes):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    return parse_text(text)


HEADER_KEYS = {
    "type": ["题型", "类型", "题目类型"],
    "stem": ["题干", "题目", "试题", "问题", "内容"],
    "answer": ["答案", "正确答案", "参考答案"],
    "analysis": ["解析", "答案解析", "说明"],
    "score": ["分值", "分数"],
    "difficulty": ["难度"],
    "knowledge": ["知识点", "考点"],
}


def parse_table_rows(rows):
    rows = [[("" if c is None else str(c).strip()) for c in row] for row in rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        return []
    header_idx, mapping = None, {}
    for idx, row in enumerate(rows[:6]):
        found, option_cols = {}, {}
        for col, cell in enumerate(row):
            low = cell.replace(" ", "").replace("\n", "")
            if not low:
                continue
            m_opt = re.fullmatch(r"(?:选项|选项内容|答案)?([A-Ha-h])", low)
            if m_opt:
                option_cols[m_opt.group(1).upper()] = col
                continue
            for field, keys in HEADER_KEYS.items():
                if field in found:
                    continue
                if any(low == k for k in keys):
                    found[field] = col
                    break
        if option_cols:
            found["option_cols"] = option_cols
        if "stem" in found and ("answer" in found or option_cols):
            header_idx, mapping = idx, found
            break
    if header_idx is None:
        # 无表头：按 题型/题干/选项/答案 的常见顺序猜测
        mapping = {"stem": 1 if len(rows[0]) > 2 else 0}
        header_idx = -1

    questions = []
    for row in rows[header_idx + 1:]:
        def cell(field):
            col = mapping.get(field)
            return row[col] if col is not None and col < len(row) else ""

        stem = cell("stem") or (row[1] if len(row) > 1 else row[0])
        if not stem:
            continue
        options = []
        opt_cols = mapping.get("option_cols") or {}
        for key in sorted(opt_cols):
            text = row[opt_cols[key]] if opt_cols[key] < len(row) else ""
            if text:
                options.append({"key": key, "text": text})
        if not options:
            # 可能把选项塞在一列里，如 "A.甲;B.乙"
            raw = " ".join(c for c in row if re.search(r"[A-D]\s*[.、．]", c))
            if raw:
                for chunk in re.split(r"\s+(?=[A-H]\s*[.、．])", raw):
                    mm = RE_OPTION.match(chunk.strip())
                    if mm:
                        options.append({"key": mm.group(1).upper(), "text": mm.group(2).strip()})
        qtype_key = _clean_type(cell("type"))
        answer = cell("answer")
        q = _build_question(
            stem, options, answer, cell("analysis"),
            cell("score") or None, cell("difficulty"), cell("knowledge"),
        )
        if q:
            if qtype_key and not options and qtype_key in ("single", "multiple"):
                pass
            if qtype_key:
                q["type"] = qtype_key
                if qtype_key in ("single", "multiple"):
                    q["answer"] = _normalize_answer(qtype_key, answer, options)
                elif qtype_key == "judge":
                    q["answer"] = _normalize_answer("judge", answer, options)
                if not q["answer"] and qtype_key != "short":
                    continue
            questions.append(q)
    return questions


def parse_xlsx(data: bytes):
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data), data_only=True)
    all_q = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        all_q.extend(parse_table_rows(rows))
    return all_q


def parse_csv(data: bytes):
    text = None
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    text = text or data.decode("utf-8", "ignore")
    sample = text[:2000]
    delimiter = ","
    if sample.count("\t") > sample.count(","):
        delimiter = "\t"
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    return parse_table_rows(list(reader))


PARSERS = {
    "txt": parse_txt, "md": parse_txt, "text": parse_txt,
    "docx": parse_docx,
    "pptx": parse_pptx,
    "pdf": parse_pdf,
    "xlsx": parse_xlsx, "xlsm": parse_xlsx,
    "csv": parse_csv,
}

SUPPORTED_EXT = sorted(PARSERS.keys())


def parse_file(path: str, ext: str):
    ext = (ext or "").lower().lstrip(".")
    fn = PARSERS.get(ext)
    if not fn:
        raise ValueError(f"暂不支持 .{ext} 格式，可用格式：{'、'.join(SUPPORTED_EXT)}")
    with open(path, "rb") as f:
        data = f.read()
    questions = fn(data)
    cleaned = []
    for q in questions:
        q["options"] = json.dumps(q["options"], ensure_ascii=False)
        cleaned.append(q)
    return cleaned


def estimate_pages(path: str, ext: str):
    try:
        if ext == "pptx":
            from pptx import Presentation
            return len(Presentation(path).slides)
        if ext == "docx":
            from docx import Document
            return max(1, len(Document(path).paragraphs) // 30 + 1)
        if ext == "pdf":
            from pypdf import PdfReader
            return len(PdfReader(path).pages)
        if ext in ("xlsx", "xlsm"):
            from openpyxl import load_workbook
            return len(load_workbook(path, read_only=True).sheetnames)
    except Exception:
        return None
    return None


# ------------------------------------------------------------------ 课件原文抽取
def _decorate(slides):
    """给 PPT 每页加页码标记，便于知识点按章节归位。"""
    out = []
    for i, chunk in enumerate(slides, start=1):
        out.append(f"【第{i}页】")
        out.extend(chunk)
    return out


def extract_text(path: str, ext: str) -> str:
    """把课件/教材抽取为纯文本，供知识点抽取与出题使用。"""
    ext = (ext or "").lower().lstrip(".")
    with open(path, "rb") as f:
        data = f.read()

    if ext in ("txt", "md", "text"):
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", "ignore")

    if ext == "docx":
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    lines.append(" ".join(cells))
        return "\n".join(lines)

    if ext == "pptx":
        prs = Presentation(io.BytesIO(data))
        slides = []
        for slide in prs.slides:
            buf = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        line = "".join(run.text for run in para.runs).strip()
                        if line:
                            buf.append(line)
                if getattr(shape, "has_table", False):
                    for row in shape.table.rows:
                        cells = [c.text.strip() for c in row.cells]
                        if any(cells):
                            buf.append(" ".join(cells))
            slides.append(buf)
        return "\n".join(_decorate(slides))

    if ext == "pdf":
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for i, page in enumerate(reader.pages, start=1):
            pages.append(f"【第{i}页】")
            pages.append(page.extract_text() or "")
        return "\n".join(pages)

    if ext in ("xlsx", "xlsm"):
        wb = load_workbook(io.BytesIO(data), data_only=True)
        lines = []
        for ws in wb.worksheets:
            lines.append(f"【{ws.title}】")
            for row in ws.iter_rows(values_only=True):
                cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
                if cells:
                    lines.append(" ".join(cells))
        return "\n".join(lines)

    if ext == "csv":
        return parse_csv_text(data)

    raise ValueError(f"暂不支持 .{ext} 格式的课件解析")


def parse_csv_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "ignore")