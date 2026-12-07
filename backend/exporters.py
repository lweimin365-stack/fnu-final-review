"""文档导出：试卷 Word、学情分析报告 Word、成绩分析 Excel。"""
import os
from datetime import datetime

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

from .parsers import TYPE_LABEL

TYPE_ORDER = ["single", "multiple", "judge", "fill", "short"]
CN_INDEX = ["一", "二", "三", "四", "五", "六"]


def _setup(doc, body_font="宋体", size=10.5):
    style = doc.styles["Normal"]
    style.font.name = body_font
    style.font.size = Pt(size)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), body_font)
    for section in doc.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.4)
        section.right_margin = Cm(2.4)


def _title(doc, text, size=18, bold=True, space_after=6, font="黑体"):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    p.paragraph_format.space_after = Pt(space_after)
    return p


def _para(doc, text, size=10.5, bold=False, align=None, space_before=0, space_after=0, indent=0, font="宋体"):
    p = doc.add_paragraph()
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Pt(indent * size)
    return p


def _table_borders(table):
    from docx.oxml import OxmlElement
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tblPr.append(borders)


def _fill_cell(cell, text, bold=False, size=9.5, center=True, font="宋体"):
    cell.text = ""
    p = cell.paragraphs[0]
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)


def export_paper_docx(out_path, paper, course, questions, include_answer=True):
    """生成标准试卷 Word 文档。questions: [{seq,type,stem,options(list),answer,analysis,score}]"""
    doc = Document()
    _setup(doc)

    header = doc.sections[0].header.paragraphs[0]
    header.text = "阜阳师范大学  期末考试试卷"
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in header.runs:
        run.font.size = Pt(9)
        run.font.name = "宋体"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    _title(doc, "阜阳师范大学", size=16, font="黑体", space_after=2)
    _title(doc, f"{course.get('name', '')} 期末考试试卷", size=18, space_after=2)
    _para(doc, f"（2026—2027 学年度第一学期 · {paper.get('title', '')}）", size=10.5, align="center", space_after=8)

    info = doc.add_table(rows=3, cols=4)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(info)
    data = [
        ("课程名称", course.get("name", ""), "考试时间", f"{paper.get('duration_min', 90)} 分钟"),
        ("试卷总分", f"{int(paper.get('total_score', 100))} 分", "考试形式", "闭卷·笔试"),
        ("学院/专业", "________________", "班级/学号", "____________"),
    ]
    for r, (k1, v1, k2, v2) in enumerate(data):
        _fill_cell(info.rows[r].cells[0], k1, bold=True)
        _fill_cell(info.rows[r].cells[1], v1, center=False)
        _fill_cell(info.rows[r].cells[2], k2, bold=True)
        _fill_cell(info.rows[r].cells[3], v2, center=False)
    _para(doc, "", size=6)

    _para(doc, "姓名：____________    学号：____________    座位号：________", size=10.5, space_after=4)
    _para(doc, "考生须知：1. 答题前请将姓名、学号填写清楚；2. 请用黑色签字笔作答，答案写在答题区内；"
               "3. 考试结束后试卷与答题纸一并交回。", size=9, space_after=8)

    groups = []
    for t in TYPE_ORDER:
        qs = [q for q in questions if q["type"] == t]
        if qs:
            groups.append((t, qs))

    score_row = doc.add_table(rows=2, cols=len(groups) + 2)
    score_row.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(score_row)
    _fill_cell(score_row.rows[0].cells[0], "题号", bold=True)
    _fill_cell(score_row.rows[1].cells[0], "得分", bold=True)
    for i, (t, qs) in enumerate(groups):
        _fill_cell(score_row.rows[0].cells[i + 1], CN_INDEX[i] if i < len(CN_INDEX) else str(i + 1), bold=True)
        _fill_cell(score_row.rows[1].cells[i + 1], "")
    _fill_cell(score_row.rows[0].cells[len(groups) + 1], "总分", bold=True)
    _fill_cell(score_row.rows[1].cells[len(groups) + 1], "")
    _para(doc, "", size=8)

    no = 0
    for i, (t, qs) in enumerate(groups):
        total = sum(float(q["score"] or 0) for q in qs)
        head = f"{CN_INDEX[i] if i < len(CN_INDEX) else i + 1}、{TYPE_LABEL.get(t, t)}（共 {len(qs)} 小题，共 {_fmt(total)} 分）"
        _para(doc, head, size=12, bold=True, font="黑体", space_before=10, space_after=4)
        for q in qs:
            no += 1
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(f"{no}. {q['stem']}")
            run.font.size = Pt(10.5)
            run.font.name = "宋体"
            run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
            run2 = p.add_run(f"（{_fmt(q['score'])} 分）")
            run2.font.size = Pt(9)
            run2.font.name = "宋体"
            run2.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
            run2._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

            if q["type"] in ("single", "multiple"):
                for opt in q.get("options") or []:
                    _para(doc, f"{opt['key']}. {opt['text']}", size=10, indent=2)
            elif q["type"] == "judge":
                _para(doc, "（    ）", size=10, indent=2)
            elif q["type"] == "fill":
                _para(doc, "答：____________________________________________", size=10, indent=2)
            else:
                for _ in range(3):
                    _para(doc, "__________________________________________________________________", size=10, indent=2)

    if include_answer:
        doc.add_page_break()
        _title(doc, "参考答案与评分标准", size=15, space_after=8)
        no = 0
        for t, qs in groups:
            _para(doc, f"{TYPE_LABEL.get(t, t)}", size=11, bold=True, font="黑体", space_before=6)
            for q in qs:
                no += 1
                ans = q["answer"]
                if t in ("judge",):
                    ans = "正确" if ans == "T" else ("错误" if ans == "F" else ans)
                _para(doc, f"{no}. {ans}（{_fmt(q['score'])} 分）", size=10)
                if q.get("analysis"):
                    _para(doc, f"解析：{q['analysis']}", size=9)

    _para(doc, "", size=6)
    _para(doc, f"生成时间：{datetime.now():%Y-%m-%d %H:%M}    阜阳师范大学期末考试平台", size=8, align="right")
    doc.save(out_path)
    return out_path


