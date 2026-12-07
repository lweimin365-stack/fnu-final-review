/* 阜阳师范大学学生期末考试平台 —— 前端逻辑 */
const TYPE_LABEL = { single: "单选题", multiple: "多选题", judge: "判断题", fill: "填空题", short: "简答题" };
const TYPE_ORDER = ["single", "multiple", "judge", "fill", "short"];

const state = {
  user: null,
  page: "hall",
  papers: [],
  courses: [],
  exam: null,
  timer: null,
};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function esc(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function sortOpts(opts) {
  return (opts || []).slice().sort((a, b) => String(a.key).localeCompare(String(b.key)));
}

function toast(msg, type = "") {
  const el = document.createElement("div");
  el.className = "toast " + type;
  el.textContent = msg;
  $("#toast").appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .3s"; }, 2400);
  setTimeout(() => el.remove(), 2800);
}

async function api(path, options = {}) {
  const opts = Object.assign({ headers: {} }, options);
  if (opts.body && !(opts.body instanceof FormData)) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  if (!res.ok) {
    if (res.status === 401) { showLogin(); }
    throw new Error((data && data.detail) || `请求失败（${res.status}）`);
  }
  return data;
}

function fmtDate(str) {
  if (!str) return "—";
  return String(str).replace("T", " ").slice(0, 16);
}

function fmtSize(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / 1024 / 1024).toFixed(2) + " MB";
}

/* ------------------------------------------------------------------ 登录 */
let authMode = "login";

function showLogin() {
  $("#login-view").classList.remove("hidden");
  $("#app-view").classList.add("hidden");
  $("#exam-view").classList.add("hidden");
  if (state.timer) { clearInterval(state.timer); state.timer = null; }
}

$("#switch-btn").addEventListener("click", () => {
  authMode = authMode === "login" ? "register" : "login";
  const isLogin = authMode === "login";
  $("#login-form").classList.toggle("hidden", !isLogin);
  $("#register-form").classList.toggle("hidden", isLogin);
  $("#auth-title").textContent = isLogin ? "登录考试平台" : "注册学生账号";
  $("#auth-tip").textContent = isLogin ? "使用学号和密码登录，继续你的期末复习" : "填写在校信息，注册后即可参加考试";
  $("#switch-text").textContent = isLogin ? "还没有账号？" : "已经有账号？";
  $("#switch-btn").textContent = isLogin ? "立即注册" : "返回登录";
});

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const student_no = $("#login-no").value.trim();
  const password = $("#login-pwd").value;
  if (!student_no || !password) return toast("请输入学号和密码", "err");
  try {
    const data = await api("/api/auth/login", { method: "POST", body: { student_no, password } });
    state.user = data.user;
    enterApp();
  } catch (err) { toast(err.message, "err"); }
});

$("#register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    student_no: $("#reg-no").value.trim(),
    name: $("#reg-name").value.trim(),
    major: $("#reg-major").value.trim(),
    class_name: $("#reg-class").value.trim(),
    password: $("#reg-pwd").value,
  };
  if (!payload.student_no || !payload.name || !payload.password) return toast("学号、姓名、密码为必填项", "err");
  try {
    const data = await api("/api/auth/register", { method: "POST", body: payload });
    state.user = data.user;
    toast("注册成功，已自动登录", "ok");
    enterApp();
  } catch (err) { toast(err.message, "err"); }
});

$("#logout-btn").addEventListener("click", async () => {
  try { await api("/api/auth/logout", { method: "POST" }); } catch (e) {}
  state.user = null;
  showLogin();
});

async function enterApp() {
  $("#login-view").classList.add("hidden");
  $("#app-view").classList.remove("hidden");
  $("#top-user").textContent = `${state.user.name} · ${state.user.student_no}`;
  $("#top-avatar").textContent = (state.user.name || "学")[0];
  await loadCourses();
  navigate("home");
}

async function loadCourses() {
  try { state.courses = await api("/api/courses"); } catch (e) { state.courses = []; }
}

/* ------------------------------------------------------------------ 导航 */
$$(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => navigate(btn.dataset.page));
});

function setActiveNav(page) {
  const map = { course: "courses", records: "hall" };
  const target = map[page] || page;
  $$(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === target));
}

function navigate(page, param) {
  state.page = page;
  setActiveNav(page);
  if (page === "home") renderHome();
  else if (page === "courses") renderCourses();
  else if (page === "course") renderCourseDetail(param);
  else if (page === "plan") renderPlan();
  else if (page === "mistakes") renderMistakes(param || 0);
  else if (page === "hall") renderHall();
  else if (page === "records") renderRecords();
  else if (page === "import") renderImport();
  else if (page === "generate") renderGenerate();
  else if (page === "profile") renderProfile();
}

/* ------------------------------------------------------------------ 今日复习 */
async function renderHome() {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载今日任务…</div>`;
  let data;
  try { data = await api("/api/home"); } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`;
    return;
  }
  const plan = data.plan;
  const tasks = data.today_tasks.map((t) => `
    <div class="task-item ${t.done ? "done" : ""}">
      <button class="task-check" data-task="${t.id}">${t.done ? "✓" : ""}</button>
      <div style="flex:1;min-width:0">
        <div class="task-title">${esc(t.title)}</div>
        <div class="hint">${esc(t.detail || "")}</div>
      </div>
      ${t.kind === "practice" ? `<button class="btn btn-sm" data-practice-kp="${t.kp_id}" data-course="${plan.course_id}" data-count="${t.question_count || 10}">开始练习</button>` : ""}
      ${t.kind === "mock" ? `<button class="btn btn-sm" id="go-mock">去模拟考</button>` : ""}
      ${t.kind === "review" ? `<button class="btn btn-sm btn-ghost" id="go-mistakes">打开错题本</button>` : ""}
    </div>`).join("");

  const courseCards = data.courses.map((c) => `
    <div class="course-card" data-course="${c.id}">
      <div class="row">
        <span class="tag">${esc(c.code || "")}</span>
        <span class="hint">${c.kp_count} 个知识点</span>
      </div>
      <h4>${esc(c.name)}</h4>
      <div class="desc">${esc(c.textbook || "暂无教材信息")}</div>
      <div class="progress ${c.mastery < 60 ? "low" : ""}"><i style="width:${Math.min(100, c.mastery)}%"></i></div>
      <div class="row" style="margin-top:8px">
        <span class="hint">掌握度 ${c.mastery}% · 已练 ${c.practiced_count}/${c.kp_count}</span>
        <span class="hint">${c.material_count} 份资料</span>
      </div>
    </div>`).join("");

  main.innerHTML = `
    <div class="page-head">
      <div>
        <h2>${esc((data.school && data.school.name) || "本校")} · 今日复习</h2>
        <p>${plan ? `${esc(plan.course)} 复习计划第 ${plan.today_index}/${plan.days} 天，距考试还有 ${Math.max(0, plan.days - plan.today_index)} 天` : "还没有进行中的计划，先到课程里生成一份复习计划"}</p>
      </div>
      <div class="actions">
        <button class="btn btn-ghost btn-sm" id="refresh-home">刷新</button>
        <button class="btn btn-sm" id="go-courses">选择课程</button>
      </div>
    </div>

    <div class="stat-grid">
      <div class="stat-card"><div class="label">在学课程</div><div class="value">${data.courses.length}<small>门</small></div><div class="foot">含教材与讲义知识点</div></div>
      <div class="stat-card"><div class="label">今日任务</div><div class="value">${data.today_tasks.filter((t) => !t.done).length}<small>项待完成</small></div><div class="foot">共 ${data.today_tasks.length} 项</div></div>
      <div class="stat-card"><div class="label">待攻克错题</div><div class="value">${data.mistake_count}<small>题</small></div><div class="foot">点开错题本逐题攻克</div></div>
      <div class="stat-card"><div class="label">平均掌握度</div><div class="value">${data.courses.length ? Math.round(data.courses.reduce((s, c) => s + (c.mastery || 0), 0) / data.courses.length) : 0}<small>%</small></div><div class="foot">按知识点练习结果计算</div></div>
    </div>

    <div class="card">
      <div class="card-head"><h3>今天要做的</h3><span class="sub">${plan ? "按计划自动生成" : "暂无计划"}</span></div>
      <div class="card-body">
        ${tasks || `<div class="empty"><span class="big">🗓</span>${plan ? "今天没有安排任务" : "去“我的课程”为某门课生成复习计划"}</div>`}
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>我的课程</h3><span class="sub">掌握度来自练习与模拟考</span></div>
      <div class="card-body"><div class="course-grid">${courseCards}</div></div>
    </div>`;

  $("#refresh-home").onclick = renderHome;
  $("#go-courses").onclick = () => navigate("courses");
  const mock = $("#go-mock"); if (mock) mock.onclick = () => navigate("hall");
  const mk = $("#go-mistakes"); if (mk) mk.onclick = () => navigate("mistakes");
  $$("[data-course]", main).forEach((el) => el.onclick = () => navigate("course", Number(el.dataset.course)));
  $$("[data-task]").forEach((b) => b.onclick = async () => {
    try { await api(`/api/plan-tasks/${b.dataset.task}/toggle`, { method: "POST" }); renderHome(); }
    catch (err) { toast(err.message, "err"); }
  });
  $$("[data-practice-kp]").forEach((b) => b.onclick = () => startPractice({
    course_id: Number(b.dataset.course), kp_id: Number(b.dataset.practiceKp), count: Number(b.dataset.count),
  }));
}

