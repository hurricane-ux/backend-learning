from pydantic import BaseModel, Field


class ScoreIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=10, description="玩家昵称")
    score: int = Field(..., ge=0, le=1000, description="单局得分")


class ScoreUpdate(BaseModel):
    score: int = Field(..., ge=0, le=1000, description="修改后的分数")


class SubmitResp(BaseModel):
    ok: bool
    id: int | None = None


class LeaderboardItem(BaseModel):
    id: int
    name: str
    score: int
    created_at: str

class UserOut(BaseModel):
    id:int
    username: str

class TokenResp(BaseModel):
    access_token:str
    token_type:str= "bearer"      

class UserRegister(BaseModel):
    username: str = Field(..., min_length=2, max_length= 10,description="用户名")
    password: str = Field(..., min_length= 6, max_length=50,description="用户密码(6~50)") 
         