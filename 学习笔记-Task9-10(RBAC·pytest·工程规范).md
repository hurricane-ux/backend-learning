# FastAPI 后端工程化进阶 —— 学习笔记（Task 9 ~ Task 10 & 工程规范）

> 从“归属权校验”升级到“角色权限（RBAC）+ `pytest` 自动化验收 + 命名与 Git 规范”，正式完成后端底座闭环，准备切入 Agent 阶段  
> 本阶段涉及文件：`app/database.py`、`app/auth.py`、`app/schemas.py`、`app/main.py`、`tests/test_api.py`

---

## 一、常用命令速查

```powershell
# 启动 FastAPI 后端
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload

# 启动前端静态服务
.\venv\Scripts\python.exe -m http.server 5500 --directory frontend

# 运行 pytest 自动化测试
.\venv\Scripts\python.exe -m pytest -v

# 将测试账号 Yu 提拔为 admin（PowerShell 5.1 安全写法，不用 \"）
.\venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('scores.db'); c.execute('UPDATE users SET role=? WHERE username=?', ('admin', 'Yu')); c.commit(); print(c.execute('SELECT id,username,role FROM users').fetchall()); c.close()"
```

---

## 二、Task 9：RBAC（基于角色的访问控制）

### 1. 为什么要从 Owner-only 升级到 RBAC？
- **Owner-only（归属权校验）**：适合“用户自己的数据”（删自己评论、改自己头像/地址）。
- **RBAC（基于角色）**：适合游戏排行榜等**不应由普通玩家随意修改/删除**的数据——只有管理员（`role="admin"`）才能修正或删除异常分数。

### 2. 核心改造点
1. **`users` 表加 `role` 列**：`role TEXT NOT NULL DEFAULT 'user'`。
2. **防垂直越权**：`UserRegister` **绝不接收 `role` 字段**，注册永远默认 `'user'`。
3. **JWT Payload 带上 `role`**：`create_access_token(user_id, username, role)`；`get_current_user` 解析并返回 `{"id": ..., "username": ..., "role": ...}`。
4. **嵌套依赖门卫 `require_admin`**：
   ```python
   def require_admin(current_user: dict = Depends(get_current_user)):
       if current_user["role"] != "admin":
           raise HTTPException(status_code=403, detail="仅管理员可操作")
       return current_user
   ```
5. **`PATCH /score/{score_id}` 和 `DELETE /score/{score_id}`**：
   - 把 `Depends(get_current_user)` 换成 `Depends(require_admin)`。
   - 删掉旧的 `if row["user_id"] != current_user["id"]:`（否则管理员删别人分数也会被自己拦住！）。

### 3. 真实工程里的管理员管理 & JWT 降权坑
- **第 1 个超管怎么来？** 启动时通过 `.env` + Seed 初始化脚本创建，或运维审批脚本执行一次。
- **第 2、3 个管理员怎么来？** 管理后台网页调用受 `Depends(require_admin)` 保护的接口（如 `PATCH /users/{id}/role`），并记录审计日志。
- **JWT 降权滞后坑**：只信 JWT 里的 `role` 时，管理员被降级成 `'user'` 后，旧 Token 在到期前依然拥有 admin 权限 → 严格系统会在 `require_admin` 里**再查一次数据库 / Redis** 确认最新角色。

---

## 三、非网页客户端，Token 存在哪？

不管什么平台，核心规律不变：**找安全的地方存起来 → 请求头带上 `Authorization: Bearer <token>`**。

| 客户端类型 | Token 常见存放位置 |
|---|---|
| Python 脚本 / 小游戏（如 `fish_game.py`） | 内存变量（`self.token`）；需免登录则存受限本地配置文件 |
| 手机 App（iOS / Android） | 系统加密保险箱（iOS **Keychain** / Android **Keystore**） |
| 桌面软件 / CLI（如 Git、VS Code） | 系统凭据管理器（Windows 凭据管理器 / macOS 钥匙串） |
| 后端调后端 / AI Agent 调工具 | 固定密钥放 `.env` / 密钥服务；用户态 Token 仅放当前请求内存上下文 |

---

## 四、Task 10：`pytest` + `TestClient` 自动化验收测试

### 1. 安装依赖
```powershell
.\venv\Scripts\python.exe -m pip install pytest httpx
```

### 2. 两条测试铁律
- **隔离真库**：用 `pytest` 自带的 `tmp_path` 创建临时 SQLite 文件，跑完不影响 `scores.db`。
- **免起服务**：`TestClient(app)` 直接在内存里模拟发送 HTTP 请求。

