# 阜阳师范大学 · 本校化 AI 期末复习（微信小程序端）

小程序端只是「换一层皮」：它复用项目里同一套 FastAPI 后端与 SQLite 数据库，
所以网页端上传的资料、练过的题、错题掌握度，在小程序里看到的是同一份数据。

## 一、准备后端

```bash
# 在项目根目录 D:\学校学习\1207大学生期末考
pip install -r requirements.txt
python run.py            # 默认 http://127.0.0.1:8000
```

- 想固定 8011 端口：`python tools/serve_dev.py`（本仓库自带的开发启动脚本）。
- 演示账号：学号 `2021115071`，密码 `123456`。
- 小程序走 Bearer Token 鉴权，登录成功后后端返回 `token`，小程序存进 Storage；
  网页端仍用 Cookie，两套互不影响。

## 二、改一处配置

打开 `miniprogram/config.js`：

```js
const BASE_URL = 'http://127.0.0.1:8011';   // 改成你自己的后端地址
```

- **开发者工具模拟器**：`http://127.0.0.1:端口` 即可。
- **真机预览**：手机连不到电脑的 `127.0.0.1`，要换成电脑的局域网 IP，
  例如 `http://192.168.1.20:8011`，并保证手机和电脑同一 Wi-Fi、电脑防火墙放行该端口。
- **正式发布**：必须是已备案的 HTTPS 域名（微信要求），HTTP 与 IP 地址都不能上线。

## 三、用微信开发者工具打开

1. 打开「微信开发者工具」→ 导入项目 → 目录选 `D:\学校学习\1207大学生期末考\miniprogram`。
2. AppID：仓库存的是 `touristappid`（游客模式），只够本地看界面；
   要真机预览/上传，把 `project.config.json` 里的 `appid` 换成你自己的小程序 AppID。
3. 详情 → 本地设置 → 勾选 **「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」**，
   否则本地 HTTP 请求会被拦。
4. 编译后从登录页开始：可点「使用演示账号」一键登录。

## 四、页面结构

| 页面 | 路径 | 作用 |
| --- | --- | --- |
| 登录/注册 | `pages/login` | 学号+密码登录，或注册新账号 |
| 今日复习 | `pages/home` | 今日任务、距考试天数、课程掌握度、错题入口 |
| 我的课程 | `pages/courses` | 课程列表 |
| 课程详情 | `pages/course` | 上传课件/教材/真题、生成计划、按知识点练、导出提纲 |
| 复习计划 | `pages/plan` | 逐日任务勾选、跳转专项练习 |
| 错题本 | `pages/mistakes` | 按课程筛选、标记掌握、导出错题本 |
| 答题 | `pages/quiz` | 单选/多选/判断/填空/简答、答题卡、倒计时自动交卷 |
| 成绩 | `pages/result` | 总分、得分率、逐题对错与解析、再练一组 |
| 我的 | `pages/me` | 个人信息、学习数据、导出提纲/错题本、退出登录 |

tabBar 五项：今日复习 / 我的课程 / 复习计划 / 错题本 / 我的。

## 五、接口对照（都与网页端共用）

| 小程序动作 | 接口 |
| --- | --- |
| 登录 / 注册 / 退出 | `POST /api/auth/login`、`/api/auth/register`、`/api/auth/logout` |
| 首页聚合 | `GET /api/home` |
| 课程详情 | `GET /api/courses/{id}` |
| 上传资料（PPT/Word/PDF/TXT/Excel） | `POST /api/materials/upload`（multipart，字段 `file` + `course_id`） |
| 生成计划 / 计划列表 / 计划详情 | `POST /api/plan/generate`、`GET /api/plans`、`/api/plans/{id}` |
| 勾选任务 | `POST /api/plan-tasks/{id}/toggle` |
| 开练 / 取题 / 存答案 / 交卷 / 成绩 | `/api/practice/start`、`GET /api/attempts/{id}`、`POST /api/attempts/{id}/answer`、`/submit`、`GET /result` |
| 错题本 / 标记掌握 | `GET /api/mistakes`、`POST /api/mistakes/{qid}/master` |
| 导出提纲 / 错题本 / 下载 | `POST /api/export/outline`、`/api/export/mistakes`、`GET /api/download/{export_id}` |

导出文件走 `wx.downloadFile`（带 `Authorization` 头）再 `wx.openDocument`，
在微信里直接预览 Word，右上角可转发或保存。

## 六、常见问题

- **登录提示网络异常**：后端没启动，或 `BASE_URL` 写错，或没勾「不校验合法域名」。
- **真机上传文件失败**：真机只能从微信聊天记录里选文件（`wx.chooseMessageFile`），
  先把课件发到「文件传输助手」，再在小程序里选。
- **导出的 Word 打不开**：`wx.openDocument` 需要文件后缀能被识别，导出的是 `.docx`，正常可预览。
- **换了手机/清了缓存要重新登录**：Token 存在本地 Storage，清缓存就会丢。