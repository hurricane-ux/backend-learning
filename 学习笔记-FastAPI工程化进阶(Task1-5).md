# FastAPI 后端工程化进阶 —— 学习笔记（Task 1 ~ Task 5）

> 从“能跑的单文件脚本”升级到“结构清晰、有校验、有日志、有异常兜底、接通真实游戏分数”的规范后端底座  
> 当前代码目录：`app/`（`__init__.py`、`database.py`、`schemas.py`、`main.py`） · 配置文件：`.env` · 客户端：`fish_game.py`

---

## 一、整体进化对比 & 启动命令

以前所有代码挤在 `score.py` 里，现在按职责拆成标准项目结构：

```text
python-learning-2/
├── .env                # 环境变量（数据库路径、秘钥等，绝不上传 Git）
├── .gitignore          # 忽略 venv/、.env、*.db 等文件
├── fish_game.py        # 钓鱼小游戏客户端（已接入真实动态分数 + 超时保护）
└── app/
    ├── __init__.py     # 标记 app 是一个 Python 包
    ├── database.py     # 读 .env 配置、建表 init_db()、连接依赖 get_db()
    ├── schemas.py      # Pydantic 输入/输出数据模型
    └── main.py         # 日志配置、lifespan、全局异常处理、接口路由
```

**新版启动命令（在 `python-learning-2` 目录下运行）：**

```powershell
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

- `app.main:app` 表示：`app` 文件夹里的 `main.py` 文件里的 `app = FastAPI(...)` 实例。
- 调试页：`http://127.0.0.1:8000/docs`

---

## 二、Task 1：接口契约（Pydantic `Field` + `response_model`）

后端第一原则：**永远不要信任前端传来的数据，也不要随意把内部字段吐给前端。**

1. **入口安检：`Field(...)` 边界校验**
   ```python
   class ScoreIn(BaseModel):
       name: str = Field(..., min_length=1, max_length=10, description="玩家昵称")
       score: int = Field(..., ge=0, le=1000, description="单局得分")
   ```
   - 第一个参数写 `...` 表示**必填**；写具体数值（如 `Query(10, ...)`）表示**默认值**。
   - `ge` = 大于等于（`>=`），`le` = 小于等于（`<=`）。不合法的请求会被 FastAPI 自动拦下返回 **`422`**，根本进不到数据库。

2. **出口安检：`response_model` 的 4 大作用**
   - **自动过滤敏感字段（防泄密）**：比如模型只写 `id` 和 `username`，就算返回了带 `password_hash` 的整行数据，FastAPI 也会自动剥离多余字段。
   - **生成精准 `/docs` 文档**：让前端/调用方清楚知道返回的每个字段和类型。
   - **防止自己写错返回结构**：字段名拼错或少字段时后端会立刻报错提醒。
   - **为 Agent 开发铺路**：保证以后作为 Agent Tool 调用时，输出结构稳定可预期。

3. **健康检查接口 `GET /health`**
   - 返回 `{"status": "ok"}`，用于部署上线后确认服务是否存活。

---

## 三、Task 2：依赖注入与数据库连接管理（`Depends` + `yield`）

1. **为什么告别全局单连接 `conn`？**
   - 以前在文件顶层写一个全局 `conn`，所有请求共用，并发容易冲突或锁表；只开不关还会导致：
     1. **文件句柄/内存泄露**（请求多了报 `Too many open files`）；
     2. **SQLite 锁死**（`database is locked`）；
     3. **Windows 下文件被死死占用**（删不掉也备份不了）；
     4. 以后换正式数据库（PostgreSQL/MySQL）会把有限的连接池打满导致全站瘫痪。

2. **`Depends(get_db)` 是怎么回事？**
   - **依赖**：接口干活前必须先拿到的资源（如数据库连接 `db`、当前登录用户 `user`）。
   - **注入**：不在接口函数里自己 `connect/close`，而是在参数里声明 `db: sqlite3.Connection = Depends(get_db)`（注意 **`get_db` 不加括号**），让 FastAPI 在进接口前自动准备好并塞进来。

3. **`try / yield / finally` 慢动作执行顺序**
   ```python
   def get_db():
       conn = sqlite3.connect(DB_PATH, check_same_thread=False)
       conn.row_factory = sqlite3.Row  # 让行数据支持按列名取值 & dict(row)
       try:
           yield conn    # ① 把连接借给接口，并暂停在这里
       finally:
           conn.close()  # ② 无论接口正常返回还是半路崩溃，必走这里关连接
   ```
   - `check_same_thread=False`：避免 FastAPI 线程池调度切换线程时触发 SQLite 跨线程检查报错，同时每个请求仍拥有**独立**连接。

---

## 四、Task 3：表结构升级 + 完整 CRUD 与分页

1. **主键 `id` 与时间 `created_at`**
   ```sql
   CREATE TABLE IF NOT EXISTS scores (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       name TEXT NOT NULL,
       score INTEGER NOT NULL,
       created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
   )
   ```
   - **`AUTOINCREMENT` 删掉的 `id` 永不再复用**：`id` 是终身唯一身份证，不是“行号”或“排名”。如果复用删掉的 `id`，历史日志和关联记录会张冠李戴。
   - **`CURRENT_TIMESTAMP`**：默认存 UTC 时间（比北京时间慢 8 小时）。
   - 修改/删除（`PATCH /score/{score_id}`、`DELETE /score/{score_id}`）**必须按唯一 `id` 定位**，不能按 `name`。

