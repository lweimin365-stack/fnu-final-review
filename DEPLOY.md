# 部署说明（把平台变成公网可访问的动态站）

平台是 **FastAPI + SQLite + 原生前端** 的完整动态站，任何支持 Docker 或 Python 的托管平台都能直接跑。
仓库已内置 `Dockerfile`、`render.yaml`、`.dockerignore`，端口与数据目录都走环境变量：

| 环境变量 | 作用 | 默认值 |
| --- | --- | --- |
| `PORT` | 监听端口（平台会自动注入） | `8000` |
| `DATA_DIR` | 数据库与上传文件的存放目录 | 项目下 `data/` |
| `EXAM_PORT` | 本地 `run.py` 启动时的端口 | `8000` |

---

## 方案一：Render（推荐，免费额度可用）

1. 打开 <https://render.com>，用 GitHub 账号登录
2. 右上 **New → Blueprint**，选择仓库 `fnu-final-review`
3. Render 自动读到 `render.yaml`，点 **Apply**
4. 等 2~3 分钟构建完成，得到形如 `https://fnu-final-review.onrender.com` 的公网地址

**注意事项**

- 免费实例 15 分钟无访问会休眠，下次打开需等待约 30 秒冷启动；
- 免费实例没有持久磁盘，**服务重启后数据库会回到初始种子数据**（上传的课件与做题记录会丢）；
- 要长期留存数据：升级到 Starter 并挂载 Disk（Mount Path 填 `/app/data`），或把 `DATA_DIR` 指向持久卷。

## 方案二：Railway / Fly.io / 自有服务器

```bash
# 任意支持 Docker 的平台，构建并运行即可
docker build -t fnu-final-review .
docker run -p 8000:8000 -v $(pwd)/data:/app/data fnu-final-review
```

云服务器上跑长驻服务（含持久化）：

```bash
docker run -d --restart=always -p 80:8000 \
  -e DATA_DIR=/app/data -v /srv/fnu/data:/app/data \
  --name fnu-final-review fnu-final-review
```

## 方案三：临时公网演示（不改代码）

用内网穿透把本机 8011 端口临时暴露出去，适合当面演示：

```powershell
# 需要先安装 cloudflared
cloudflared tunnel --url http://127.0.0.1:8011
```

终端会打印一个 `https://xxx.trycloudflare.com` 地址，关闭终端即失效。

---

## 部署后自检

```bash
curl https://<你的域名>/health
# {"ok":true,"time":"...","db":"/app/data/exam.db"}
```

打开首页 → 用 `2021115071 / 123456` 登录 → 我的课程 → 课程详情 → 上传课件 → 生成计划，全链路可用即部署成功。

## 说明

- SQLite 适合单实例、小规模（一个学校、几百名学生的量级）；并发写入很高时建议换 PostgreSQL；
- 免费实例的休眠与临时磁盘是平台限制，不是代码问题，正式给学生用建议至少挂持久磁盘；
- 上传文件默认 30MB 上限，如需放开改 `backend/main.py` 的 `MAX_UPLOAD`。