async function startPractice(body) {
  try {
    const data = await api("/api/practice/start", { method: "POST", body });
    toast(`已生成 ${data.question_count} 道专项练习`, "ok");
    openAttempt(data.attempt_id);
  } catch (err) { toast(err.message, "err"); }
}

/* ------------------------------------------------------------------ 我的课程 */
async function renderCourses() {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载课程…</div>`;
  let home;
  try { home = await api("/api/home"); } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return;
  }
  const cards = home.courses.map((c) => `
    <div class="course-card" data-course="${c.id}">
      <div class="row"><span class="tag">${esc(c.code || "")}</span><span class="hint">${esc(c.term || "")}</span></div>
      <h4>${esc(c.name)}</h4>
      <div class="desc">教材：${esc(c.textbook || "未填写")}　教师：${esc(c.teacher || "—")}</div>
      <div class="progress ${c.mastery < 60 ? "low" : ""}"><i style="width:${Math.min(100, c.mastery)}%"></i></div>
      <div class="row" style="margin-top:8px">
        <span class="hint">知识点 ${c.kp_count} 个 · 掌握度 ${c.mastery}%</span>
        <span class="hint">${c.material_count} 份资料 / ${c.question_count} 题</span>
      </div>
    </div>`).join("");
  main.innerHTML = `
    <div class="page-head"><div><h2>我的课程</h2><p>点进课程可上传课件、查看知识点掌握度并生成复习计划</p></div></div>
    <div class="card"><div class="card-body"><div class="course-grid">${cards}</div></div></div>`;
  $$("[data-course]", main).forEach((el) => el.onclick = () => navigate("course", Number(el.dataset.course)));
}

/* ------------------------------------------------------------------ 课程详情 */
async function renderCourseDetail(courseId) {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载课程资料…</div>`;
  let data;
  try { data = await api(`/api/courses/${courseId}`); } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return;
  }
  const c = data.course, stats = data.stats;
  const materials = data.materials.length ? data.materials.map((m) => `
    <tr>
      <td><b>${esc(m.filename)}</b><div class="muted">${esc(m.message || "")}</div></td>
      <td>${esc((m.file_type || "").toUpperCase())}</td>
      <td>${m.chars || 0} 字</td>
      <td>${m.knowledge_count || 0} 个知识点 / ${m.question_count || 0} 题</td>
      <td>${m.status === "parsed" ? `<span class="badge ok">已解析</span>` : `<span class="badge err">解析失败</span>`}</td>
      <td>${fmtDate(m.created_at)}</td>
    </tr>`).join("") : `<tr><td colspan="6"><div class="empty">还没有上传资料，上传课件后会自动拆解知识点</div></td></tr>`;

  const chapters = data.chapters.length ? data.chapters.map((ch) => `
    <div class="chapter">
      <div class="chapter-head">${esc(ch.chapter)}<span class="hint">${ch.items.length} 个知识点</span></div>
      ${ch.items.map((kp) => `
        <div class="kp-row">
          <div style="flex:1;min-width:0">
            <div class="kp-name">${esc(kp.name)}<span class="stars">${"★".repeat(kp.importance || 3)}</span></div>
            <div class="hint">${esc((kp.summary || "").slice(0, 88))}</div>
          </div>
          <div class="kp-mastery">
            ${kp.mastery === null ? `<span class="badge gray">未练习</span>`
              : `<span class="badge ${kp.mastery >= 80 ? "ok" : kp.mastery >= 50 ? "warn" : "err"}">掌握 ${kp.mastery}%</span>`}
            <button class="btn btn-sm btn-ghost" data-practice="${kp.id}">练这题点</button>
          </div>
        </div>`).join("")}
    </div>`).join("") : `<div class="empty"><span class="big">🧩</span>暂无知识点，先上传讲义或教材</div>`;

  main.innerHTML = `
    <div class="page-head">
      <div>
        <h2>${esc(c.name)}</h2>
        <p>${esc(c.textbook || "未填写教材")} · ${esc(c.term || "")} · 教师 ${esc(c.teacher || "—")}</p>
      </div>
      <div class="actions">
        <button class="btn btn-ghost btn-sm" id="back-courses">返回课程</button>
        <button class="btn btn-ghost btn-sm" id="export-outline">导出复习提纲</button>
        <button class="btn btn-sm" id="practice-course">随机练习</button>
      </div>
    </div>

    <div class="stat-grid">
      <div class="stat-card"><div class="label">知识点</div><div class="value">${stats.kp_total}<small>个</small></div><div class="foot">来自 ${data.materials.length} 份资料</div></div>
      <div class="stat-card"><div class="label">已练知识点</div><div class="value">${stats.practiced}<small>个</small></div><div class="foot">覆盖 ${stats.kp_total ? Math.round(stats.practiced / stats.kp_total * 100) : 0}%</div></div>
      <div class="stat-card"><div class="label">平均掌握度</div><div class="value">${stats.mastery}<small>%</small></div><div class="foot">按知识点正确率计算</div></div>
      <div class="stat-card"><div class="label">课程题库</div><div class="value">${stats.question_count}<small>题</small></div><div class="foot">含自动生成与导入</div></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><h3>上传课件 / 教材</h3><span class="sub">PPT、Word、PDF、TXT</span></div>
        <div class="card-body">
          <div class="dropzone" id="mat-dropzone">
            <div class="big">⬆</div>
            <div><b>点击选择文件</b>，或拖到这里</div>
            <p>上传后自动抽取章节与定义句，生成知识点与练习题</p>
            <input type="file" id="mat-file" class="hidden" accept=".txt,.md,.docx,.pptx,.pdf,.xlsx,.csv" />
          </div>
          <div class="row" style="margin-top:12px">
            <button class="btn" id="mat-upload" disabled>上传并解析</button>
            <span class="hint" id="mat-status"></span>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><h3>生成复习计划</h3><span class="sub">按考试日期排到每天</span></div>
        <div class="card-body">
          <div class="field"><label>考试日期</label><input type="date" id="plan-date" /></div>
          <div class="field"><label>每天可复习时长（分钟）</label><input type="number" id="plan-minutes" value="60" min="20" max="300" /></div>
          <button class="btn" id="plan-create">生成逐日计划</button>
          <div class="hint" style="margin-top:10px">
            ${data.plans.length ? `已生成 ${data.plans.length} 份计划，最近一份考试日期 ${esc(data.plans[0].exam_date || "—")}` : "尚未生成计划"}
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>课程资料留存</h3><span class="sub">原文件已入库，可追溯</span></div>
      <div class="card-body" style="padding:0">
        <table class="table">
          <thead><tr><th>文件</th><th>类型</th><th>字符数</th><th>解析结果</th><th>状态</th><th>上传时间</th></tr></thead>
          <tbody>${materials}</tbody>
        </table>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>知识点与掌握度</h3><span class="sub">按章节组织</span></div>
      <div class="card-body">${chapters}</div>
    </div>`;

  $("#back-courses").onclick = () => navigate("courses");
  $("#practice-course").onclick = () => startPractice({ course_id: courseId, count: 10 });
  $("#export-outline").onclick = async () => {
    try {
      const d = await api("/api/export/outline", { method: "POST", body: { course_id: courseId } });
      toast("复习提纲已生成", "ok");
      window.open(`/api/download/${d.export_id}`, "_blank");
    } catch (err) { toast(err.message, "err"); }
  };
  $$("[data-practice]").forEach((b) => b.onclick = (e) => {
    e.stopPropagation();
    startPractice({ course_id: courseId, kp_id: Number(b.dataset.practice), count: 8 });
  });

  const fileInput = $("#mat-file"), zone = $("#mat-dropzone");
  let file = null;
  zone.onclick = () => fileInput.click();
  fileInput.onchange = () => {
    file = fileInput.files[0] || null;
    $("#mat-upload").disabled = !file;
    $("#mat-status").textContent = file ? `已选择：${file.name}（${fmtSize(file.size)}）` : "";
  };
  zone.addEventListener("dragover", (e) => { e.preventDefault(); zone.classList.add("dragover"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("dragover"));
  zone.addEventListener("drop", (e) => {
    e.preventDefault(); zone.classList.remove("dragover");
    file = e.dataTransfer.files[0] || null;
    $("#mat-upload").disabled = !file;
    $("#mat-status").textContent = file ? `已选择：${file.name}` : "";
  });
  $("#mat-upload").onclick = async () => {
    if (!file) return;
    const btn = $("#mat-upload");
    btn.disabled = true; btn.textContent = "解析中…";
    const fd = new FormData();
    fd.append("file", file);
    fd.append("course_id", String(courseId));
    try {
      const d = await api("/api/materials/upload", { method: "POST", body: fd });
      if (d.ok) toast(`解析完成：${d.knowledge_count} 个知识点、${d.question_count} 道新题`, "ok");
      else toast(d.error || "未抽取到有效内容", "err");
      renderCourseDetail(courseId);
    } catch (err) {
      toast(err.message, "err");
      btn.disabled = false; btn.textContent = "上传并解析";
    }
  };

  $("#plan-create").onclick = async () => {
    const exam_date = $("#plan-date").value;
    if (!exam_date) return toast("请先选择考试日期", "err");
    try {
      await api("/api/plan/generate", { method: "POST",
        body: { course_id: courseId, exam_date, daily_minutes: Number($("#plan-minutes").value || 60) } });
      toast("复习计划已生成", "ok");
      navigate("plan");
    } catch (err) { toast(err.message, "err"); }
  };
}

/* ------------------------------------------------------------------ 复习计划 */
async function renderPlan(planId) {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载计划…</div>`;
  let plans = [];
  try { plans = await api("/api/plans"); } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return;
  }
  if (!plans.length) {
    main.innerHTML = `<div class="page-head"><div><h2>复习计划</h2><p>还没有计划。进入课程详情，选择考试日期即可生成逐日计划</p></div>
      <div class="actions"><button class="btn btn-sm" id="go-c">去选课程</button></div></div>`;
    $("#go-c").onclick = () => navigate("courses");
    return;
  }
  if (!planId) planId = (plans.find((p) => p.status === "active") || plans[0]).id;
  let data;
  try { data = await api(`/api/plans/${planId}`); } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return;
  }
  const plan = data.plan;
  const tabs = plans.map((p) => `<button class="chip ${p.id === planId ? "on" : ""}" data-plan="${p.id}">${esc(p.course)}${p.status === "active" ? "" : "（已完成）"}</button>`).join("");
  const days = data.days.map((d) => {
    const isToday = d.day_index === plan.today_index;
    const tasks = d.tasks.map((t) => `
      <div class="task-item ${t.done ? "done" : ""}">
        <button class="task-check" data-task="${t.id}">${t.done ? "✓" : ""}</button>
        <div style="flex:1;min-width:0">
          <div class="task-title">${esc(t.title)}</div>
          <div class="hint">${esc(t.detail || "")}</div>
        </div>
        ${t.kind === "practice" ? `<button class="btn btn-sm" data-practice-kp="${t.kp_id}" data-count="${t.question_count || 10}">练习</button>` : ""}
      </div>`).join("");
    return `
      <div class="day-block ${isToday ? "today" : ""}">
        <div class="day-head">第 ${d.day_index} 天 ${isToday ? `<span class="badge ok">今天</span>` : ""}
          <span class="hint">${d.day_index === plan.days ? "考前最后一天" : ""}</span></div>
        ${tasks}
      </div>`;
  }).join("");

  main.innerHTML = `
    <div class="page-head">
      <div><h2>复习计划</h2><p>${esc(plan.course)} · 考试日期 ${esc(plan.exam_date)} · 共 ${plan.days} 天 · 每天 ${plan.daily_minutes} 分钟</p></div>
      <div class="actions"><button class="btn btn-ghost btn-sm" id="plan-refresh">刷新</button></div>
    </div>
    <div class="row" style="margin-bottom:14px;flex-wrap:wrap;gap:8px">${tabs}</div>
    <div class="card"><div class="card-body">${days}</div></div>`;

  $("#plan-refresh").onclick = () => renderPlan(planId);
  $$("[data-plan]").forEach((b) => b.onclick = () => renderPlan(Number(b.dataset.plan)));
  $$("[data-task]").forEach((b) => b.onclick = async () => {
    try { await api(`/api/plan-tasks/${b.dataset.task}/toggle`, { method: "POST" }); renderPlan(planId); }
    catch (err) { toast(err.message, "err"); }
  });
  $$("[data-practice-kp]").forEach((b) => b.onclick = () => startPractice({
    course_id: plan.course_id, kp_id: Number(b.dataset.practiceKp), count: Number(b.dataset.count) || 10,
  }));
}

/* ------------------------------------------------------------------ 错题本 */
async function renderMistakes(courseId) {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载错题…</div>`;
  let rows = [], courses = [];
  try {
    [rows, courses] = await Promise.all([
      api(`/api/mistakes${courseId ? "?course_id=" + courseId : ""}`),
      api("/api/courses"),
    ]);
  } catch (err) { main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return; }

  const pending = rows.filter((r) => !r.mastered).length;
  const chips = `<button class="chip ${courseId ? "" : "on"}" data-mcourse="0">全部课程</button>` +
    courses.map((c) => `<button class="chip ${Number(courseId) === c.id ? "on" : ""}" data-mcourse="${c.id}">${esc(c.name)}</button>`).join("");

  const items = rows.map((r) => {
    const opts = sortOpts(r.options).map((o) => {
      const right = (r.answer || "").includes(o.key);
      return `<div class="${right ? "hit" : ""}">${esc(o.key)}. ${esc(o.text)}${right ? "　✓正确答案" : ""}</div>`;
    }).join("");
    const ans = r.type === "judge" ? (r.answer === "T" ? "正确" : "错误") : r.answer;
    return `
      <div class="q-review ${r.mastered ? "correct" : "wrong"}">
        <div class="head">
          <span class="no">${r.mastered ? "✓" : "✗"}</span>
          <div>${esc(r.stem)}<span class="q-type-tag">${TYPE_LABEL[r.type] || r.type} · 错 ${r.wrong} 次</span></div>
        </div>
        ${opts ? `<div class="opts">${opts}</div>` : ""}
        <div class="answer-line"><span class="right">正确答案：${esc(ans)}</span><span class="hint">${esc(r.course || "")} · ${esc(r.knowledge || "未标注知识点")}</span></div>
        ${r.analysis ? `<div class="analysis">解析：${esc(r.analysis)}</div>` : ""}
        <div class="row" style="margin-top:8px;justify-content:flex-end">
          <button class="btn btn-sm btn-ghost" data-master="${r.question_id}">${r.mastered ? "标记为未掌握" : "我已掌握"}</button>
        </div>
      </div>`;
  }).join("") || `<div class="empty"><span class="big">🎉</span>这个范围还没有错题</div>`;

  main.innerHTML = `
    <div class="page-head">
      <div><h2>错题本</h2><p>共 ${rows.length} 题错题，其中 ${pending} 题待攻克；连续答对后系统也会自动提升掌握度</p></div>
      <div class="actions">
        <button class="btn btn-sm" id="export-mistakes">导出错题本</button>
      </div>
    </div>
    <div class="row" style="margin-bottom:14px;flex-wrap:wrap;gap:8px">${chips}</div>
    <div class="card"><div class="card-body" style="padding-top:6px">${items}</div></div>`;

  $$("[data-mcourse]").forEach((b) => b.onclick = () => renderMistakes(Number(b.dataset.mcourse)));
  $$("[data-master]").forEach((b) => b.onclick = async () => {
    try { await api(`/api/mistakes/${b.dataset.master}/master`, { method: "POST" }); renderMistakes(courseId); }
    catch (err) { toast(err.message, "err"); }
  });
  $("#export-mistakes").onclick = async () => {
    try {
      const d = await api(`/api/export/mistakes${courseId ? "?course_id=" + courseId : ""}`, { method: "POST" });
      toast("错题本已生成", "ok");
      window.open(`/api/download/${d.export_id}`, "_blank");
    } catch (err) { toast(err.message, "err"); }
  };
}

/* ------------------------------------------------------------------ 考试大厅 */
async function renderHall() {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载考试信息…</div>`;
  let dash, papers;
  try {
    [dash, papers] = await Promise.all([api("/api/dashboard"), api("/api/papers")]);
  } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`;
    return;
  }
  state.papers = papers;

  const cards = papers.map((p) => {
    const submitted = p.attempts.filter((a) => a.status === "submitted");
    let badge = `<span class="badge gray">未参加</span>`;
    let action = `<button class="btn btn-sm" data-start="${p.id}">开始考试</button>`;
    if (p.ongoing_attempt_id) {
      badge = `<span class="badge warn">进行中</span>`;
      action = `<button class="btn btn-sm btn-gold" data-resume="${p.ongoing_attempt_id}">继续答题</button>`;
    } else if (submitted.length) {
      badge = `<span class="badge ok">最高 ${p.best_score} 分</span>`;
      const last = submitted[0];
      action = `<button class="btn btn-sm btn-ghost" data-result="${last.id}">查看解析</button>`;
    }
    return `
      <div class="paper-card">
        <div class="row"><span class="tag">${esc(p.course || "综合")}</span>${badge}</div>
        <h4>${esc(p.title)}</h4>
        <div class="desc">${esc(p.description || "该试卷由任课教师发布，请在规定时间内完成。")}</div>
        <div class="paper-meta">
          <div>题目<b>${p.question_count}</b> 道</div>
          <div>时长<b>${p.duration_min}</b> 分钟</div>
          <div>满分<b>${p.total_score}</b> 分</div>
        </div>
        <div class="foot">
          <span class="hint">${esc(p.teacher || "")}</span>
          ${action}
        </div>
      </div>`;
  }).join("");

  main.innerHTML = `
    <div class="page-head">
      <div>
        <h2>题库与考试</h2>
        <p>整套模拟考按真实时长计时，交卷即出分；成绩与解析长期留存</p>
      </div>
      <div class="actions">
        <button class="btn btn-ghost btn-sm" id="go-records">我的成绩</button>
        <button class="btn btn-ghost btn-sm" id="refresh-hall">刷新</button>
        <button class="btn btn-sm" id="go-import">导入题库</button>
      </div>
    </div>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="label">已完成考试</div>
        <div class="value">${dash.attempts}<small>场</small></div>
        <div class="foot">通过 ${dash.pass_count} 场</div>
      </div>
      <div class="stat-card">
        <div class="label">平均分</div>
        <div class="value">${dash.avg_score}<small>分</small></div>
        <div class="foot">最高分 ${dash.best_score} 分</div>
      </div>
      <div class="stat-card">
        <div class="label">已导入题库文件</div>
        <div class="value">${dash.import_count}<small>个</small></div>
        <div class="foot">累计解析 ${dash.parsed_questions} 题</div>
      </div>
      <div class="stat-card">
        <div class="label">平台题库总量</div>
        <div class="value">${dash.total_questions}<small>题</small></div>
        <div class="foot">含系统示例与个人导入</div>
      </div>
    </div>

    <div class="card">
      <div class="card-head">
        <h3>可参加的考试</h3>
        <span class="sub">共 ${papers.length} 套试卷</span>
      </div>
      <div class="card-body">
        <div class="paper-grid">${cards || `<div class="empty">暂无已发布的试卷</div>`}</div>
      </div>
    </div>`;

  $("#refresh-hall").onclick = renderHall;
  $("#go-import").onclick = () => navigate("import");
  $("#go-records").onclick = () => navigate("records");
  $$("[data-start]").forEach((b) => b.onclick = () => startExam(Number(b.dataset.start)));
  $$("[data-resume]").forEach((b) => b.onclick = () => openAttempt(Number(b.dataset.resume)));
  $$("[data-result]").forEach((b) => b.onclick = () => showResult(Number(b.dataset.result)));
}

