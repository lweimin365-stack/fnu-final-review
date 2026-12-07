# 阜阳师范大学 · 本校化 AI 期末复习平台

面向本校本科生的期末复习产品：把**教材 / 课件 PPT / 讲义 / 历年真题**上传进来，平台自动拆解出**章节知识点 → 专属题库**，
再按你的**考试日期**排出逐日复习计划，练习与模拟考的结果实时回流到**掌握度**和**错题本**，最后一键导出**复习提纲、模拟卷、错题本**。
定位参照「学神宝」这类本校化 AI 复习产品（覆盖 40 所高校、8000 余门课程、按单校单学期测算市场），
本项目把它做成一所学校、一个学生可独立运行的完整前后端。

> 全部内容离线运行：知识点抽取与出题由本地规则 + 语义模板引擎完成，不调用外部大模型，也不需要联网。

---

## 一、快速开始

环境要求：Python 3.10 以上（已在 Python 3.13 实测），Windows / macOS / Linux 均可。

```powershell
pip install -r requirements.txt
python run.py
```

Windows 用户可直接双击 **`启动平台.bat`**，浏览器会自动打开 <http://127.0.0.1:8000>（换端口：`$env:EXAM_PORT=9000; python run.py`）。

**演示账号：学号 `2021115071`，密码 `123456`**（也可自行注册）

首次启动自动建库，并写入：1 所学校、4 门课程（含教材与学期）、4 份课程讲义、54 个知识点、约 180 道题（其中 128 道为自动生成）、4 套模拟卷。

---

## 二、一条完整的复习链路

1. **上传资料**：在「我的课程 → 课程详情」上传课件（pptx）、教材/讲义（docx、pdf、txt）、真题（xlsx、csv）。原文件落盘留存，解析记录入库。
2. **解析知识点**：按 `第X章 / 第X节 / 一、二、` 识别章节；按「……是指 / 指的是 / 定义为 / 称为 / 是……」抽取“术语—定义”对，过滤“这/那/它/本章”等无效术语。
3. **自动出题**：每个知识点生成 3~4 题——定义挖空填空、原句判断（正确）、套用他人定义的判断（错误）、概念辨析单选（正确描述 + 3 个其他术语定义作干扰项），并按 `md5(题型|题干)` 去重。
4. **生成计划**：选考试日期与每天可复习时长，按知识点数量切片排到每一天，最后一天固定为「整套模拟考 + 错题重做」，中间不留空档。
5. **练习与模拟**：知识点旁的「练这题点」即时按知识点抽题组卷，复用考试机制（限时、自动保存、自动判分）。
6. **掌握度闭环**：交卷后按 `attempt_answers ⋈ questions.knowledge_id` 更新知识点掌握度（`correct / attempts`）与题目对错统计；错题进入错题本，可手动标记掌握。
7. **导出成品**：复习提纲（章节 → 知识点 → 要点 → 掌握度）、模拟卷（含答案解析）、错题本（题干、选项、正确答案、解析、错题次数）。

---

## 三、页面与功能

| 页面 | 内容 |
| --- | --- |
| 今日复习 | 学校名、计划进度、今日任务（可勾选完成 / 直接开练）、待攻克错题、各课程掌握度 |
| 我的课程 | 课程卡片：教材、学期、知识点数、资料数、题库量、掌握度 |
| 课程详情 | 上传解析课件、生成复习计划、资料留存表、按章节展开的知识点与掌握度、单点练习、导出提纲 |
| 复习计划 | 多份计划切换、逐日任务、今日高亮、任务勾选、任务内直接练习 |
| 错题本 | 按课程筛选、选项标注正确答案、解析、错次、标记掌握、导出 Word |
| 题库与考试 | 4 套模拟卷、断点续考、我的成绩、题库导入 |
| 资料导入 | 题库文件（含答案）导入，原文件与解析结果留存 |
| 生成与导出 | 智能组卷、学情报告、成绩分析 Excel、复习提纲、错题本、生成记录 |
| 个人中心 | 账号信息与学习数据概览 |

传统的考试能力完整保留：限时倒计时、作答即时保存、交卷自动判分、逐题解析、题型/知识点得分率。

### 微信小程序端

