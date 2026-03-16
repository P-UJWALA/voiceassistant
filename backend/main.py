from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta
import os
import secrets
from fastapi.responses import JSONResponse

from sqlalchemy import Column, Integer, String, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from activity_logger import log_activity
from admin_service import get_admin_summary
from agentic.action_store import init_action_store
from agentic.middleware import AgentMiddleware
from assistant_service import AssistantService

app = FastAPI()
agent_middleware = AgentMiddleware()
assistant_service = AssistantService(agent_middleware)

SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(32)
ALGORITHM = "HS256"

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, 'users.db')}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class UserRecord(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    voice_pin = Column(String, nullable=True)


Base.metadata.create_all(bind=engine)


def ensure_user_schema() -> None:
    columns = {column["name"] for column in inspect(engine).get_columns("users")}
    if "voice_pin" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE users ADD COLUMN voice_pin VARCHAR"))


ensure_user_schema()
init_action_store()


class User(BaseModel):
    email: str
    password: str
    voice_pin: str | None = None


class AgentActionRequest(BaseModel):
    message: str
    user_email: str | None = None


class AssistantRequest(BaseModel):
    message: str
    user_email: str
    pending_flow: dict[str, Any] | None = None


class VoiceAssistantRequest(BaseModel):
    user_email: str


class VoicePinRequest(BaseModel):
    user_email: str
    pending_flow: dict[str, Any] | None = None


class VoicePinUpdateRequest(BaseModel):
    user_email: str
    voice_pin: str

def hash_password(password):
    return pwd_context.hash(password)

def verify_password(password, hashed):
    return pwd_context.verify(password, hashed)

def create_token(email):
    payload = {
        "sub": email,
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

@app.get("/")
def home():
    return {"message": "Voice Assistant API Running"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    log_activity("API_ERROR", f"path={request.url.path} error={exc}", "ERROR")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

@app.post("/register")
def register(user: User):

    db = SessionLocal()

    try:
        voice_pin = (user.voice_pin or "").strip()
        if voice_pin and (not voice_pin.isdigit() or len(voice_pin) != 4):
            raise HTTPException(status_code=400, detail="Voice PIN must be exactly 4 digits")

        existing_user = db.query(UserRecord).filter(UserRecord.email == user.email).first()

        if existing_user:
            log_activity("REGISTER_FAILED", f"email={user.email} reason=user_exists", "WARNING")
            raise HTTPException(status_code=400, detail="User already exists")

        new_user = UserRecord(
            email=user.email,
            hashed_password=hash_password(user.password),
            voice_pin=voice_pin or None,
        )
        db.add(new_user)
        db.commit()

        log_activity("USER_REGISTER", f"email={user.email}")

        return {"message": "User registered successfully"}
    finally:
        db.close()

@app.post("/login")
def login(user: User):

    db = SessionLocal()

    try:
        existing_user = db.query(UserRecord).filter(UserRecord.email == user.email).first()

        if not existing_user:
            log_activity("LOGIN_FAILED", f"email={user.email} reason=user_not_found", "WARNING")
            raise HTTPException(status_code=400, detail="User not found")

        if not verify_password(user.password, existing_user.hashed_password):
            log_activity("LOGIN_FAILED", f"email={user.email} reason=bad_password", "WARNING")
            raise HTTPException(status_code=400, detail="Incorrect password")

        token = create_token(user.email)

        log_activity("USER_LOGIN", f"email={user.email}")

        return {
            "access_token": token,
            "email": user.email,
            "voice_pin_configured": bool(existing_user.voice_pin),
        }
    finally:
        db.close()


@app.post("/assistant/message")
def assistant_message(request: AssistantRequest):
    response = assistant_service.process_message(
        message=request.message,
        user_email=request.user_email,
        pending_flow=request.pending_flow,
    )
    log_activity(
        "ASSISTANT_MESSAGE",
        f"email={request.user_email} action={response.get('current_action', 'unknown')}",
    )
    return response


@app.post("/assistant/voice-turn")
def assistant_voice_turn(request: VoiceAssistantRequest):
    response = assistant_service.process_voice_turn(user_email=request.user_email)
    log_activity(
        "ASSISTANT_VOICE_TURN",
        f"email={request.user_email} action={response.get('current_action', 'unknown')}",
    )
    return response


@app.post("/assistant/voice-pin")
def assistant_voice_pin(request: VoicePinRequest):
    response = assistant_service.verify_email_pin_by_voice(
        user_email=request.user_email,
        pending_flow=request.pending_flow,
    )
    log_activity(
        "ASSISTANT_VOICE_PIN",
        f"email={request.user_email} action={response.get('current_action', 'unknown')}",
    )
    return response


@app.post("/profile/voice-pin")
def update_voice_pin(request: VoicePinUpdateRequest):
    voice_pin = request.voice_pin.strip()
    if not voice_pin.isdigit() or len(voice_pin) != 4:
        raise HTTPException(status_code=400, detail="Voice PIN must be exactly 4 digits")

    db = SessionLocal()
    try:
        user = db.query(UserRecord).filter(UserRecord.email == request.user_email).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        user.voice_pin = voice_pin
        db.commit()
        log_activity("VOICE_PIN_UPDATED", f"email={request.user_email}")
        return {"message": "Voice PIN updated successfully"}
    finally:
        db.close()


@app.get("/admin/summary")
def admin_summary():
    return get_admin_summary()


@app.post("/agent/act")
def agent_act(request: AgentActionRequest):
    response = agent_middleware.execute(request.message, user_email=request.user_email)

    log_activity(
        "AGENT_ACTION",
        f"email={request.user_email or 'unknown'} tool={response['selected_tool']} input={request.message}",
    )

    return response


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
