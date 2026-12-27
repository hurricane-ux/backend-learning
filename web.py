from fastapi import FastAPI
app = FastAPI()

@app.get("/")
def Hello():
    return {"message":"hello"}
@app.get("/hello/{name}")
def say_hello(name: str):
    return {"message": f"hello {name}"}
@app.get("/add")
def add(a: int, b: int):
    return {"result": a + b}
from pydantic import BaseModel

class AddTask(BaseModel):
    a: int
    b: int

@app.post("/task")
def task(t: AddTask):
    return {"result": t.a + t.b}

from pydantic import BaseModel
scores = {}
class scoreIN (BaseModel):
    name: str
    score:int
@app.post("/score")
def submit(t:scoreIN):
    scores[t.name] = scores.get(t.name,0)+t.score
    return {"ok":True, "total": scores[t.name] }
 

@app.get("/leaderboard")
def leaderboard():
    ranked=sorted(scores.items(),key=lambda x: x[1],reverse=True)
    return [{"name":n,"score":s}for n,s in ranked]