同一套后端 + 同一份数据库，另提供 `miniprogram/` 小程序客户端（tabBar：今日复习 / 我的课程 / 复习计划 / 错题本 / 我的），
功能与网页端对齐：登录注册、上传课件、生成计划、逐日勾任务、按知识点练、答题交卷、成绩解析、错题本、导出 Word。
小程序走 `Authorization: Bearer <token>` 鉴权（登录/注册接口同时返回 token，网页端继续用 Cookie）。
导入方式与注意事项见 [miniprogram/README.md](miniprogram/README.md)。

---

## 四、题库文件格式

### 1. 文本类（txt / md / docx / pptx / pdf）

按“一题一段”组织，题号、题型、分值、知识点都可省略：

```
1. 冯·诺依曼计算机的核心思想是（ ）。【单选题】
A. 存储程序和程序控制
B. 并行处理
C. 分布式计算
D. 云端存储
答案：A
解析：程序和数据一样存放在存储器中，由控制器按顺序取出执行。
分值：6
知识点：计算机体系结构
```

- 答案可写在同一行（`……是（ ）。答案：A`）；
- 判断题支持 `对/错`、`正确/错误`、`T/F`、`√/×`；多选写 `ABD`，顺序无关；
- 填空多答案用 `;` 或 `/` 分隔，如 `字节;Byte;B`；简答答案用 `、` 分隔关键词，按命中比例给分；
- **没有答案的段落会被跳过**（标题、说明文字），因为要判分；
- PPT 支持“一页一题”，也支持整份按题号排列。

### 2. 表格类（xlsx / csv）

表头可用：`题型`、`题干`、`选项A`~`选项H`（或仅 `A`~`H`）、`答案`、`解析`、`分值`、`难度`、`知识点`。

`示例题库文件/` 目录已备好可直接导入的文件：

- `示例讲义_操作系统.txt` —— **讲义类**，上传到课程后自动产出知识点与新题
- `示例题库_操作系统.txt`（8 题）、`示例题库_数据库原理.docx`（5 题）、`示例题库_数据结构.pptx`（4 题）、`示例题库_计算机网络.xlsx`（7 题）——**题库类**

重新生成：`python tools/make_samples.py`

---

## 五、目录结构

```
1207大学生期末考/
├─ run.py                     启动入口（自动开浏览器）
├─ 启动平台.bat               Windows 一键启动
├─ requirements.txt
├─ backend/
│  ├─ main.py                 FastAPI 接口层（认证、复习、考试、导入、导出）
│  ├─ database.py             SQLite 建表与旧库自动迁移
│  ├─ auth.py                 PBKDF2 口令哈希与会话
│  ├─ parsers.py              题库解析 + 课件原文抽取 extract_text()
│  ├─ knowledge.py            知识点抽取与 AI 出题引擎
│  ├─ planner.py              复习计划生成与掌握度更新
│  ├─ exporters.py            试卷 / 报告 / 成绩表 / 复习提纲 / 错题本
│  ├─ seed.py                 学校、课程、讲义、知识点、示例卷与演示账号
│  └─ static/                 学生端页面（原生 HTML/CSS/JS）
├─ data/
│  ├─ exam.db                 SQLite 数据库
│  ├─ uploads/                导入的题库原文件
│  ├─ materials/              上传的课件/教材原文件
│  └─ exports/                生成的 Word / Excel
├─ 示例题库文件/
├─ miniprogram/               微信小程序端（复用同一后端）
│  ├─ app.js / app.json / app.wxss
│  ├─ config.js               后端地址 BASE_URL
│  ├─ utils/api.js            请求封装（自动带 Bearer Token）
│  └─ pages/                  login / home / courses / course / plan /
│                             mistakes / quiz / result / me
└─ tools/
   ├─ make_samples.py         重新生成示例文件
   ├─ serve_dev.py            固定 8011 端口的开发启动脚本
   └─ smoke_test.py           端到端冒烟测试
```

---

## 六、数据留存

所有上传都会“原件 + 元数据”双留存：

- 题库：`imports` 表（文件名、落盘名、路径、类型、大小、sha256、解析题数、状态）；
- 课件/教材：`materials` 表（文件名、路径、字符数、知识点数、出题数、解析状态与失败原因）；
- 学习过程：`user_kp_stats`（知识点掌握度）、`user_question_stats`（每题对错与错题标记）、`study_plans` / `plan_tasks`（计划与完成状态）、`attempts` / `attempt_answers`（作答明细）；
- 导出：`exports` 表记录每次生成的文件，可重复下载。

