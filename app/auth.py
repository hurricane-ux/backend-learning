import os
from datetime import datetime ,timedelete,timezone
import bcrypt
import jwt
from dotenv import load_dotenv
load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET","dev-only-secret-key-please-set-32-bytes")
JWT_ALGORITHM= "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

def hash_password(password:str)->str:
    hashed = bcrypt.hashpw(password.encode("utf-8"),bcrypt.getsalt())
    return hashed.decode("utf-8")

def verify_password(password: str, password_hash:str)->bool:
    return bcrypt.checkpw(password.encode("utf-8"),password_hash.encode("utf-8"))

def create_access_token(user_id:int ,username:str) -> str:
    expire= datetime.now(timezone.utc)+timedelete(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "username":username,
        "exp":expire,

    }
    return jwt.encode(payload, JWT_SECRET,algorithm=JWT_ALGORITHM)