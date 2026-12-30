import os
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
security = HTTPBearer()
load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET","dev-only-secret-key-please-set-32-bytes")
JWT_ALGORITHM= "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

def hash_password(password:str)->str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")

def verify_password(password: str, password_hash:str)->bool:
    return bcrypt.checkpw(password.encode("utf-8"),password_hash.encode("utf-8"))

def create_access_token(user_id:int ,username:str,role :str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "username":username,
        "exp":expire,
        "role":role,

    }
    return jwt.encode(payload, JWT_SECRET,algorithm=JWT_ALGORITHM)

def get_current_user(credentials: HTTPAuthorizationCredentials =Depends(security) ):
    token = credentials.credentials
    try :
        payload = jwt.decode(token, JWT_SECRET,algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:   
        raise HTTPException(status_code=401,detail="Token已过期")
    except jwt.InvalidTokenError :
         raise HTTPException(status_code= 401,detail="token 无效")
    user_id = payload.get("sub")
    username = payload.get("username")
    role = payload.get("role")
    if user_id is None or username is None or role is None:
        raise HTTPException(status_code=401,detail="token 信息不完整")
    else:return {"id": int(user_id), "username":username,"role":role}
def require_admin(current_user:dict = Depends(get_current_user)):
    if current_user["role"]!= "admin":
        raise HTTPException(status_code=403,detail="仅管理员可操作")
    return current_user