async function startExam(paperId) {
  try {
    const data = await api(`/api/papers/${paperId}/start`, { method: "POST" });
    if (data.resumed) toast("已恢复上次未完成的考试");
    openAttempt(data.attempt_id);
  } catch (err) { toast(err.message, "err"); }
}

/* ------------------------------------------------------------------ 答题 */
async function openAttempt(attemptId) {
  let data;
  try { data = await api(`/api/attempts/${attemptId}`); } catch (err) { return toast(err.message, "err"); }
  if (data.attempt.status === "submitted") {
    toast("该场考试已结束，正在打开成绩");
    return showResult(attemptId);
  }
  state.exam = {
    id: attemptId,
    paper: data.paper,
    questions: data.questions,
    answers: {},
    index: 0,
    remaining: data.remaining,
    submitting: false,
  };
  data.questions.forEach((q) => { state.exam.answers[q.id] = q.saved_answer || ""; });

  $("#exam-view").classList.remove("hidden");
  $("#exam-title").textContent = data.paper.title;
  $("#exam-sub").textContent = `${data.paper.course || ""} · 共 ${data.questions.length} 题 · 满分 ${data.paper.total_score} 分`;
  renderExamQuestion();
  renderExamSheet();
  startTimer();
}

function startTimer() {
  if (state.timer) clearInterval(state.timer);
  updateTimer();
  state.timer = setInterval(() => {
    if (!state.exam) return clearInterval(state.timer);
    state.exam.remaining -= 1;
    updateTimer();
    if (state.exam.remaining <= 0) {
      clearInterval(state.timer);
      toast("考试时间到，正在自动交卷", "err");
      submitExam(true);
    }
  }, 1000);
}