2. **`cur` 游标回执单的 3 个常用属性**
   - `cur = db.execute(...)` 返回的不是纯数据，而是本次 SQL 的回执单：
     - `SELECT` 查数据：`cur.fetchall()` / `cur.fetchone()`
     - `INSERT` 增数据：`cur.lastrowid`（拿到新生成的 `id`）
     - `UPDATE` / `DELETE` 改删数据：`cur.rowcount`（看真正影响了几行）
   - **`if cur.rowcount == 0:`**：说明数据库里没有这个 `id`，主动 `raise HTTPException(status_code=404, ...)` 返回 `404`（新建成功则返回 `status_code=201`）。

3. **分页查询与第二排序键**
   ```sql
   SELECT id, name, score, created_at FROM scores
   ORDER BY score DESC, id ASC LIMIT ? OFFSET ?
   ```
   - 用 `Query(10, ge=1, le=50)` 和 `Query(0, ge=0)` 接收 URL 参数 `?limit=10&offset=0`。
   - 加上 `, id ASC` 作为第二排序条件，防止同分记录翻页时顺序乱跳。
   - `[dict(row) for row in rows]`：配合 `sqlite3.Row` 直接把每行转成字典。

---

## 五、Task 4：三大工程防护（`lifespan` + `logging` + 全局异常处理）

1. **`lifespan` 生命周期管理**
   ```python
   @asynccontextmanager
   async def lifespan(app: FastAPI):
       init_db()                     # yield 之前：开机时跑一次
       logger.info("数据库初始化完成，服务启动")
       yield
       logger.info("服务正在关闭")     # yield 之后：Ctrl+C 关服时跑一次
   ```
   - 对比记住：`get_db` 的 `yield` 管**单次请求**；`lifespan` 的 `yield` 管**整个服务从开机到关机**。
   - **`async` 异步概念**：`async def` 遇到 `await`（如等待数据库网络/大模型回复）时可以先让出时间去服务其他请求。`lifespan` 按 FastAPI 规范写 `async def`；而操作 `sqlite3` 的接口故意保留普通 `def`，让 FastAPI 自动放进线程池跑，避免阻塞主循环。

2. **标准日志 `logging`**
   - `logger = logging.getLogger("score_api")` 中的 `"score_api"` **不是文件**，只是给日志器起的名字标签（加了 `%(name)s` 就能在终端看到它）。
   - 级别区分：`logger.info(...)` 记录正常业务；`logger.warning(...)` 记录 404 等警告；`logger.exception(...)` 在异常时自动打印完整 Python 堆栈。

3. **全局 500 兜底**
   ```python
   @app.exception_handler(Exception)
   def global_exception_handler(request: Request, exc: Exception):
       logger.exception("请求 %s %s 发生未处理异常", request.method, request.url.path)
       return JSONResponse(status_code=500, content={"detail": "服务器内部错误，请稍后重试"})
   ```
   - `request.url.path` 只取路径部分（如 `/leaderboard`），日志干净且不泄露查询参数。
   - 目的：**把完整报错留在自己的终端里排查，给前端返回安全整齐的 JSON，绝不把内部堆栈暴露给外部。**

---

## 六、Task 5：环境变量安全与客户端联调

1. **`.env` + `python-dotenv` + `.gitignore`**
   - 用 `load_dotenv()` + `os.getenv("DB_PATH", "scores.db")` 从 `.env` 读取配置（后面存放 `JWT_SECRET`、`API_KEY` 同理）。
   - 在 `.gitignore` 中加入 `.env` 和 `*.db`，防止秘钥和本地测试库泄露到代码仓库。

2. **`fish_game.py` 真分数联调与网络保护**
   ```python
   self.score = fish["difficulty"] * fish["length"]
   try:
       requests.post(
           "http://127.0.0.1:8000/score",
           json={"name": name, "score": self.score},
           timeout=2,
       )
   except requests.RequestException as e:
       print("提交分数失败:", e)
   ```
   - 永远给外部 HTTP 请求加 `timeout` 和 `try ... except`，保证后端没启动或网络卡顿时游戏不会闪退。

---

## 七、本阶段亲手踩过的经典坑（自查清单）

| 现象 / 报错 | 真正原因 | 正确做法 |
|---|---|---|
| 终端报 `无法将“xxx”项识别为 cmdlet` | 把 Python 代码误粘贴到 PowerShell 终端运行了 | 终端只跑 `uvicorn` 等命令，代码写在编辑器保存 |
| `AttributeError: ... 'coonect'` / `UPTADA` / `DELETE FORM` | 关键字拼写错误 | Traceback **从下往上读**；遇到 500 立刻看 `uvicorn` 终端 |
| `DELETE` 报参数类型错误 | 单元素元组写成 `(score_id)` | Python 单元素元组必须加逗号：`(score_id,)` |
| 日志把 `%s` 和变量名当纯文本打出 | 把变量也包进双引号里了 | 变量写在引号**外面**：`logger.info("id=%s", cur.lastrowid)` |
| 改了建表 SQL 但新列查不到 | `CREATE TABLE IF NOT EXISTS` 不会修改旧表结构 | 开发期删掉旧 `.db` 重启重建（生产环境用迁移工具） |
| `from app.database` 找不到模块 | 新建文件漏了 `.py` 后缀，或 VS Code 重命名带 `\` 套娃建了多层 `app\` | 确认文件名有 `.py`，重命名时不带目录前缀 |
