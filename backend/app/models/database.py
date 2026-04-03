from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship, declarative_base

Base = declarative_base()

class Insurer(Base):
    __tablename__ = "insurers"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True)
    plans = relationship("Plan", back_populates="insurer")

class Plan(Base):
    __tablename__ = "plans"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    insurer_id = Column(Integer, ForeignKey("insurers.id"))
    effective_date = Column(DateTime)
    insurer = relationship("Insurer", back_populates="plans")
    clauses = relationship("Clause", back_populates="plan")

class Clause(Base):
    __tablename__ = "clauses"
    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("plans.id"))
    rule_type = Column(String) # e.g., "EXCLUSION", "LIMIT", "COPAY"
    section_header = Column(String)
    page_number = Column(Integer)
    text_content = Column(Text)
    vector_id = Column(String) # Link to ChromaDB UUID
    plan = relationship("Plan", back_populates="clauses")