function updateTimer() {
  if (!state.exam) return;
  const s = Math.max(0, state.exam.remaining);
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  const timer = $("#exam-timer");
  timer.textContent = `⏱ ${mm}:${ss}`;
  timer.classList.toggle("danger", s <= 300);
}

function renderExamQuestion() {
  const exam = state.exam;
  const q = exam.questions[exam.index];
  if (!q) return;
  const given = exam.answers[q.id] || "";
  let body = "";

  if (q.type === "single" || q.type === "multiple") {
    body = sortOpts(q.options).map((o) => {
      const picked = q.type === "single" ? given === o.key : given.includes(o.key);
      return `<div class="opt ${picked ? "sel" : ""}" data-key="${esc(o.key)}">
        <span class="k">${esc(o.key)}</span><span>${esc(o.text)}</span></div>`;
    }).join("");
    if (q.type === "multiple") body += `<div class="hint" style="margin-top:8px">多选题：可选多个选项，全对才得分</div>`;
  } else if (q.type === "judge") {
    body = [["T", "正确"], ["F", "错误"]].map(([k, t]) => `
      <div class="opt ${given === k ? "sel" : ""}" data-key="${k}">
        <span class="k">${k === "T" ? "√" : "×"}</span><span>${t}</span></div>`).join("");
  } else if (q.type === "fill") {
    body = `<input class="answer" id="fill-input" placeholder="请填写答案" value="${esc(given)}" />`;
  } else {
    body = `<textarea class="answer" id="short-input" placeholder="请作答，系统将按关键知识点自动评分">${esc(given)}</textarea>`;
  }

  $("#exam-question").innerHTML = `
    <div class="q-index">第 ${exam.index + 1} 题 / 共 ${exam.questions.length} 题</div>
    <div class="q-stem">${esc(q.stem)}
      <span class="q-type-tag">${TYPE_LABEL[q.type] || q.type} · ${q.score} 分</span>
    </div>
    <div class="q-body">${body}</div>
    <div class="exam-nav">
      <button class="btn btn-ghost btn-sm" id="prev-q" ${exam.index === 0 ? "disabled" : ""}>上一题</button>
      <button class="btn btn-sm" id="next-q" ${exam.index === exam.questions.length - 1 ? "disabled" : ""}>下一题</button>
    </div>`;

  $$(".opt", $("#exam-question")).forEach((el) => {
    el.onclick = () => {
      const key = el.dataset.key;
      if (q.type === "multiple") {
        let set = (exam.answers[q.id] || "").split("").filter(Boolean);
        if (set.includes(key)) set = set.filter((k) => k !== key);
        else set.push(key);
        exam.answers[q.id] = set.sort().join("");
      } else {
        exam.answers[q.id] = key;
      }
      saveAnswer(q.id, exam.answers[q.id]);
      renderExamQuestion();
      renderExamSheet();
    };
  });

  const fill = $("#fill-input");
  if (fill) fill.oninput = () => {
    exam.answers[q.id] = fill.value;
    saveAnswer(q.id, fill.value, true);
    renderExamSheet();
  };
  const short = $("#short-input");
  if (short) short.oninput = () => {
    exam.answers[q.id] = short.value;
    saveAnswer(q.id, short.value, true);
    renderExamSheet();
  };

  $("#prev-q").onclick = () => { exam.index = Math.max(0, exam.index - 1); renderExamQuestion(); renderExamSheet(); };
  $("#next-q").onclick = () => { exam.index = Math.min(exam.questions.length - 1, exam.index + 1); renderExamQuestion(); renderExamSheet(); };
}