删掉原文件也不会丢知识点与题目；备份整站只需复制 `data/`；清空重来删除 `data/exam.db` 后重启即自动重建种子数据。

| 表 | 用途 |
| --- | --- |
| users / sessions | 学生账号与会话 |
| schools / courses | 学校、课程（含教材、学期） |
| materials / knowledge_points | 资料原文记录、章节知识点 |
| question_banks / questions | 题库与题目（含知识点外键、来源） |
| papers / paper_questions | 试卷（考试卷 / 练习卷）与组卷关系 |
| attempts / attempt_answers | 作答与判分明细 |
| user_kp_stats / user_question_stats | 知识点掌握度、错题本数据源 |
| study_plans / plan_tasks | 复习计划与逐日任务 |
| imports / exports | 导入与导出记录 |

---

## 七、主要接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login`、`/register`、`/logout` | 登录 / 注册 / 退出 |
| GET | `/api/home` | 首页聚合：学校、计划、今日任务、课程掌握度、错题数 |
| GET | `/api/courses`、`/api/courses/{id}` | 课程列表 / 课程详情（资料、章节知识点、掌握度） |
| POST | `/api/materials/upload` | 上传课件教材，抽取知识点并自动出题（multipart） |
| GET | `/api/materials`、DELETE `/api/materials/{id}` | 资料列表 / 删除记录 |
| POST | `/api/plan/generate`、GET `/api/plans`、`/api/plans/{id}` | 生成与查看复习计划 |
| POST | `/api/plan-tasks/{id}/toggle` | 勾选任务完成 |
| POST | `/api/practice/start` | 按课程/知识点即时组练习卷并开考 |
| GET | `/api/mistakes`、POST `/api/mistakes/{qid}/master` | 错题本、标记掌握 |
| POST | `/api/export/outline`、`/api/export/mistakes` | 导出复习提纲 / 错题本 |
| POST | `/api/papers/{id}/start`、`/api/attempts/{id}/answer`、`/submit`、`/result` | 考试全流程 |
| POST | `/api/import/upload`、GET `/api/import/records` | 题库导入与记录 |
| POST | `/api/generate/paper`、`/report`、`/stats` | 智能组卷、学情报告、成绩分析 |
| GET | `/api/download/{export_id}` | 下载生成文件 |

接口文档：<http://127.0.0.1:8000/docs>

---

## 八、自测

```powershell
python tools/smoke_test.py http://127.0.0.1:8000
```

覆盖 13 步：登录 → 开考 → 答题 → 交卷 → 成绩 → 导入 4 个题库 → 智能组卷 → 报告/成绩表 → 上传讲义出知识点 →
生成计划 → 专项练习 → 错题本与掌握度 → 导出提纲与错题本 → 文件下载校验，全通过打印 `全部流程通过 ✅`。

---

## 九、版本与 GitHub

- v1.0：考试闭环 + 6 格式题库导入 + 智能组卷与学情报告
- v2.0：本校化 AI 复习完整链路（资料解析 → 知识点 → 自动出题 → 逐日计划 → 练习 → 掌握度/错题本 → 提纲与错题本导出）

推送到自己的仓库（首次配置一次即可）：

```powershell
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git branch -M main
git push -u origin main
```

之后每次改动：

```powershell
git add -A
git commit -m "feat: 说明这次改了什么"
git push
```

`.gitignore` 已排除 `data/`、`*.db`、`__pycache__`、`.venv`，因此数据库与上传文件不会进仓库（学生本机数据各自留存）。

---

## 十、常见问题

**上传讲义后提示“未抽取到有效内容”**：讲义需要成句的定义/描述（“……是指……”“……是……”），纯目录或纯图片型 PPT 抽不出文字；扫描版 PDF 需先 OCR。

**知识点太少或太碎**：引擎限制每份资料最多 40 个知识点，并过滤代词型术语；把讲义按章节拆成多份上传，效果更稳。

**导入题库提示“未识别到题目”**：检查每题是否有 `答案：`；或改用 Excel 模板导入。

**简答题分数偏低**：简答按关键词命中比例给分，把答案精简为 4~6 个核心关键词。

**想接真正的大模型**：`backend/knowledge.py` 的 `extract_definitions()`（知识点抽取）与 `questions_for_kp()`（出题）是唯一替换点，接 LLM 时保持返回结构不变即可，其余链路无需改动。

---

*本项目为教学与产品原型演示，页面校名与课程信息仅用于展示，不代表学校官方系统。*