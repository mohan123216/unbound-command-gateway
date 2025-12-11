# backend.py
import re
from datetime import datetime
from typing import Optional, List
from fastapi import FastAPI, Header, HTTPException, Depends
from sqlmodel import SQLModel, Field, Session, create_engine, select

# --- DATABASE MODELS ---
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str
    api_key: str = Field(index=True, unique=True)
    role: str = "member"  # 'admin' or 'member'
    credits: int = 100

class Rule(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    pattern: str
    action: str  # 'AUTO_ACCEPT' or 'AUTO_REJECT'

class AuditLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int
    username: str  # <--- Added this to track WHO did it
    command: str
    action_taken: str
    status: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class CommandRequest(SQLModel):
    command_text: str

# --- DB SETUP ---
sqlite_file_name = "gateway.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"
engine = create_engine(sqlite_url)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        if not session.exec(select(User).where(User.role == "admin")).first():
            admin = User(username="admin", api_key="admin-secret-key", role="admin", credits=9999)
            session.add(admin)
            session.add(Rule(pattern=r"rm\s+-rf", action="AUTO_REJECT"))
            session.add(Rule(pattern=r"^ls", action="AUTO_ACCEPT"))
            session.commit()

app = FastAPI()

@app.on_event("startup")
def on_startup():
    create_db_and_tables()

# --- AUTH ---
def get_current_user(x_api_key: str = Header(...)):
    with Session(engine) as session:
        user = session.exec(select(User).where(User.api_key == x_api_key)).first()
        if not user:
            raise HTTPException(status_code=401, detail="Invalid API Key")
        return user

# --- ENDPOINTS ---
@app.get("/users/me")
def read_me(user: User = Depends(get_current_user)):
    return user

@app.post("/execute")
def execute_command(req: CommandRequest, user: User = Depends(get_current_user)):
    with Session(engine) as session:
        if user.credits <= 0:
            raise HTTPException(status_code=402, detail="Insufficient credits")

        rules = session.exec(select(Rule)).all()
        action = "AUTO_ACCEPT"
        matched_rule = None
        
        for rule in rules:
            if re.search(rule.pattern, req.command_text):
                action = rule.action
                matched_rule = rule.pattern
                break
        
        final_status = "executed" if action == "AUTO_ACCEPT" else "rejected"
        
        try:
            if final_status == "executed":
                user.credits -= 1
                session.add(user)
            
            # Log with USERNAME now
            log = AuditLog(
                user_id=user.id, 
                username=user.username, # <--- Saving username
                command=req.command_text, 
                action_taken=action, 
                status=final_status
            )
            session.add(log)
            session.commit()
            session.refresh(user)
        except:
            session.rollback()
            raise HTTPException(status_code=500, detail="Transaction failed")

        return {"status": final_status, "action_taken": action, "matched_rule": matched_rule, "new_balance": user.credits}

# --- ADMIN ENDPOINTS ---
@app.post("/rules")
def add_rule(rule: Rule, user: User = Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(status_code=403)
    try: re.compile(rule.pattern)
    except: raise HTTPException(status_code=400, detail="Invalid Regex")
    with Session(engine) as session:
        session.add(rule)
        session.commit()
    return {"status": "Rule added"}

@app.get("/logs")
def get_logs(user: User = Depends(get_current_user)):
    with Session(engine) as session:
        if user.role == "admin":
            return session.exec(select(AuditLog)).all()
        else:
            return session.exec(select(AuditLog).where(AuditLog.user_id == user.id)).all()

# NEW: Endpoint to list all users (For Admin Dashboard)
@app.get("/users")
def get_all_users(user: User = Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(status_code=403)
    with Session(engine) as session:
        return session.exec(select(User)).all()

@app.post("/users")
def create_user(new_user: User, user: User = Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(status_code=403)
    with Session(engine) as session:
        session.add(new_user)
        session.commit()
    return new_user