let saveTimer = null;
function saveAnswer(questionId, answer, debounce = false) {
  const exam = state.exam;
  if (!exam) return;
  if (debounce) {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => saveAnswer(questionId, answer, false), 500);
    return;
  }
  api(`/api/attempts/${exam.id}/answer`, { method: "POST", body: { question_id: questionId, answer } })
    .catch((err) => console.warn(err));
}

function renderExamSheet() {
  const exam = state.exam;
  if (!exam) return;
  const answered = exam.questions.filter((q) => (exam.answers[q.id] || "").trim() !== "").length;
  $("#exam-progress").textContent = `${answered} / ${exam.questions.length}`;
  $("#exam-sheet").innerHTML = exam.questions.map((q, i) => {
    const done = (exam.answers[q.id] || "").trim() !== "";
    const cls = i === exam.index ? "cur" : (done ? "done" : "");
    return `<button class="${cls}" data-idx="${i}">${i + 1}</button>`;
  }).join("");
  $$("#exam-sheet button").forEach((b) => {
    b.onclick = () => { exam.index = Number(b.dataset.idx); renderExamQuestion(); renderExamSheet(); };
  });
}

$("#exam-quit").onclick = async () => {
  const ok = await confirmDialog("退出考试", "退出后本次作答会保留，可从考试大厅“继续答题”恢复。确定退出吗？");
  if (!ok) return;
  closeExam();
};

$("#exam-submit").onclick = async () => {
  const exam = state.exam;
  const unanswered = exam.questions.filter((q) => (exam.answers[q.id] || "").trim() === "").length;
  const msg = unanswered > 0
    ? `还有 ${unanswered} 题未作答，交卷后不可修改。确定交卷吗？`
    : "确定交卷吗？交卷后将立即判分并不可修改。";
  const ok = await confirmDialog("交卷确认", msg);
  if (!ok) return;
  submitExam(false);
};

async function submitExam(auto) {
  const exam = state.exam;
  if (!exam || exam.submitting) return;
  exam.submitting = true;
  $("#exam-submit").disabled = true;
  try {
    await api(`/api/attempts/${exam.id}/submit`, { method: "POST" });
    toast(auto ? "已自动交卷" : "交卷成功，正在生成成绩", "ok");
    const id = exam.id;
    closeExam();
    showResult(id);
  } catch (err) {
    toast(err.message, "err");
    exam.submitting = false;
    $("#exam-submit").disabled = false;
  }
}

function closeExam() {
  if (state.timer) { clearInterval(state.timer); state.timer = null; }
  state.exam = null;
  $("#exam-view").classList.add("hidden");
}

/* ------------------------------------------------------------------ 成绩详情 */
async function showResult(attemptId) {
  setActiveNav("records");
  $("#main").innerHTML = `<div class="empty"><span class="big">📄</span>正在生成成绩单…</div>`;
  let res;
  try { res = await api(`/api/attempts/${attemptId}/result`); } catch (err) {
    $("#main").innerHTML = `<div class="empty">${esc(err.message)}</div>`;
    return;
  }
  const a = res.attempt, p = res.paper;
  const rate = Math.round((a.score / p.total_score) * 1000) / 10;
  const pass = a.score >= p.pass_score;

  const typeBars = res.type_stats.map((t) => `
    <div class="bar-row">
      <span>${TYPE_LABEL[t.type] || t.type}</span>
      <div class="progress ${t.rate < 60 ? "low" : ""}"><i style="width:${Math.min(100, t.rate)}%"></i></div>
      <span class="val">${t.got}/${t.full}（${t.rate}%）</span>
    </div>`).join("");

  const knowledge = res.knowledge_stats.length
    ? res.knowledge_stats.map((k) => `<span class="badge ${k.rate >= 80 ? "ok" : k.rate >= 60 ? "warn" : "err"}" style="margin:0 6px 6px 0">${esc(k.knowledge)} ${k.rate}%</span>`).join("")
    : `<span class="hint">题目未标注知识点</span>`;

  const review = res.questions.map((q, i) => {
    const full = parseFloat(q.got_score) >= parseFloat(q.full_score) * 0.999;
    let optsHtml = "";
    if (q.options && q.options.length) {
      const mine = (q.user_answer || "").split("");
      optsHtml = `<div class="opts">${sortOpts(q.options).map((o) => {
        const isRight = q.answer.includes(o.key);
        const isMine = mine.includes(o.key);
        const cls = isRight ? "hit" : (isMine ? "miss" : "");
        return `<div class="${cls}">${esc(o.key)}. ${esc(o.text)}${isRight ? "　✓正确答案" : ""}${isMine && !isRight ? "　✗你的选择" : ""}</div>`;
      }).join("")}</div>`;
    }
    let ansText = q.answer;
    if (q.type === "judge") ansText = q.answer === "T" ? "正确" : "错误";
    let mineText = q.user_answer || "未作答";
    if (q.type === "judge") mineText = q.user_answer === "T" ? "正确" : (q.user_answer === "F" ? "错误" : "未作答");
    return `
      <div class="q-review ${full ? "correct" : "wrong"}">
        <div class="head">
          <span class="no">${full ? "✓" : "✗"}</span>
          <div>${esc(q.stem)}<span class="q-type-tag">${TYPE_LABEL[q.type]} · ${q.got_score}/${q.full_score} 分</span></div>
        </div>
        ${optsHtml}
        <div class="answer-line">
          <span class="mine">你的作答：${esc(mineText)}</span>
          <span class="right">正确答案：${esc(ansText)}</span>
        </div>
        ${q.analysis ? `<div class="analysis">解析：${esc(q.analysis)}</div>` : ""}
      </div>`;
  }).join("");

  $("#main").innerHTML = `
    <div class="page-head">
      <div>
        <h2>成绩详情</h2>
        <p>${esc(res.paper.course || "")} · ${esc(p.title)}</p>
      </div>
      <div class="actions">
        <button class="btn btn-ghost btn-sm" id="back-records">返回列表</button>
        <button class="btn btn-sm" id="export-report">导出学情报告</button>
      </div>
    </div>

    <div class="score-hero">
      <div>
        <div class="num">${a.score}<small>/ ${p.total_score}</small></div>
        <div class="label">${pass ? "恭喜通过本次考试" : "未达及格线，继续加油"} · 得分率 ${rate}%</div>
      </div>
      <div class="score-meta">
        <div><span>及格线</span><b>${p.pass_score} 分</b></div>
        <div><span>用时</span><b>${Math.round((a.time_used || 0) / 60)} 分钟</b></div>
        <div><span>错题数</span><b>${res.wrong_count} 题</b></div>
      </div>
    </div>

    <div class="grid-2" style="margin-top:16px">
      <div class="card">
        <div class="card-head"><h3>题型得分</h3><span class="sub">按题型统计</span></div>
        <div class="card-body">${typeBars || `<span class="hint">暂无数据</span>`}</div>
      </div>
      <div class="card">
        <div class="card-head"><h3>知识点掌握</h3><span class="sub">由高到低</span></div>
        <div class="card-body">
          <div>${knowledge}</div>
          <div class="hint" style="margin-top:10px">复习建议：</div>
          <ul style="margin-left:18px;font-size:13px;color:#4a5a6d;line-height:1.9">
            ${res.suggestions.map((s) => `<li>${esc(s)}</li>`).join("")}
          </ul>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>逐题解析</h3><span class="sub">答对 ${res.questions.length - res.wrong_count} 题 / 共 ${res.questions.length} 题</span></div>
      <div class="card-body" style="padding-top:6px">${review}</div>
    </div>`;

  $("#back-records").onclick = () => navigate("records");
  $("#export-report").onclick = async () => {
    try {
      const data = await api("/api/generate/report", { method: "POST", body: { attempt_id: attemptId } });
      toast("报告已生成，开始下载", "ok");
      window.open(`/api/download/${data.export_id}`, "_blank");
    } catch (err) { toast(err.message, "err"); }
  };
}

