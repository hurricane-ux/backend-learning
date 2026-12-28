# FastAPI 后端工程化进阶 —— 学习笔记（Task 6 ~ Task 7）

> 从“谁都能调用的公开接口”升级到“有用户注册/登录、密码哈希加盐存储、JWT 无状态发证、依赖注入验票上锁”的认证底座  
> 本阶段新增模块：`app/auth.py` · 涉及文件：`app/database.py`、`app/schemas.py`、`app/main.py`、`.env`

---

## 一、整体流程：注册 → 登录拿票 → 带票访问

```text
① 注册 POST /register
   前端传 {username, password}
   → bcrypt 加盐哈希成 password_hash
   → 存入 users 表（username 加 UNIQUE 唯一约束，重名抛 IntegrityError 返回 409）

② 登录 POST /login
   前端传 {username, password}
   → 查 users 表 + bcrypt.checkpw 校验密码（错则返回 401）
   → jwt.encode 签发 access_token（默认 HS256，60 分钟过期）
   → 返回 {"access_token": "eyJ...", "token_type": "bearer"}

③ 访问受保护接口（POST /score、PATCH /score/{id}、DELETE /score/{id}）
   请求头带 Authorization: Bearer <access_token>
   → Depends(get_current_user) 自动拦截验票
   → 验签 & 查过期通过 → 返回 {"id": int, "username": str} 放行进接口
   → 没带票 / 篡改 / 过期 → 直接拦下返回 401 / 403
```

---

## 二、Task 6：用户系统 & 密码安全 & JWT 发证

### 1. 绝不存明文密码：`bcrypt` 加盐哈希

```python
def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")

def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
```

- **哈希是单向的**：哪怕数据库被拖库，攻击者也算不出原密码。
- **加盐（`gensalt()`）**：每次随机生成一个不同的盐，两个用户就算都设了 `"123456"`，库里存的哈希结果也完全不同（防彩虹表撞库）。
- **编码转换**：`bcrypt` 只处理 `bytes`（`.encode("utf-8")`），存入 SQLite `TEXT` 列前要 `.decode("utf-8")` 转回字符串。
- **注册重复防撞**：`users` 表给 `username` 加 `UNIQUE`，重复注册捕获 `sqlite3.IntegrityError` 返回 **`409 Conflict`**。
- **登录防枚举**：用户名不存在和密码错误统一返回 **`401 用户名或密码错误`**，不告诉攻击者“这个用户名存在但密码错了”。

### 2. JWT 的三段结构（重点：编码 ≠ 加密）

拿到的一长串 `access_token` 被 `.` 分成三段：`Header.Payload.Signature`

| 段落 | 示例内容 | 作用 |
|---|---|---|
| **Header（头）** | `{"alg": "HS256", "typ": "JWT"}` | 声明签名算法和类型 |
| **Payload（载荷）** | `{"sub": "1", "username": "Yu", "exp": 1798464255}` | 存放用户 id（`sub`）、用户名、过期时间（`exp`）。**只是 Base64 编码，任何人都能解出来看！绝不放密码等敏感信息** |
| **Signature（签名）** | `SPlfInfV...` | 服务端用 `.env` 里的 `JWT_SECRET` 对「前两段」算出的防伪印章 |

- **为什么改了 `sub` 会被识破？** 攻击者把中间段的 `"1"` 改成 `"2"` 后，没有 `JWT_SECRET` 就伪造不出新的第 3 段签名；服务端重算签名一比对，直接报 `InvalidSignatureError`（401）。
- **过期时间用 UTC**：`datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)`。
- **生产环境延伸**：平时手机 App 不用每小时重输密码，是因为常用 **双 Token（Access Token + Refresh Token）**——短命的 `access_token` 过期后，前端后台悄悄拿长命的 `refresh_token` 自动换新票。

---

## 三、Task 7：`Depends(get_current_user)` 给接口上锁

### 1. 为什么选 `HTTPBearer()` 而不是 `OAuth2PasswordBearer`？
- `OAuth2PasswordBearer` 默认要求 `/login` 用表单（form-data）格式提交。
- 我们的 `/login` 接收的是 JSON，所以用 `HTTPBearer()` 刚好匹配 `"token_type": "bearer"`，还能让 Swagger `/docs` 右上角自动出现 **Authorize 🔒** 弹窗。