def _fmt(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(v)) if abs(v - int(v)) < 1e-9 else f"{v:.1f}"


def export_report_docx(out_path, user, overview, type_stats, knowledge_stats, wrong_items, suggestions):
    doc = Document()
    _setup(doc)
    _title(doc, "阜阳师范大学", size=15, space_after=2)
    _title(doc, "学生期末复习学情分析报告", size=18, space_after=10)

    _para(doc, f"姓名：{user.get('name', '')}    学号：{user.get('student_no', '')}    "
               f"专业：{user.get('major') or '—'}    班级：{user.get('class_name') or '—'}", size=10.5)
    _para(doc, f"报告生成时间：{datetime.now():%Y-%m-%d %H:%M}", size=9, space_after=8)

    _para(doc, "一、总体情况", size=12, bold=True, font="黑体", space_before=6, space_after=4)
    table = doc.add_table(rows=2, cols=4)
    _table_borders(table)
    heads = ["参考场次", "平均分", "最高分", "及格率"]
    vals = [
        str(overview.get("attempts", 0)),
        _fmt(overview.get("avg_score", 0)),
        _fmt(overview.get("best_score", 0)),
        f"{overview.get('pass_rate', 0):.0f}%",
    ]
    for i, h in enumerate(heads):
        _fill_cell(table.rows[0].cells[i], h, bold=True)
        _fill_cell(table.rows[1].cells[i], vals[i])

    _para(doc, "二、题型得分率", size=12, bold=True, font="黑体", space_before=12, space_after=4)
    if type_stats:
        t2 = doc.add_table(rows=len(type_stats) + 1, cols=4)
        _table_borders(t2)
        for i, h in enumerate(["题型", "题量", "得分", "得分率"]):
            _fill_cell(t2.rows[0].cells[i], h, bold=True)
        for r, item in enumerate(type_stats, start=1):
            _fill_cell(t2.rows[r].cells[0], TYPE_LABEL.get(item["type"], item["type"]))
            _fill_cell(t2.rows[r].cells[1], item["count"])
            _fill_cell(t2.rows[r].cells[2], f"{_fmt(item['got'])}/{_fmt(item['full'])}")
            _fill_cell(t2.rows[r].cells[3], f"{item['rate']:.0f}%")
    else:
        _para(doc, "暂无答题记录。", size=10)

    _para(doc, "三、知识点掌握情况", size=12, bold=True, font="黑体", space_before=12, space_after=4)
    if knowledge_stats:
        for item in knowledge_stats[:10]:
            level = "掌握较好" if item["rate"] >= 85 else ("基本掌握" if item["rate"] >= 60 else "需要加强")
            _para(doc, f"· {item['knowledge']}：正确率 {item['rate']:.0f}%，{level}", size=10)
    else:
        _para(doc, "题库中的题目尚未标注知识点，建议导入时补充“知识点”字段。", size=10)

    _para(doc, "四、错题清单及解析", size=12, bold=True, font="黑体", space_before=12, space_after=4)
    if wrong_items:
        for idx, item in enumerate(wrong_items[:20], start=1):
            _para(doc, f"{idx}. {item['stem']}", size=10, bold=True, space_before=4)
            if item.get("options"):
                _para(doc, "    ".join(f"{o['key']}. {o['text']}" for o in item["options"]), size=9.5)
            _para(doc, f"我的作答：{item.get('user_answer') or '未作答'}    正确答案：{item.get('answer')}", size=9.5)
            if item.get("analysis"):
                _para(doc, f"解析：{item['analysis']}", size=9)
    else:
        _para(doc, "本次没有需要订正的客观题，继续保持。", size=10)

    _para(doc, "五、复习建议", size=12, bold=True, font="黑体", space_before=12, space_after=4)
    for s in suggestions:
        _para(doc, f"· {s}", size=10)

    _para(doc, "", size=6)
    _para(doc, "本报告由阜阳师范大学学生期末考试平台根据本人答题数据自动生成，仅供复习参考。", size=8, align="center")
    doc.save(out_path)
    return out_path