/* ------------------------------------------------------------------ 成绩记录 */
async function renderRecords() {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载成绩…</div>`;
  let rows;
  try { rows = await api("/api/records"); } catch (err) {
    main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return;
  }
  const submitted = rows.filter((r) => r.status === "submitted");
  const avg = submitted.length ? (submitted.reduce((s, r) => s + r.score, 0) / submitted.length).toFixed(1) : "0.0";

  const body = rows.length ? rows.map((r) => {
    const pass = r.score >= r.pass_score;
    return `<tr>
      <td><b>${esc(r.title)}</b><div class="muted">${esc(r.course || "")}</div></td>
      <td>${fmtDate(r.submitted_at || r.started_at)}</td>
      <td>${r.time_used ? Math.round(r.time_used / 60) + " 分钟" : "—"}</td>
      <td>${r.status === "submitted" ? `<b>${r.score}</b> / ${r.total_score}` : `<span class="badge warn">进行中</span>`}</td>
      <td>${r.status === "submitted" ? (pass ? `<span class="badge ok">及格</span>` : `<span class="badge err">未及格</span>`) : "—"}</td>
      <td>${r.status === "submitted"
        ? `<button class="btn btn-sm btn-ghost" data-result="${r.id}">查看解析</button>`
        : `<button class="btn btn-sm" data-resume="${r.id}">继续答题</button>`}</td>
    </tr>`;
  }).join("") : `<tr><td colspan="6"><div class="empty"><span class="big">📭</span>还没有考试记录，去考试大厅试试吧</div></td></tr>`;

  main.innerHTML = `
    <div class="page-head">
      <div><h2>我的成绩</h2><p>共 ${rows.length} 场考试记录，平均分 ${avg}</p></div>
      <div class="actions">
        <button class="btn btn-ghost btn-sm" id="export-stats">导出成绩分析 Excel</button>
        <button class="btn btn-sm" id="export-report-all">生成学情报告</button>
      </div>
    </div>
    <div class="card">
      <div class="card-head"><h3>考试记录</h3><span class="sub">按时间倒序</span></div>
      <div class="card-body" style="padding:0">
        <table class="table">
          <thead><tr><th>考试</th><th>交卷时间</th><th>用时</th><th>成绩</th><th>结果</th><th>操作</th></tr></thead>
          <tbody>${body}</tbody>
        </table>
      </div>
    </div>`;

  $$("[data-result]").forEach((b) => b.onclick = () => showResult(Number(b.dataset.result)));
  $$("[data-resume]").forEach((b) => b.onclick = () => openAttempt(Number(b.dataset.resume)));

  $("#export-report-all").onclick = async () => {
    try {
      const data = await api("/api/generate/report", { method: "POST", body: {} });
      toast("学情报告已生成", "ok");
      window.open(`/api/download/${data.export_id}`, "_blank");
    } catch (err) { toast(err.message, "err"); }
  };
  $("#export-stats").onclick = async () => {
    try {
      const data = await api("/api/generate/stats", { method: "POST" });
      toast("成绩分析表已生成", "ok");
      window.open(`/api/download/${data.export_id}`, "_blank");
    } catch (err) { toast(err.message, "err"); }
  };
}

/* ------------------------------------------------------------------ 题库导入 */
async function renderImport() {
  const main = $("#main");
  main.innerHTML = `<div class="empty"><span class="big">⏳</span>正在加载导入记录…</div>`;
  await loadCourses();
  let records = [], banks = [];
  try {
    [records, banks] = await Promise.all([api("/api/import/records"), api("/api/banks")]);
  } catch (err) { main.innerHTML = `<div class="empty">${esc(err.message)}</div>`; return; }

  const courseOptions = state.courses.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join("");

  const recordRows = records.length ? records.map((r) => {
    const statusMap = {
      success: `<span class="badge ok">解析成功</span>`,
      failed: `<span class="badge err">解析失败</span>`,
      empty: `<span class="badge warn">未识别到题目</span>`,
      parsing: `<span class="badge gray">解析中</span>`,
    };
    return `<tr>
      <td><b>${esc(r.filename)}</b><div class="muted">${esc(r.message || "")}</div></td>
      <td>${esc((r.file_type || "").toUpperCase())}</td>
      <td>${fmtSize(r.size_bytes)}</td>
      <td>${r.parsed_count || 0} 题</td>
      <td>${esc(r.course || "—")}</td>
      <td>${statusMap[r.status] || r.status}</td>
      <td>${fmtDate(r.created_at)}</td>
      <td class="row" style="gap:6px">
        <button class="btn btn-sm btn-ghost" data-download="${r.id}">原文件</button>
        ${r.parsed_count ? `<button class="btn btn-sm btn-ghost" data-view="${r.id}">查看题目</button>` : ""}
      </td>
    </tr>`;
  }).join("") : `<tr><td colspan="8"><div class="empty"><span class="big">📂</span>还没有导入过文件</div></td></tr>`;

  const bankRows = banks.map((b) => `<tr>
      <td>${esc(b.name)}</td>
      <td>${esc(b.course || "—")}</td>
      <td>${b.count} 题</td>
      <td>${fmtDate(b.created_at)}</td>
    </tr>`).join("") || `<tr><td colspan="4"><div class="empty">暂无题库</div></td></tr>`;

  main.innerHTML = `
    <div class="page-head">
      <div><h2>题库导入</h2><p>上传课件或题库文件，解析后的题目进入题库，原始文件完整留存可随时下载</p></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><h3>上传题库文件</h3><span class="sub">单文件不超过 30MB</span></div>
        <div class="card-body">
          <div class="dropzone" id="dropzone">
            <div class="big">⬆</div>
            <div><b>点击选择文件</b>，或把文件拖到这里</div>
            <p>支持 Word、PPT、Excel、CSV、PDF、TXT</p>
            <input type="file" id="file-input" class="hidden" accept=".txt,.md,.docx,.pptx,.xlsx,.xlsm,.csv,.pdf" />
          </div>
          <div class="row" style="margin-top:14px;gap:12px">
            <div class="field" style="flex:1;margin:0">
              <label>归入课程</label>
              <select id="import-course">
                <option value="">按文件名自动匹配</option>
                ${courseOptions}
              </select>
            </div>
            <div class="field" style="flex:1;margin:0">
              <label>题库名称（可选）</label>
              <input type="text" id="import-bank-name" placeholder="如：C语言 第5章练习" />
            </div>
          </div>
          <div class="row" style="margin-top:14px">
            <button class="btn" id="upload-btn" disabled>开始上传并解析</button>
            <span class="hint" id="upload-status"></span>
          </div>
          <div class="format-tips">
            <span>.docx</span><span>.pptx</span><span>.xlsx</span><span>.csv</span><span>.pdf</span><span>.txt</span>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-head"><h3>题库文件格式约定</h3><span class="sub">文本类文件通用</span></div>
        <div class="card-body">
          <div class="code-block">1. 冯·诺依曼计算机的核心思想是（ ）【单选题】
A. 存储程序和程序控制
B. 并行处理
C. 分布式计算
D. 云端存储
答案：A
解析：程序和数据一样存放在存储器中。
分值：6
知识点：计算机体系结构</div>
          <div class="hint" style="margin-top:12px">
            · 题型可在题干后用【单选题】标注，不标注时系统按选项和答案自动推断；<br />
            · Excel 表格请使用表头：题型、题干、选项A~E、答案、解析、分值、知识点；<br />
            · 判断题答案可写“对/错”“正确/错误”或 T/F；多选题答案写 ABD 即可。
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>导入记录</h3><span class="sub">原文件均已留存，可随时下载</span></div>
      <div class="card-body" style="padding:0">
        <table class="table">
          <thead><tr><th>文件</th><th>类型</th><th>大小</th><th>解析题数</th><th>课程</th><th>状态</th><th>导入时间</th><th>操作</th></tr></thead>
          <tbody>${recordRows}</tbody>
        </table>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>我的题库</h3><span class="sub">共 ${banks.length} 个题库</span></div>
      <div class="card-body" style="padding:0">
        <table class="table">
          <thead><tr><th>题库名称</th><th>课程</th><th>题目数</th><th>创建时间</th></tr></thead>
          <tbody>${bankRows}</tbody>
        </table>
      </div>
    </div>`;

  bindUpload();
  $$("[data-download]").forEach((b) => b.onclick = () => window.open(`/api/import/${b.dataset.download}/download`, "_blank"));
  $$("[data-view]").forEach((b) => b.onclick = () => showImportedQuestions(Number(b.dataset.view)));
}

function bindUpload() {
  const input = $("#file-input");
  const zone = $("#dropzone");
  let file = null;
  const setStatus = (txt) => { $("#upload-status").textContent = txt; };
  const pick = (f) => {
    file = f;
    $("#upload-btn").disabled = !file;
    setStatus(file ? `已选择：${file.name}（${fmtSize(file.size)}）` : "");
  };
  zone.onclick = () => input.click();
  input.onchange = () => { if (input.files[0]) pick(input.files[0]); };
  ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => {
    e.preventDefault(); zone.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, (e) => {
    e.preventDefault(); zone.classList.remove("dragover");
  }));
  zone.addEventListener("drop", (e) => {
    if (e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]);
  });
  $("#upload-btn").onclick = async () => {
    if (!file) return;
    const btn = $("#upload-btn");
    btn.disabled = true;
    btn.textContent = "解析中，请稍候…";
    const fd = new FormData();
    fd.append("file", file);
    const cid = $("#import-course").value;
    if (cid) fd.append("course_id", cid);
    const bankName = $("#import-bank-name").value.trim();
    if (bankName) fd.append("bank_name", bankName);
    try {
      const data = await api("/api/import/upload", { method: "POST", body: fd });
      if (data.ok) toast(`解析成功，导入 ${data.parsed} 道题（${data.course}）`, "ok");
      else toast(data.message || "未解析到题目", "err");
      setTimeout(renderImport, 300);
    } catch (err) {
      toast(err.message, "err");
      btn.disabled = false;
      btn.textContent = "开始上传并解析";
    }
  };
}

async function showImportedQuestions(importId) {
  try {
    const rows = await api(`/api/import/${importId}/questions`);
    const html = rows.map((q, i) => `
      <div style="padding:10px 0;border-bottom:1px solid #f2f5f9">
        <div style="font-size:13.5px;line-height:1.75"><b>${i + 1}.</b> ${esc(q.stem)}
          <span class="q-type-tag">${TYPE_LABEL[q.type] || q.type}</span></div>
        ${q.options.length ? `<div class="hint" style="margin-top:4px">${q.options.map((o) => `${esc(o.key)}. ${esc(o.text)}`).join("　")}</div>` : ""}
        <div class="hint" style="margin-top:4px">答案：${esc(q.answer)}　${q.analysis ? "解析：" + esc(q.analysis).slice(0, 80) : ""}</div>
      </div>`).join("") || `<div class="empty">没有题目</div>`;
    openModal("导入的题目", html, `<button class="btn btn-ghost" onclick="closeModal()">关闭</button>`);
  } catch (err) { toast(err.message, "err"); }
}

/* ------------------------------------------------------------------ 智能生成 */
async function renderGenerate() {
  const main = $("#main");
  await loadCourses();
  let exports = [];
  try { exports = await api("/api/exports"); } catch (e) { exports = []; }

  const courseOptions = state.courses.map((c) =>
    `<option value="${c.id}">${esc(c.name)}（${c.question_count} 题）</option>`).join("");

  main.innerHTML = `
    <div class="page-head">
      <div><h2>智能生成</h2><p>按条件从题库自动组卷，或根据答题数据生成可下载的复习报告与成绩分析表</p></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-head"><h3>智能组卷</h3><span class="sub">导出 Word 试卷（含答案解析）</span></div>
        <div class="card-body">
          <div class="field">
            <label>选择课程</label>
            <select id="gen-course"><option value="">全部课程题库</option>${courseOptions}</select>
          </div>
          <div class="field">
            <label>试卷名称</label>
            <input type="text" id="gen-title" value="期末冲刺模拟卷" />
          </div>
          <div class="row" style="gap:12px">
            ${TYPE_ORDER.map((t) => `
              <div class="field" style="flex:1;margin:0;min-width:88px">
                <label>${TYPE_LABEL[t]}</label>
                <input type="number" min="0" max="50" value="${({ single: 5, multiple: 2, judge: 3, fill: 2, short: 1 })[t]}" id="gen-${t}" />
              </div>`).join("")}
          </div>
          <div class="field" style="margin-top:14px">
            <label>考试时长（分钟）</label>
            <input type="number" id="gen-duration" value="90" min="10" max="240" />
          </div>
          <label class="row" style="gap:8px;font-size:13px;color:#4a5a6d">
            <input type="checkbox" id="gen-save" /> 同时发布为可在线考试的试卷
          </label>
          <div class="row" style="margin-top:16px">
            <button class="btn" id="gen-paper-btn">生成试卷</button>
            <span class="hint" id="gen-status"></span>
          </div>
          <div id="gen-preview" style="margin-top:16px"></div>
        </div>
      </div>

      <div class="card">
        <div class="card-head"><h3>学习数据导出</h3><span class="sub">基于你的答题记录生成</span></div>
        <div class="card-body">
          <div class="row" style="gap:12px;align-items:stretch">
            <div style="flex:1;border:1px solid var(--line);border-radius:12px;padding:16px">
              <div style="font-size:14px;font-weight:600;color:var(--navy)">学情分析报告</div>
              <div class="hint" style="margin:6px 0 12px">成绩概览、题型得分率、知识点掌握、错题解析与复习建议（Word）</div>
              <button class="btn btn-sm" id="gen-report">生成报告</button>
            </div>
            <div style="flex:1;border:1px solid var(--line);border-radius:12px;padding:16px">
              <div style="font-size:14px;font-weight:600;color:var(--navy)">成绩分析表</div>
              <div class="hint" style="margin:6px 0 12px">历次成绩明细、题型与知识点正确率统计（Excel）</div>
              <button class="btn btn-sm" id="gen-stats">生成表格</button>
            </div>
          </div>
          <div class="hint" style="margin-top:18px;background:#f7f9fc;border-radius:10px;padding:14px">
            所有生成的文件都会记录在下方“生成记录”中，可重复下载；导入的题库与课件原文件同样长期留存于数据库与本地存储目录。
          </div>
          <div style="margin-top:16px;border-top:1px dashed var(--line);padding-top:14px">
            <div style="font-size:14px;font-weight:600;color:var(--navy);margin-bottom:8px">复习资料导出</div>
            <div class="field" style="margin-bottom:10px">
              <label>选择课程</label>
              <select id="exp-course">${courseOptions}</select>
            </div>
            <div class="row" style="gap:10px">
              <button class="btn btn-sm" id="exp-outline">导出复习提纲</button>
              <button class="btn btn-sm btn-ghost" id="exp-mistakes">导出错题本</button>
            </div>
            <div class="hint" style="margin-top:8px">提纲按“章节 → 知识点 → 掌握度”组织；错题本含题干、选项、答案解析与错误次数。</div>
          </div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="card-head"><h3>生成记录</h3><span class="sub">最近 ${exports.length} 条</span></div>
      <div class="card-body" style="padding:0">
        <table class="table">
          <thead><tr><th>文件名称</th><th>类型</th><th>生成时间</th><th>操作</th></tr></thead>
          <tbody>${exports.length ? exports.map((e) => `
            <tr>
              <td>${esc(e.filename)}</td>
              <td><span class="badge gray">${esc(e.kind)}</span></td>
              <td class="muted">${fmtDate(e.created_at)}</td>
              <td><button class="btn btn-sm btn-ghost" data-dl="${e.id}">下载</button></td>
            </tr>`).join("") : `<tr><td colspan="4"><div class="empty">还没有生成记录</div></td></tr>`}
          </tbody>
        </table>
      </div>
    </div>`;

  $$("[data-dl]").forEach((b) => b.onclick = () => window.open(`/api/download/${b.dataset.dl}`, "_blank"));

  $("#gen-paper-btn").onclick = async () => {
    const counts = {};
    TYPE_ORDER.forEach((t) => { counts[t] = Number($(`#gen-${t}`).value || 0); });
    if (!Object.values(counts).some((v) => v > 0)) return toast("请至少设置一种题型的题量", "err");
    const btn = $("#gen-paper-btn");
    btn.disabled = true;
    $("#gen-status").textContent = "正在组卷…";
    try {
      const data = await api("/api/generate/paper", {
        method: "POST",
        body: {
          course_id: $("#gen-course").value ? Number($("#gen-course").value) : null,
          title: $("#gen-title").value.trim() || "期末模拟卷",
          duration: Number($("#gen-duration").value || 90),
          counts,
          save_as_paper: $("#gen-save").checked,
        },
      });
      toast(`已生成 ${data.count} 道题的试卷`, "ok");
      $("#gen-status").textContent = "";
      $("#gen-preview").innerHTML = `
        <div class="hint">试卷已生成：<b>${esc(data.filename)}</b></div>
        <div class="row" style="margin-top:8px">
          <button class="btn btn-sm" id="dl-paper">下载试卷</button>
          ${data.paper_id ? `<button class="btn btn-sm btn-ghost" id="go-exam">去考试</button>` : ""}
        </div>
        <div class="hint" style="margin-top:10px">题目构成：${data.questions.map((q) => `${TYPE_LABEL[q.type]}${q.score}分`).join(" · ").slice(0, 160)}…</div>`;
      $("#dl-paper").onclick = () => window.open(`/api/download/${data.export_id}`, "_blank");
      if (data.paper_id) $("#go-exam").onclick = () => navigate("hall");
      setTimeout(renderGenerate, 600);
    } catch (err) {
      toast(err.message, "err");
      $("#gen-status").textContent = "";
    } finally {
      btn.disabled = false;
    }
  };

  $("#gen-report").onclick = async () => {
    try {
      const data = await api("/api/generate/report", { method: "POST", body: {} });
      toast("学情报告已生成", "ok");
      window.open(`/api/download/${data.export_id}`, "_blank");
      setTimeout(renderGenerate, 800);
    } catch (err) { toast(err.message, "err"); }
  };
  $("#gen-stats").onclick = async () => {
    try {
      const data = await api("/api/generate/stats", { method: "POST" });
      toast("成绩分析表已生成", "ok");
      window.open(`/api/download/${data.export_id}`, "_blank");
      setTimeout(renderGenerate, 800);
    } catch (err) { toast(err.message, "err"); }
  };
  $("#exp-outline").onclick = async () => {
    const cid = $("#exp-course").value;
    if (!cid) return toast("请先选择课程", "err");
    try {
      const d = await api("/api/export/outline", { method: "POST", body: { course_id: Number(cid) } });
      toast("复习提纲已生成", "ok");
      window.open(`/api/download/${d.export_id}`, "_blank");
      setTimeout(renderGenerate, 800);
    } catch (err) { toast(err.message, "err"); }
  };
  $("#exp-mistakes").onclick = async () => {
    const cid = $("#exp-course").value;
    try {
      const d = await api(`/api/export/mistakes${cid ? "?course_id=" + cid : ""}`, { method: "POST" });
      toast("错题本已生成", "ok");
      window.open(`/api/download/${d.export_id}`, "_blank");
      setTimeout(renderGenerate, 800);
    } catch (err) { toast(err.message, "err"); }
  };
}

