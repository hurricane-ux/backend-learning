import logging
import sqlite3
from contextlib import asynccontextmanager
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from app.database import get_db, init_db
from app.schemas import LeaderboardItem, ScoreIn, ScoreUpdate, SubmitResp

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


@app.exception_handler(Exception)
def global_exception_handler(request: Request, exc: Exception):
    logger.exception("请求 %s %s 发生未处理异常", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "服务器内部错误，请稍后重试"},
    )


@app.post("/score", response_model=SubmitResp, status_code=201)
def submit(t: ScoreIn, db: sqlite3.Connection = Depends(get_db)):
    cur = db.execute(
        "INSERT INTO scores (name, score) VALUES (?, ?)",
        (t.name, t.score),
    )
    db.commit()
    logger.info("新增分数记录 id=%s, name=%s, score=%s", cur.lastrowid, t.name, t.score)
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
):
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
def delete_score(score_id: int, db: sqlite3.Connection = Depends(get_db)):
    cur = db.execute("DELETE FROM scores WHERE id = ?", (score_id,))
    db.commit()
    if cur.rowcount == 0:
        logger.warning("尝试删除不存在的记录 id=%s", score_id)
        raise HTTPException(status_code=404, detail="Score record not found")
    return {"ok": True, "id": score_id}


@app.get("/health")
def health():
    return {"status": "ok"}