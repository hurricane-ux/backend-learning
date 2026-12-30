# FastAPI 后端工程化进阶 —— 学习笔记（Task 8 & 前后端联调）

> 从“只能区分你是谁（401）”升级到“防止越权（403）+ 真正跑通浏览器网页 ↔ FastAPI 后端完整链路”  
> 本阶段涉及文件：`app/database.py`、`app/schemas.py`、`app/main.py`、`frontend/index.html`

---

## 一、双终端启动命令

```powershell
# 终端 1：启动 FastAPI 后端（8000 端口）
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload

# 终端 2：启动前端静态服务（5500 端口）
.\venv\Scripts\python.exe -m http.server 5500 --directory frontend
```

- 前端页面：`http://127.0.0.1:5500`
- 后端文档：`http://127.0.0.1:8000/docs`
- 修改了建表 SQL 后记得先删旧库重建：`Remove-Item -ErrorAction SilentlyContinue scores.db`

---

## 二、Task 8：认证（401）vs 授权（403）vs 不存在（404）

| 状态码 | 含义 | 典型场景 |
|---|---|---|
| **`401 Unauthorized`** | 你是谁没搞清 | 没带 Token / Token 被篡改 / Token 已过期 |
| **`403 Forbidden`** | 知道你是谁，但没权限 | Bob 登录了，想改/删 Yu 的分数（**水平越权**） |
| **`404 Not Found`** | 数据压根不存在 | 删一个不存在的 `score_id=999` |

### 1. 防越权核心铁律
> **身份永远从后端验过签的 `current_user` 里取，绝不相信客户端 JSON 传来的 `name` 或 `user_id`！**

- `database.py`：`scores` 表新增 `user_id INTEGER NOT NULL`。
- `schemas.py`：`ScoreIn` 删掉 `name`，只保留 `score`。
- `main.py`：
  - `POST /score`：写入 `(current_user["id"], current_user["username"], t.score)`。
  - `PATCH /score/{score_id}` 和 `DELETE /score/{score_id}`：**必须先查归属，再改删！**
    1. `row = db.execute("SELECT user_id FROM scores WHERE id = ?", (score_id,)).fetchone()`
    2. `row is None` → 抛 **`404`**
    3. `row["user_id"] != current_user["id"]` → 抛 **`403`**
    4. 都通过后，再执行 `UPDATE` / `DELETE` + `db.commit()`

### 2. 真实业务思考：Owner-only vs RBAC（管理员权限）
- 刚才做的 `user_id` 归属校验叫 **Owner-only**，适合“改自己资料、删自己评论/帖子”。
- **但在真实游戏排行榜里**，普通玩家不应该能随便改或删分数！修正分数、删作弊记录应该归维护者管——这就是 **RBAC（基于角色的访问控制）**：
  - 给 `users` 表加 `role` 列（默认 `"user"`，管理员 `"admin"`）。
  - 写一个嵌套依赖 `require_admin(user = Depends(get_current_user))`：非 `"admin"` 直接返回 **`403 仅管理员可操作`**。
  - 将 `PATCH / DELETE` 的依赖从 `get_current_user` 换成 `require_admin`。

---

## 三、一次完整的前后端请求链路

```text
用户在浏览器 (http://127.0.0.1:5500) 点按钮
        ↓
JS 的 apiFetch() 组装 HTTP 请求
  ├─ Headers: Content-Type: application/json
  │           Authorization: Bearer <localStorage 里的 Token>
  └─ Body: {"score": 120}
        ↓
FastAPI 后端 (http://127.0.0.1:8000) 依次闯关：
  1. CORSMiddleware   → Origin 在白名单内才让浏览器读取响应
  2. Pydantic ScoreIn → 校验 score 范围（不合法 → 422）
  3. get_current_user → 验 JWT 签名 & 有效期（无效/过期 → 401）
  4. 业务逻辑 & 权限  → 写 SQLite / 查归属（非本人 → 403，无记录 → 404）
  5. response_model   → 过滤输出 JSON + 返回状态码（200 / 201）
        ↓
前端拿到响应：
  ├─ 2xx → 更新界面 + 刷新排行榜
  ├─ 401 → 清空 localStorage + 提示重新登录
  └─ 403 / 409 / 422 → 把 detail 人话弹出来提示
```

---

## 四、前端除了“登录页 + 发请求”，还有哪 6 个重点？