### 2. 验票员 `get_current_user` 写法要点

```python
security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token已过期")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="token 无效")
    user_id = payload.get("sub")
    username = payload.get("username")
    if user_id is None or username is None:
        raise HTTPException(status_code=401, detail="token 信息不完整")
    return {"id": int(user_id), "username": username}
```

- **`algorithms=[JWT_ALGORITHM]` 必须写成列表**：防止攻击者把 Header 里的 `alg` 篡改成 `"none"` 绕过验签。
- **`try` 里只放可能报错的 `jwt.decode`**：两个 `except` 中，子类 **`ExpiredSignatureError` 必须写在父类 `InvalidTokenError` 前面**，否则过期也会被宽泛分支先吃掉。

### 3. 哪些接口该上锁？（后端权限设计经验）

> **会改数据的写操作（增 / 改 / 删）上锁；公开读、注册登录、健康检查保持公开。**

| 接口 | 是否上锁 | 原因 |
|---|---|---|
| `POST /score` | 🔒 上锁 | 防止未登录脚本随便刷榜 |
| `PATCH /score/{score_id}` | 🔒 上锁 | 防止路人乱改分数 |
| `DELETE /score/{score_id}` | 🔒 上锁 | 防止路人乱删记录 |
| `GET /leaderboard` | 🔓 公开 | 排行榜通常允许游客围观 |
| `POST /register`、`POST /login` | 🔓 公开 | 拿票入口本身不能要票 |
| `GET /health` | 🔓 公开 | 监控 / K8s 探活不会带用户 Token |

### 4. Swagger `/docs` 测试 Authorize 的正确姿势
- **只复制 `access_token` 对应的那一长串 `eyJ...`**。
- **不带双引号、不带 `token_type`、不手写 `Bearer ` 前缀**（Swagger 会自动拼出请求头 `Authorization: Bearer eyJ...`）。
- 看到返回 **`401 Token已过期`** 不是接口坏了，而是你手里那张旧票到期了，重新 `POST /login` 换张新的就行。

---

## 四、本阶段亲手踩过的经典坑（自查清单）

| 现象 / 报错 | 真正原因 | 正确做法 |
|---|---|---|
| `ImportError` / `NameError: timedelete` | 标准库类名拼错 | `from datetime import timedelta` |
| `AttributeError: module 'bcrypt' has no attribute 'getsalt'` | 方法名拼错 | `bcrypt.gensalt()`（generate salt） |
| 建表 SQL 语法报错 | `NUO NULL`、`CURRENT_TIMETIANMP` 拼错 | `NOT NULL DEFAULT CURRENT_TIMESTAMP` |
| `TypeError: 'str' object is not callable` | `db.execute("...VALUES(?,?),"(args))` 逗号写进引号里了 | 逗号放在 SQL 字符串引号**外面**，且 `INSERT INFO` → `INSERT INTO` |
| `AttributeError: lasatrowid` / 返回 `"beaer"` | 字段与规范词拼错 | `cur.lastrowid` / `"bearer"` |
| `jwt.decode` 报错直接变 500 或无条件抛 401 | 把 `jwt.decode` 写在 `try` 外面，把异常类名写在 `try` 里面 | `jwt.decode` 放进 `try:`，`ExpiredSignatureError` 放第一个 `except` |
| `if user_id and username in NULL:` 报错 | Python 空值是 `None` 不是 `NULL`；逻辑应为“任一为空” | `if user_id is None or username is None:` |
| **`if user_id or username is None:` 合法票全被拒！** | **运算符优先级坑**：Python 解析为 `bool(user_id) or (username is None)` | 每个变量单独判断：`if user_id is None or username is None:` 或 `if not user_id or not username:` |

---

## 五、下一步预告：Task 8（认证 vs 授权）

Task 7 解决了 **认证（Authentication = 你是谁）**，但还没解决 **授权（Authorization = 你能动谁的数据）**：
- 现在任意登录用户 `Bob` 仍能在 `POST /score` 里填 `"name": "Yu"` 冒充别人，还能 `DELETE /score/7` 删掉 `Yu` 的分数。
- **Task 8 目标**：给 `scores` 表加上 `user_id` 归属字段，提交时强绑定 `current_user`，改/删时先查归属，不是自己的直接返回 **`403 Forbidden`**。
