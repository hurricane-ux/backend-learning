import logging
from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
from fastapi import FastAPI
import sqlite3
from typing import List 
from fastapi import Depends,HTTPException,Query,Request

from pydantic import BaseModel, Field

#配置日志
logging.basicConfig(
      level= logging.INFO,
      format="%(asctime)s [%(levelname)s] %(message)s",

)
logger = logging.getLogger("score_api")
DB_PATH="scores.db"

#建表
def init_db():
   with sqlite3.connect(DB_PATH) as conn:
      conn.execute("""
      CREATE TABLE IF NOT EXISTS scores(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      score INTEGER NOT NULL,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
      ) 
      """)
#生命周期
@asynccontextmanager
async def lifespan(app:FastAPI):

   init_db()
   logger.info("数据库初始化完成,服务启动")
   yield  #暂停线
   logger.info("服务正在关闭")
app = FastAPI(lifespan=lifespan)
#异常处理
@app.exception_handler(Exception) 
def global_exception_handler(request: Request, exc: Exception):
   logger.exception("请求 %s %s 未发生异常处理",request.method, request.url.path)
   return JSONResponse(
      status_code=500,
      content={"detail":"服务器内部错误，请稍后重试"},

   )

#准备连接
def get_db():
   conn =sqlite3.connect(DB_PATH, check_same_thread=False)
   conn.row_factory = sqlite3.Row
   try:
      yield conn
   finally:
      conn.close()   

#规范前端 + 描述 让人和agent 看得懂 
class ScoreIN (BaseModel):
    name: str =Field(...,min_length=1, max_length= 10, description="玩家昵称")
    score:int = Field(...,ge=0,le=1000,description="单局得分")
class ScoreUpdata(BaseModel):
   score: int = Field(..., ge=0, le= 1000, description="修改后的分数" )    
class SubmitResp(BaseModel):
   ok: bool
   id: int | None= None
class LeaderboardItem(BaseModel):
   id: int
   name: str
   score: int   
   created_at:str

#响应模型 :示例      
@app.post("/score",response_model=SubmitResp,status_code=201)
#拿到连接
def submit(t:ScoreIN,db: sqlite3 .Connection = Depends(get_db)):
  #cur: 执行的回执单
   cur = db.execute("INSERT INTO scores (name,score)VALUES(?,?)",
   (t.name,t.score),
   
     )   
   db.commit()
   logger.info("新增分数记录 id=%s, name=%s, score=%s", cur.lastrowid, t.name, t.score)
   return {"ok":True,"id": cur.lastrowid}
 
@app.get("/leaderboard",response_model=List[LeaderboardItem])
def leaderboard(
   db: sqlite3.Connection= Depends(get_db),
   limit:int = Query(10, ge=1,le=50, description="每页返回的条数"),
   offset:int = Query(0,ge=0,description="前面跳过的条数"),
):
   rows= db.execute("SELECT id, name,score,created_at FROM scores"
                    " ORDER BY score DESC ,id ASC LIMIT ? OFFSET ? ",(limit,offset), ).fetchall()
   return [dict(row) for row in rows]

@app.patch("/score/{score_id}",response_model=SubmitResp)
def updata_score(
   score_id: int,
   t: ScoreUpdata,
   db: sqlite3.Connection = Depends(get_db),
):
   cur = db.execute(
      "UPDATE  scores SET score = ? WHERE id = ?",
      (t.score,score_id)
   )
   db.commit()
   #看这次执行影响的条数
   if cur.rowcount == 0:
      raise HTTPException (status_code=404, detail="Score record not found")
   return {"ok":True ,"id":score_id}   

@app.delete("/score/{score_id}",response_model=SubmitResp)
def delete_score(score_id:int, db: sqlite3.Connection =Depends(get_db)):
   cur= db.execute("DELETE FROM scores WHERE id =?", (score_id,))
   db.commit()
   if cur.rowcount == 0:
      logger.warning("尝试删除不存在的记录, id=%s ",score_id)
      raise HTTPException(status_code= 404, detail="score record not found ")
   return{"ok": True,"id":score_id}

#确认服务器存活
@app.get("/health")
def health():
   #raise RuntimeError("测试崩溃")
   return {"status":"ok"}