/* ------------------------------------------------------------------ 个人中心 */
async function renderProfile() {
  const main = $("#main");
  let dash = null;
  try { dash = await api("/api/dashboard"); } catch (e) {}
  const u = state.user;
  main.innerHTML = `
    <div class="page-head"><div><h2>个人中心</h2><p>账号信息与学习数据概览</p></div></div>
    <div class="grid-2">
      <div class="card">
        <div class="card-head"><h3>基本信息</h3></div>
        <div class="card-body">
          <table class="table">
            <tbody>
              <tr><td class="muted" style="width:96px">姓名</td><td><b>${esc(u.name)}</b></td></tr>
              <tr><td class="muted">学号</td><td>${esc(u.student_no)}</td></tr>
              <tr><td class="muted">学院</td><td>${esc(u.college || "—")}</td></tr>
              <tr><td class="muted">专业</td><td>${esc(u.major || "—")}</td></tr>
              <tr><td class="muted">班级</td><td>${esc(u.class_name || "—")}</td></tr>
            </tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <div class="card-head"><h3>学习数据</h3></div>
        <div class="card-body">
          <div class="bar-row"><span>已完成考试</span><div class="progress"><i style="width:${Math.min(100, (dash?.attempts || 0) * 10)}%"></i></div><span class="val">${dash?.attempts || 0} 场</span></div>
          <div class="bar-row"><span>平均分</span><div class="progress"><i style="width:${Math.min(100, dash?.avg_score || 0)}%"></i></div><span class="val">${dash?.avg_score || 0} 分</span></div>
          <div class="bar-row"><span>导入文件</span><div class="progress"><i style="width:${Math.min(100, (dash?.import_count || 0) * 20)}%"></i></div><span class="val">${dash?.import_count || 0} 个</span></div>
          <div class="bar-row"><span>解析题目</span><div class="progress"><i style="width:${Math.min(100, (dash?.parsed_questions || 0) / 2)}%"></i></div><span class="val">${dash?.parsed_questions || 0} 题</span></div>
          <div class="hint" style="margin-top:14px">数据全部保存在本机 data/exam.db，导入的原始文件保存在 data/uploads 目录。</div>
        </div>
      </div>
    </div>`;
}