1. **Token 保管与统一拦截器**：`localStorage.setItem / getItem / removeItem`；遇到 `401` 自动清票并提示重登。
2. **登录态与界面同步**：记住“前端隐藏删除按钮只是体验，后端 `403` 才是真安全”。
3. **三态体验**：加载中（Loading + 禁用按钮防连点）、空状态（暂无数据）、错误提示（友好展示 `detail`）。
4. **表单校验 & 路由守卫**：前端做即时校验减少无效请求，后端 Pydantic 依然必须复核。
5. **跨域（CORS）**：后端配置 `CORSMiddleware` 明确白名单放行前端 `Origin`。
6. **防 XSS**：把用户昵称/评论当纯文本显示（如 `textContent`），绝不直接拼进 `innerHTML` 执行。

---

## 五、CORS 跨域核心纠偏（必记！）

1. **CORS 不是“防盗门”**，而是**浏览器**替你立的“防偷窥规矩”：
   - Python `requests`、`curl`、Postman 不经过浏览器，根本没有 CORS。
   - 保护数据靠的是 **JWT + 403 权限校验**，不是 CORS。
2. **不要随手敞开 `allow_origins=["*"]`**：
   - 生产环境写明确域名白名单（从 `.env` 读取）。
   - 尤其配合 Cookie 登录态时，浏览器直接禁止 `"*"` 与 `allow_credentials=True` 同时使用。
3. **彻底分清 `--host 0.0.0.0` 和 `allow_origins`**：

| 概念 | 管的是什么？ | 决定手机能不能连上吗？ |
|---|---|---|
| **`--host 0.0.0.0`** | 后端监听哪张网卡（默认 `127.0.0.1` 只接本机） | **✅ 管这个！** |
| **CORS `allow_origins`** | 允许哪个**前端网址（Origin）**读响应 | **❌ 不管设备/人数**（100 万台手机访问同一网址，Origin 还是同一个） |

---

## 六、易混概念一张表分清（`localStorage` / `Cookie` / `Session` / `JWT` / `API Key` / `.env`）

| 概念 | 放在哪？ | 干什么用？ |
|---|---|---|
| **`.env` 环境变量** | **服务器**保险柜 | 存 `JWT_SECRET`、`DEEPSEEK_API_KEY` 等全局机密，用户永远看不到 |
| **API Key** | 服务器 `.env` | 长期有效的通行卡/计费凭证，每次调外部 API 要带上 |
| **兑换码 / 激活码** | 用户输入一次 | 一次性核销，换取永久权益 |
| **JWT `access_token`** | 用户浏览器（无状态） | 限时手环（60 分钟），内容直接编码在票里，服务器不记账、靠密钥验签 |
| **Session** | **服务器**内存 / Redis（有状态） | 用户只拿无意义号码牌 `session_id`，随时删记录就能**立刻踢人下线** |
| **`localStorage`** | 浏览器小抽屉 | 前端 JS 手动 `setItem/getItem/removeItem`，直观好调，但 JS 可读（需防 XSS） |
| **`HttpOnly Cookie`** | 浏览器小抽屉 | 后端 `Set-Cookie` 种下，浏览器**自动随请求带上**，**JS 读不到**（更防 XSS；配合 `SameSite=Lax; Secure` 防 CSRF 与抓包） |

---

## 七、本阶段亲手踩过的坑 & DevTools 小技巧

| 现象 / 报错 | 真正原因 | 正确做法 |
|---|---|---|
| `'ScoreIn' object has no attribute 'name'` | 删了 `ScoreIn.name`，但 `submit` 的 `logger.info` 里还留着 `t.name` | 改成 `current_user["username"]` |
| 先改/删了数据才返回 `403` 或 `404` | 把 `UPDATE`/`DELETE` 写在了 `SELECT user_id` 前面 | **先查归属 → 判 404/403 → 再改删** |
| SQL 报错 / 单元素参数报错 | `WHERRE` 拼错、`(score_id)` 漏逗号 | `WHERE`、**`(score_id,)`** |
| `blocked by CORS policy` | 后端未加 `CORSMiddleware` 放行 `5500` | 添加 `CORSMiddleware` 白名单 |
| `favicon.ico 404` | 浏览器自动找标签页小图标没找到 | 完全无害，不用管 |
| F12 没找到 Token | 误开成了「源代码（Sources）」标签 | 点 **`+` → 应用程序（Application）→ 本地存储空间（Local Storage）**，或在控制台运行 `localStorage.getItem("fish_game_access_token")` |
