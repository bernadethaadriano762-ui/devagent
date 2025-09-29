
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()

class Prompt(Base):
    __tablename__ = "prompts"
    id = Column(Integer, primary_key=True, index=True)
    user_prompt = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    plan_id = Column(Integer, ForeignKey("plans.id"))
    associated_plan = relationship("Plan", primaryjoin="Prompt.plan_id == Plan.id", foreign_keys=lambda: [Prompt.plan_id])

class Plan(Base):
    __tablename__ = "plans"
    id = Column(Integer, primary_key=True, index=True)
    plan_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    prompt_id = Column(Integer, ForeignKey("prompts.id"), unique=True)
    associated_prompt = relationship("Prompt", primaryjoin="Plan.prompt_id == Prompt.id", foreign_keys=lambda: [Plan.prompt_id], uselist=False)
    code_id = Column(Integer, ForeignKey("code_generations.id"))
    code = relationship("CodeGeneration", back_populates="plan")
