# FastAPI 排行榜后端 —— 学习笔记

> 2026-12-23 · 钓鱼小游戏排行榜 · 从零到"手机能玩、电脑能看、重启不丢数据"
> 代码：`score.py` · 数据库：`scores.db` · 启动目录：`python-learning-2`

---

## 一、项目最终形态

一个后端文件两个接口，客户端（手机/电脑）POST 提交分数，GET 拉取排行榜，数据存 SQLite 文件，进程随便死，账本不丢。

```
玩家(手机/电脑) ──POST /score──→ FastAPI(uvicorn) ──INSERT──→ scores.db
玩家(手机/电脑) ←─GET /leaderboard─ FastAPI(uvicorn) ←─SELECT── scores.db
```

## 二、启动与访问命令（背下来）

```bash
# 启动（--reload 改代码自动重启；--host 0.0.0.0 允许局域网访问）
python -m uvicorn score:app --reload --host 0.0.0.0

# 规则：`:` 前是文件名（不带 .py），后是 FastAPI 实例变量名
```

| 访问者 | 网址 |
|--------|------|
| 本机调试 | http://127.0.0.1:8000/docs |
| 局域网设备（手机热点） | http://172.20.10.2:8000/docs |

- 手机必须和电脑**同一网络**；电脑连手机热点时电脑 IP 用 `ipconfig` 查（WLAN 适配器的 IPv4）
- 防火墙放行一次（管理员 PowerShell）：
  `netsh advfirewall firewall add rule name="FastAPI 8000" dir=in action=allow protocol=TCP localport=8000`

## 三、FastAPI 知识点

1. **骨架**：`app = FastAPI()` → `@app.post("/路径")` / `@app.get("/路径")` 注册接口
2. **Pydantic 模型**定义请求体：FastAPI 自动把 JSON 解析成对象 `t`，字段带类型
3. **函数括号里的参数 = 来自请求的数据**（body、查询参数）；内部变量永远不进括号
4. **直接 `return` dict / list**，自动序列化成 JSON，不用手动 dumps
5. **`/docs` 交互页**：Try it out 直接测每个接口，最快的自测手段
6. **同步 `def` 接口跑在线程池**（FastAPI 好意，防阻塞事件循环）——这引出第五节的 sqlite 大坑

## 四、SQL / SQLite 知识点

- Python 标准库自带：`import sqlite3`，零安装
- 流程：`connect("scores.db")` 拿连接 → `conn.execute(SQL)` 执行 → `conn.commit()` 落盘
- CRUD 四件套：**INSERT 增 / SELECT 查**（已掌握）、UPDATE 改 / DELETE 删（待学）
- **`?` 占位符参数化查询**（防 SQL 注入，后端第一铁律）：

```python
conn.execute("INSERT INTO scores (name, score) VALUES (?, ?)", (t.name, t.score))
```

- **commit 不调 = 白写**——数据只在内存里，进程一死就没
- 排序下放给数据库：`ORDER BY score DESC LIMIT 10`（DESC 高到低）
- `execute(SELECT).fetchall()` 返回元组列表，用列表推导式转 JSON 结构：

```python
[{"name": n, "score": s} for n, s in rows]
```

- SQL 关键字是精确英文：VALUES / FROM / BY / LIMIT，错一个字母都报错
- **两层括号两种语言**：SQL 的括号闭合在字符串**里面**，Python 的括号闭合在字符串**外面**

## 五、经典大坑手册（今日实踩）

| 症状 | 真凶 | 解法 |
|------|------|------|
| 启动就崩 Traceback | 模块级代码错（拼错、括号没闭合） | Traceback **从下往上读**，找自己的文件名+行号 |
| 启动正常，请求 500 | 函数体里的错（SQL/逻辑） | 病因在**终端**，浏览器只说"内部错误" |
| 页面完全连不上 | 进程压根没活着 | 先看终端有没有 `Application startup complete` |
| 手机电脑数据"分裂" | **两个 uvicorn 进程**同绑 8000（Windows 不报错！） | `netstat -ano \| findstr :8000` 查占口，Ctrl+C 收干净再启 |
| 500 + `sqlite3.ProgrammingError: ...same thread` | 同步接口跑在线程池，sqlite 连接默认禁跨线程 | `sqlite3.connect("scores.db", check_same_thread=False)` |
| `Could not import module` | 文件名和命令里的模块名对不上 | `dir *.py` 看真名，`文件名不带.py:app` |
| reload 后服务死了 | 改代码保存触发了重载，新代码加载失败 | 看终端 `shutdown complete` 后有没有新的报错 |

## 六、程序员工作习惯（比代码更值钱）

1. **"聊天里贴的代码" ≠ "磁盘上的代码" ≠ "跑着的代码"**——改完必须 Ctrl+S，标签页圆点消失才算数
2. **目录里只留一个能跑的版本**（旧版改名 `_old` 或挪走）
3. **每修一处立刻测**，不要攒一堆再验
4. 改启动参数（加 `--host`）必须**手动重启**，`--reload` 只盯代码变化
5. 数据在内存 vs 在文件：进程随便死，账本（db 文件）不丢——想清楚你的数据住在哪

## 七、下一课路线图

1. **CORS 中间件**——网页前端调接口必被浏览器跨域拦截，FastAPI 加中间件放行
2. **游戏接后端**——结算时 POST 分数、排行榜页轮询 GET，全链路闭环
3. **口径升级**——现在存"每局一行"、榜是单局最高；要"累计总分"学 `GROUP BY + SUM`
4. **规范收尾**——import 归文件顶部、类名 `ScoreIn` 大驼峰、字段命名统一

---

## 附：最终可用代码（score.py，学习版）

```python
from fastapi import FastAPI
from pydantic import BaseModel
import sqlite3

app = FastAPI()

conn = sqlite3.connect("scores.db", check_same_thread=False)

conn.execute("""CREATE TABLE IF NOT EXISTS scores(
    name TEXT,
    score INTEGER
)""")
conn.commit()


class scoreIN(BaseModel):
    name: str
    score: int


@app.post("/score")
def submit(t: scoreIN):
    conn.execute("INSERT INTO scores (name, score) VALUES (?, ?)",
                 (t.name, t.score))
    conn.commit()
    return {"ok": True}


@app.get("/leaderboard")
def leaderboard():
    rows = conn.execute(
        "SELECT name, score FROM scores ORDER BY score DESC LIMIT 10"
    ).fetchall()
    return [{"name": n, "score": s} for n, s in rows]
```

> 注：此为学习里程碑版本。生产环境还需处理：每请求独立连接/连接池、异常统一处理、响应模型（response_model）、鉴权、日志。路要一步一步走。