/* ------------------------------------------------------------------ 弹窗 */
function openModal(title, bodyHtml, footHtml = "") {
  const root = $("#modal-root");
  root.innerHTML = `
    <div class="modal-mask" id="modal-mask">
      <div class="modal">
        <div class="modal-head"><h3>${esc(title)}</h3><button id="modal-close">✕</button></div>
        <div class="modal-body">${bodyHtml}</div>
        ${footHtml ? `<div class="modal-foot">${footHtml}</div>` : ""}
      </div>
    </div>`;
  $("#modal-close").onclick = closeModal;
  $("#modal-mask").onclick = (e) => { if (e.target.id === "modal-mask") closeModal(); };
}

function closeModal() { $("#modal-root").innerHTML = ""; }

function confirmDialog(title, message) {
  return new Promise((resolve) => {
    openModal(title, `<div style="font-size:14px;line-height:1.8;color:#3c4c60">${esc(message)}</div>`,
      `<button class="btn btn-ghost" id="cf-cancel">取消</button>
       <button class="btn" id="cf-ok">确定</button>`);
    $("#cf-cancel").onclick = () => { closeModal(); resolve(false); };
    $("#cf-ok").onclick = () => { closeModal(); resolve(true); };
  });
}

/* ------------------------------------------------------------------ 启动 */
(async function boot() {
  try {
    const user = await api("/api/me");
    state.user = user;
    await enterApp();
  } catch (e) {
    showLogin();
  }
})();
