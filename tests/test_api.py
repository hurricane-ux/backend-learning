import sqlite3
import pytest
from fastapi.testclient import TestClient
import app.database as database
from app.main import app
@pytest.fixture()
def client(tmp_path):
    db_file = str(tmp_path/"test.db")
    old_path = database.DB_PATH
    database.DB_PATH = db_file
    database.init_db()
    try:
        with TestClient(app)as c:
            yield c
    finally:
        database.DB_PATH  = old_path
def test_health(client):
    resp = client.get("/health")
    assert resp.status_code ==200
    assert resp.json()=={"status":"ok"}
def test_register_and_duplicate(client):
    resp1=client.post("/register",json={"username":"alice","password":"password123"})
    assert resp1.status_code==201
    resp2=client.post("/register",json={"username":"alice","password":"password123"})
    assert resp2.status_code==409
def test_submit_score_without_token(client):
    resp = client.post("/score",json={"score":100})
    assert resp.status_code in (401,403)
def test_rbac_detele_score(client):
    resp1 = client.post("/register",json={"username":"Bob","password":"password111"})
    resp2 = client.post("/login",json= {"username":"Bob","password":"password111"})
    Bob_token = resp2.json()["access_token"]
    headers = {"Authorization":f"Bearer {Bob_token}"}
    resp3 = client.post("/score",json = {"score":100},headers=headers)
    score_id=resp3.json()["id"]
    resp4 = client.delete(f"/score/{score_id}",headers= headers)
    assert resp4.status_code==403
    resp5 = client.post("/register",json={"username":"Yu","password":"123456"})
    conn = sqlite3.connect(database.DB_PATH)
    try:
        conn.execute("UPDATE users SET role =? WHERE username = ?",("admin","Yu"))
        conn.commit()
    finally:
        conn.close()    
       
    resp6 = client.post("/login",json={"username":"Yu","password":"123456"})
    Yu_token = resp6.json()["access_token"] 
    headers1= {"Authorization":f"Bearer {Yu_token}"}
    resp7 = client.delete(f"/score/{score_id}",headers =headers1 )
    assert resp7.status_code==200
    resp8 = client.delete(f"/score/{score_id}",headers = headers1)
    assert resp8.status_code==404