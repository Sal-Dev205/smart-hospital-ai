from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, ForeignKey, Text, Float
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./smart_hospital.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Patient(Base):
    __tablename__ = "patients"
    id         = Column(Integer, primary_key=True, index=True)
    name       = Column(String(100), nullable=False)
    phone      = Column(String(20), nullable=False, unique=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    appointments = relationship("Appointment", back_populates="patient")
    checkins     = relationship("CheckIn", back_populates="patient")

class Appointment(Base):
    __tablename__ = "appointments"
    id               = Column(Integer, primary_key=True, index=True)
    patient_id       = Column(Integer, ForeignKey("patients.id"), nullable=False)
    doctor_name      = Column(String(100), default="Dr. General")
    appointment_time = Column(DateTime, nullable=False)
    updated_time     = Column(DateTime, nullable=True)
    delay_minutes    = Column(Integer, default=0)
    status           = Column(String(30), default="scheduled")
    notes            = Column(Text, nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow)
    patient = relationship("Patient", back_populates="appointments")

class CheckIn(Base):
    __tablename__ = "checkins"
    id             = Column(Integer, primary_key=True, index=True)
    patient_id     = Column(Integer, ForeignKey("patients.id"), nullable=False)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True)
    checked_in_at  = Column(DateTime, default=datetime.utcnow, index=True)
    checked_out_at = Column(DateTime, nullable=True)
    is_active      = Column(Boolean, default=True)
    patient = relationship("Patient", back_populates="checkins")

class QueueLog(Base):
    __tablename__ = "queue_logs"
    id                   = Column(Integer, primary_key=True, index=True)
    timestamp            = Column(DateTime, default=datetime.utcnow, index=True)
    detected_people      = Column(Integer, nullable=False)
    checked_in           = Column(Integer, nullable=False)
    estimated_companions = Column(Integer, default=0)
    active_patients      = Column(Integer, nullable=False)
    delay                = Column(Integer, nullable=False)
    camera_source        = Column(String(50), default="webcam")
    confidence_avg       = Column(Float, default=0.0)

def init_db():
    Base.metadata.create_all(bind=engine)
    print("[DB] Tables ready.")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