### 3. 核心 fixture 与 4 条已全绿用例（`4 passed in 1.66s`）
- `test_health`：`GET /health` → `200` + `{"status": "ok"}`
- `test_register_and_duplicate`：首次注册 `201`，重复注册 `409`
- `test_submit_score_without_token`：未带 Token 调 `POST /score` → `401 / 403`
- `test_rbac_delete_score`：普通用户 `Bob` 删分数 `403` → `Yu` 升 `admin` 重登后删 `200` → 再删同一 `id` 返回 `404`

---

## 五、本阶段踩坑自查表

| 现象 / 报错 | 原因 | 正确做法 |
|---|---|---|
| PowerShell `-c` 里 `\"` 报 `SyntaxError` | PowerShell 5.1 不按 `\` 转义双引号 | 改用 `?` 参数化 SQL + 单引号，避免嵌套 `\"` |
| 已经是 `admin` 了，删别人分数仍报 `403` | `main.py` 里残留了旧的 Owner-only `row["user_id"] != current_user["id"]` 检查 | 删除旧归属判断，只留 `require_admin` + `404` |
| `pytest` 提示 `collected 0 items` | 文件放在 `app/test.py`（路径和文件名都不对） | 移到 `tests/test_api.py`（必须 **`test_`** 开头） |
| `assert resp.json() == {"status": "OK"}` 失败 | 返回值是小写 `"ok"`，断言区分大小写 | `{"status": "ok"}` |
| `assert resp.status_code == (401.403)` 失败 | 小数点误写 + 集合判断要用 `in` | `assert resp.status_code in (401, 403)` |
| `resp2.toekn` / `KeyError: 'score_id'` | 要用 `.json()["键名"]`；`POST /score` 返回的键是 `"id"` | `resp2.json()["access_token"]`、`resp3.json()["id"]` |
| `f"Bearer{token}"` / `headers` 塞进 `json={}` | 少空格、参数位置放错 | `f"Bearer {token}"`；`headers=headers` 作为独立参数传入 |
| `resp8` 没过到 `404` | `DELETE` 请求漏传 `headers=headers1` | 传入管理员 `headers=headers1` |
| `post("register")` / `"UPTATE"` | 漏前导斜杠 / SQL 拼写错误 | `"/register"`、`"UPDATE"` |

---

## 六、文件命名与 Git 工程规范

### 1. 路径与命名
- 斜杠 `/` 表示目录层级：`app/auth.py` = `app` 文件夹里的 `auth.py`；`tests/test_api.py` = `tests` 文件夹里的 `test_api.py`。
- 文件夹名全小写、无后缀（`app/`、`tests/`、`frontend/`）。
- Python 文件名**全小写 + 下划线 + 必带 `.py`**（避免空格和中文，如 `tool_use.py`）。
- VS Code 新建根目录文件时，先点击左侧列表最下方空白处取消选中 `app`；输入文件名时不要自带 `app\`。

### 2. `git diff` 与 Commit Message
- **`git diff`**：逐行对比改动（`-` 红色删掉的旧行，`+` 绿色新增的新行）；提交前自查，也是 Code Review 的核心载体。
- **Commit 公式**：`<类型>: <一句话说清做了什么>`（一次 commit 尽量只做一件事）
  - `feat:` 新增功能（如 `feat: 实现 RBAC 管理员门卫 require_admin`）
  - `fix:` 修 Bug（如 `fix: 调整 PATCH/DELETE 为先查记录再操作`）
  - `test:` 补测试（如 `test: 新增认证与 RBAC 的 pytest 自动化测试`）
  - `docs:` 写笔记/文档（如 `docs: 整理 Task9-10 学习笔记`）
  - `refactor:` 重构结构（不改功能）

---

## 七、明天出发：Agent 阶段 4 步路线

1. **Agent Task 1**：新建 `agent/` 目录，用 `.env` + **DeepSeek 原生 Function Calling（`tools`）** 跑通工具循环（告别硬编码 key 和手猜 JSON）。
2. **Agent Task 2**：把 **FastAPI 排行榜后端**接成 Agent 的真实工具（查榜、查成绩、带 RBAC 权限的管理操作）。
3. **Agent Task 3**：加上工程护栏（最大步数防死循环、工具报错回传自纠错、调用日志、高危操作人工确认 Human-in-the-loop）。
4. **Agent Task 4**：给 Agent 包一层 FastAPI `/chat` 接口并接入前端页面，做成完整的排行榜 AI 助手。
