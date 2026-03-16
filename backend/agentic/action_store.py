import json
import os
from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "agent_actions.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class AgentActionRecord(Base):
    __tablename__ = "agent_actions"

    id = Column(Integer, primary_key=True, index=True)
    user_email = Column(String, nullable=True)
    user_input = Column(Text, nullable=False)
    selected_tool = Column(String, nullable=False)
    tool_payload = Column(Text, nullable=False)
    tool_result = Column(Text, nullable=False)
    status = Column(String, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


def init_action_store() -> None:
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("agent_actions")}
    if "user_email" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE agent_actions ADD COLUMN user_email VARCHAR"))


def log_agent_action(
    *,
    user_email: str | None = None,
    user_input: str,
    selected_tool: str,
    tool_payload: dict,
    tool_result: dict,
    status: str,
) -> None:
    init_action_store()
    db = SessionLocal()
    try:
        record = AgentActionRecord(
            user_email=user_email,
            user_input=user_input,
            selected_tool=selected_tool,
            tool_payload=json.dumps(tool_payload, ensure_ascii=True),
            tool_result=json.dumps(tool_result, ensure_ascii=True),
            status=status,
        )
        db.add(record)
        db.commit()
    finally:
        db.close()
