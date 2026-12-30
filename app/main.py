import logging
import sqlite3
from contextlib import asynccontextmanager
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from app.database import get_db, init_db
from app.schemas import LeaderboardItem, ScoreIn, ScoreUpdate, SubmitResp,UserOut,TokenResp,UserRegister
from app.auth import create_access_token, hash_password,verify_password
from app.auth import get_current_user
from fastapi.middleware.cors import CORSMiddleware
from app.auth import require_admin

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("score_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("数据库初始化完成，服务启动")
    yield
    logger.info("服务正在关闭")


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
def global_exception_handler(request: Request, exc: Exception):
    logger.exception("请求 %s %s 发生未处理异常", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误，请稍后重试"},
    )


@app.post("/score", response_model=SubmitResp, status_code=201)
def submit(t: ScoreIn, db: sqlite3.Connection = Depends(get_db), current_user: dict = Depends(get_current_user)):
    cur = db.execute(
        "INSERT INTO scores (user_id,name, score) VALUES (?,?, ?)",
        (current_user["id"],current_user["username"], t.score),
    )
    db.commit()
    logger.info("新增分数记录 id=%s, name=%s, score=%s", cur.lastrowid, current_user["username"], t.score)
    return {"ok": True, "id": cur.lastrowid}


@app.get("/leaderboard", response_model=List[LeaderboardItem])
def leaderboard(
    db: sqlite3.Connection = Depends(get_db),
    limit: int = Query(10, ge=1, le=50, description="每页返回的条数"),
    offset: int = Query(0, ge=0, description="前面跳过的条数"),
):
    rows = db.execute(
        "SELECT id, name, score, created_at FROM scores "
        "ORDER BY score DESC, id ASC LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return [dict(row) for row in rows]


@app.patch("/score/{score_id}", response_model=SubmitResp)
def update_score(
    score_id: int,
    t: ScoreUpdate,
    db: sqlite3.Connection = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    row = db.execute("SELECT user_id FROM scores WHERE id = ?",(score_id,)).fetchone()
    if row is None:
            raise HTTPException(status_code=404,detail="该记录不存在")
    #if row["user_id"]!= current_user["id"]:
            logger.warning("有用户 user_id=%s擅自修改",current_user["id"])
            raise HTTPException(status_code=403,detail="无权修改别人分数") 
    cur = db.execute(
        "UPDATE scores SET score = ? WHERE id = ?",
        (t.score, score_id),
    )
    
    db.commit()
    if cur.rowcount == 0:
        logger.warning("尝试修改不存在的记录 id=%s", score_id)
        raise HTTPException(status_code=404, detail="Score record not found")
    
    return {"ok": True, "id": score_id}
    


@app.delete("/score/{score_id}", response_model=SubmitResp)
def delete_score(score_id: int, db: sqlite3.Connection = Depends(get_db),current_user: dict = Depends(require_admin)):
    row = db.execute("SELECT user_id FROM scores WHERE id = ?",(score_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404,detail="该记录不存在")
   # if row["user_id"] != current_user["id"]:
        logger.warning("有用户id=%s擅自删除",current_user["id"])
        raise HTTPException(status_code=403,detail="删除他人记录")
    cur = db.execute("DELETE FROM scores WHERE id = ?", (score_id,))
    db.commit()
    if cur.rowcount == 0:
        logger.warning("尝试删除不存在的记录 id=%s", score_id)
        raise HTTPException(status_code=404, detail="Score record not found")
    
    
    return {"ok": True, "id": score_id}

@app.post("/register",response_model=UserOut, status_code= 201)
def register(t:UserRegister,db:sqlite3.Connection= Depends(get_db)):
    password_hash= hash_password(t.password)
    try:
        cur = db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (t.username, password_hash),
        )
        
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code= 409, detail="用户名已存在")

    logger.info("新用户注册成功 id=%s, username = %s", cur.lastrowid,t.username)
    return {"id": cur.lastrowid, "username": t.username}

@app.post("/login",response_model=TokenResp)
def login(t:UserRegister,db: sqlite3.Connection = Depends(get_db)):
    row = db.execute(
         "SELECT id,username,password_hash,role FROM users WHERE username = ?",
         (t.username,),

    ).fetchone()
    #对比库里面的密码
    if row is None or not verify_password(t.password,row["password_hash"]):
        raise HTTPException(status_code= 401, detail="用户名或密码错误")

    token = create_access_token(row["id"],row["username"],row["role"])
    logger.info("用户登录成功 id=%s, username=%s",row["id"],row["username"])
    return {"access_token": token, "token_type": "bearer"}

@app.get("/health")
def health():
    return {"status": "ok"}