def export_stats_xlsx(out_path, user, rows, type_stats, knowledge_stats):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

    wb = Workbook()
    ws = wb.active
    ws.title = "成绩明细"
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True, name="微软雅黑", size=11)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws["A1"] = "阜阳师范大学 学生期末成绩分析表"
    ws["A1"].font = Font(bold=True, size=14, name="微软雅黑")
    ws.merge_cells("A1:F1")
    ws["A1"].alignment = Alignment(horizontal="center")
    ws["A2"] = f"姓名：{user.get('name','')}    学号：{user.get('student_no','')}    导出时间：{datetime.now():%Y-%m-%d %H:%M}"
    ws.merge_cells("A2:F2")

    headers = ["考试名称", "课程", "交卷时间", "用时(分钟)", "得分", "满分", "是否及格"]
    for i, h in enumerate(headers, start=1):
        c = ws.cell(row=4, column=i, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = border
    for r, row in enumerate(rows, start=5):
        values = [row["title"], row["course"], row["submitted_at"], row["minutes"], row["score"], row["total"], "及格" if row["score"] >= row["pass"] else "不及格"]
        for c, v in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.border = border
            cell.alignment = Alignment(horizontal="center", vertical="center")
    widths = [28, 18, 20, 12, 10, 10, 10]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + i)].width = w

    ws2 = wb.create_sheet("题型分析")
    for i, h in enumerate(["题型", "题量", "得分", "满分", "得分率"], start=1):
        c = ws2.cell(row=1, column=i, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center")
    for r, item in enumerate(type_stats, start=2):
        ws2.cell(row=r, column=1, value=TYPE_LABEL.get(item["type"], item["type"]))
        ws2.cell(row=r, column=2, value=item["count"])
        ws2.cell(row=r, column=3, value=round(item["got"], 1))
        ws2.cell(row=r, column=4, value=round(item["full"], 1))
        ws2.cell(row=r, column=5, value=f"{item['rate']:.0f}%")
    ws3 = wb.create_sheet("知识点分析")
    for i, h in enumerate(["知识点", "题量", "正确数", "正确率"], start=1):
        c = ws3.cell(row=1, column=i, value=h)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center")
    for r, item in enumerate(knowledge_stats, start=2):
        ws3.cell(row=r, column=1, value=item["knowledge"])
        ws3.cell(row=r, column=2, value=item["count"])
        ws3.cell(row=r, column=3, value=item["correct"])
        ws3.cell(row=r, column=4, value=f"{item['rate']:.0f}%")
    for col, width in zip("ABCDE", (20, 10, 10, 10, 12)):
        ws2.column_dimensions[col].width = width
        ws3.column_dimensions[col].width = width
    wb.save(out_path)
    return out_path


def export_outline_docx(out_path, course, chapters, mastery_map=None, stats=None):
    """复习提纲：章节 → 知识点 → 要点/掌握度。chapters: [{chapter, items:[{name,summary,importance,mastery}]}]"""
    mastery_map = mastery_map or {}
    doc = Document()
    _setup(doc)

    _title(doc, "阜阳师范大学", size=15, space_after=2)
    _title(doc, f"{course.get('name', '')} 期末复习提纲", size=18, space_after=2)
    sub = course.get("textbook") or ""
    _para(doc, f"（{sub}　{course.get('term', '')}）", size=9.5, align="center", space_after=6)

    total_kp = sum(len(c["items"]) for c in chapters)
    stats = stats or {}
    head = (
        f"本提纲由平台按课程讲义自动梳理：共 {len(chapters)} 个章节、{total_kp} 个知识点；"
        f"已练知识点 {stats.get('practiced', 0)} 个，平均掌握度 {stats.get('mastery', 0):.0f}%。"
    )
    _para(doc, head, size=10, space_after=8)

    for idx, ch in enumerate(chapters, start=1):
        _para(doc, f"{idx}. {ch['chapter']}", size=13, bold=True, font="黑体", space_before=10, space_after=4)
        for kp in ch["items"]:
            m = mastery_map.get(kp["name"])
            m_txt = f"　掌握度 {m:.0f}%" if m is not None else "　未练习"
            _para(doc, f"【{kp['name']}】{m_txt}", size=10.5, bold=True, space_before=4)
            if kp.get("summary"):
                _para(doc, f"要点：{kp['summary']}", size=10, indent=2)
            stars = "★" * int(kp.get("importance") or 3)
            _para(doc, f"重要程度：{stars}", size=9, indent=2)

    _para(doc, "", size=6)
    _para(doc, f"生成时间：{datetime.now():%Y-%m-%d %H:%M}    阜阳师范大学期末考试平台", size=8, align="right")
    doc.save(out_path)
    return out_path


def export_mistakes_docx(out_path, user, items, scope_title="全部课程"):
    """错题本：题干、选项、你的答案、正确答案、解析、知识点、错次。"""
    doc = Document()
    _setup(doc)

    _title(doc, f"{user.get('name', '同学')} 的错题本", size=18, space_after=2)
    _para(doc, f"（{scope_title}　共 {len(items)} 题　导出时间 {datetime.now():%Y-%m-%d %H:%M}）",
          size=9.5, align="center", space_after=8)

    if not items:
        _para(doc, "暂无错题，继续保持。", size=11, align="center")
        doc.save(out_path)
        return out_path

    for i, it in enumerate(items, start=1):
        tag = "已掌握" if it.get("mastered") else "待攻克"
        _para(doc, f"{i}. [{TYPE_LABEL.get(it['type'], it['type'])}]（{tag}　错 {it.get('wrong_count', 1)} 次）",
              size=10.5, bold=True, font="黑体", space_before=8)
        _para(doc, it["stem"], size=10.5, indent=2)
        for opt in it.get("options") or []:
            mark = "  ←你的选择" if opt["key"] in (it.get("my_answer") or "") else ""
            _para(doc, f"{opt['key']}. {opt['text']}{mark}", size=10, indent=3)
        _para(doc, f"正确答案：{it['answer']}", size=10, indent=2)
        if it.get("my_answer"):
            _para(doc, f"你的答案：{it['my_answer']}", size=10, indent=2)
        if it.get("analysis"):
            _para(doc, f"解析：{it['analysis']}", size=9.5, indent=2)
        if it.get("knowledge"):
            _para(doc, f"知识点：{it['knowledge']}", size=9, indent=2)

    _para(doc, "", size=6)
    _para(doc, "阜阳师范大学期末考试平台 · 本校化 AI 复习", size=8, align="right")
    doc.save(out_path)
    return out_path