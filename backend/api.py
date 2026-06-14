import sys, os
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Optional

from database.models import init_db, get_db, Patient, Appointment, CheckIn, QueueLog
from logic.queue_logic import calculate_delay, apply_delay, queue_severity, queue_color, hybrid_patient_count
from notifications.sms import notify_update, notify_confirmation, notify_checkin

app = FastAPI(title="Smart Hospital AI", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    init_db()

# Schemas
class PatientCreate(BaseModel):
    name:  str = Field(..., min_length=2)
    phone: str = Field(..., min_length=7)

class PatientOut(BaseModel):
    id: int; name: str; phone: str
    class Config: from_attributes = True

class AppointmentCreate(BaseModel):
    patient_id: int
    doctor_name: str = "Dr. General"
    appointment_time: datetime
    notes: Optional[str] = None

class AppointmentOut(BaseModel):
    id: int; patient_id: int; doctor_name: str
    appointment_time: datetime; updated_time: Optional[datetime]
    delay_minutes: int; status: str; notes: Optional[str]
    patient: Optional[PatientOut]
    class Config: from_attributes = True

class CheckInCreate(BaseModel):
    patient_id: int
    appointment_id: Optional[int] = None

class CheckInOut(BaseModel):
    id: int; patient_id: int; appointment_id: Optional[int]
    checked_in_at: datetime; is_active: bool
    class Config: from_attributes = True

class QueuePush(BaseModel):
    detected_people: int = Field(..., ge=0)
    camera_source: str = "webcam"
    confidence_avg: float = 0.0

class QueueStatusOut(BaseModel):
    detected_people: int; checked_in_patients: int
    estimated_companions: int; active_patients: int
    delay_minutes: int; severity: str; color: str; timestamp: datetime

# Patients
@app.post("/patients", response_model=PatientOut, tags=["Patients"])
def register_patient(body: PatientCreate, db: Session = Depends(get_db)):
    ex = db.query(Patient).filter(Patient.phone == body.phone).first()
    if ex: return ex
    p = Patient(name=body.name, phone=body.phone)
    db.add(p); db.commit(); db.refresh(p); return p

@app.get("/patients", response_model=List[PatientOut], tags=["Patients"])
def list_patients(db: Session = Depends(get_db)):
    return db.query(Patient).all()

@app.get("/patients/{pid}", response_model=PatientOut, tags=["Patients"])
def get_patient(pid: int, db: Session = Depends(get_db)):
    p = db.query(Patient).filter(Patient.id == pid).first()
    if not p: raise HTTPException(404, "Not found")
    return p

# Appointments
@app.post("/appointments", response_model=AppointmentOut, tags=["Appointments"])
def book_appointment(body: AppointmentCreate, bg: BackgroundTasks, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.id == body.patient_id).first()
    if not patient: raise HTTPException(404, "Patient not found")
    log = db.query(QueueLog).order_by(QueueLog.timestamp.desc()).first()
    active = log.active_patients if log else 0
    new_time, delay = apply_delay(body.appointment_time, active)
    appt = Appointment(
        patient_id=body.patient_id, doctor_name=body.doctor_name,
        appointment_time=body.appointment_time,
        updated_time=new_time if delay > 0 else None,
        delay_minutes=delay, status="updated" if delay > 0 else "scheduled",
        notes=body.notes,
    )
    db.add(appt); db.commit(); db.refresh(appt)
    bg.add_task(notify_confirmation, patient.phone, patient.name, new_time, body.doctor_name)
    return appt

@app.get("/appointments", response_model=List[AppointmentOut], tags=["Appointments"])
def list_appointments(db: Session = Depends(get_db)):
    return db.query(Appointment).join(Patient).order_by(Appointment.appointment_time).all()

@app.get("/appointments/{aid}/cancel", tags=["Appointments"])
def cancel_appointment(aid: int, db: Session = Depends(get_db)):
    a = db.query(Appointment).filter(Appointment.id == aid).first()
    if not a: raise HTTPException(404, "Not found")
    a.status = "cancelled"; db.commit()
    return {"message": "Cancelled", "id": aid}

# CheckIn
@app.post("/checkin", response_model=CheckInOut, tags=["CheckIn"])
def check_in(body: CheckInCreate, bg: BackgroundTasks, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.id == body.patient_id).first()
    if not patient: raise HTTPException(404, "Patient not found")
    ex = db.query(CheckIn).filter(CheckIn.patient_id == body.patient_id, CheckIn.is_active == True).first()
    if ex: return ex
    ci = CheckIn(patient_id=body.patient_id, appointment_id=body.appointment_id)
    db.add(ci); db.commit(); db.refresh(ci)
    count = db.query(CheckIn).filter(CheckIn.is_active == True).count()
    bg.add_task(notify_checkin, patient.phone, patient.name, count, calculate_delay(count))
    return ci

@app.post("/checkout/{patient_id}", tags=["CheckIn"])
def check_out(patient_id: int, db: Session = Depends(get_db)):
    ci = db.query(CheckIn).filter(CheckIn.patient_id == patient_id, CheckIn.is_active == True).first()
    if not ci: raise HTTPException(404, "No active check-in")
    ci.is_active = False; ci.checked_out_at = datetime.utcnow(); db.commit()
    return {"message": "Checked out"}

@app.get("/checkins/active", tags=["CheckIn"])
def active_checkins(db: Session = Depends(get_db)):
    rows = db.query(CheckIn).filter(CheckIn.is_active == True).all()
    return {"count": len(rows), "patients": [{"id": r.patient_id, "checked_in_at": r.checked_in_at.isoformat()} for r in rows]}

# Queue
@app.put("/queue/update", tags=["Queue"])
def update_queue(body: QueuePush, bg: BackgroundTasks, db: Session = Depends(get_db)):
    checked_in = db.query(CheckIn).filter(CheckIn.is_active == True).count()
    active, companions = hybrid_patient_count(body.detected_people, checked_in)
    delay = calculate_delay(active)
    log = QueueLog(
        detected_people=body.detected_people, checked_in=checked_in,
        estimated_companions=companions, active_patients=active,
        delay=delay, camera_source=body.camera_source, confidence_avg=body.confidence_avg,
    )
    db.add(log)
    now = datetime.utcnow()
    appts = db.query(Appointment).filter(Appointment.status.in_(["scheduled","updated"]), Appointment.appointment_time >= now).all()
    updated = 0
    for a in appts:
        new_time = a.appointment_time + timedelta(minutes=delay)
        if a.updated_time != new_time:
            old_time = a.updated_time or a.appointment_time
            a.updated_time = new_time; a.delay_minutes = delay
            a.status = "updated" if delay > 0 else "scheduled"
            updated += 1
            if delay > 0:
                bg.add_task(notify_update, a.patient.phone, a.patient.name, old_time, new_time, delay, a.doctor_name)
    db.commit()
    return {"detected_people": body.detected_people, "checked_in": checked_in, "companions": companions, "active_patients": active, "delay_minutes": delay, "appointments_updated": updated}

@app.get("/queue/status", response_model=QueueStatusOut, tags=["Queue"])
def queue_status(db: Session = Depends(get_db)):
    log = db.query(QueueLog).order_by(QueueLog.timestamp.desc()).first()
    if not log:
        return QueueStatusOut(detected_people=0, checked_in_patients=0, estimated_companions=0, active_patients=0, delay_minutes=0, severity="Low", color="#22c55e", timestamp=datetime.utcnow())
    return QueueStatusOut(
        detected_people=log.detected_people, checked_in_patients=log.checked_in,
        estimated_companions=log.estimated_companions, active_patients=log.active_patients,
        delay_minutes=log.delay, severity=queue_severity(log.active_patients),
        color=queue_color(log.active_patients), timestamp=log.timestamp,
    )

@app.get("/queue/history", tags=["Queue"])
def queue_history(limit: int = 100, db: Session = Depends(get_db)):
    logs = db.query(QueueLog).order_by(QueueLog.timestamp.desc()).limit(limit).all()
    return [{"id":l.id,"timestamp":l.timestamp.isoformat(),"detected_people":l.detected_people,"checked_in":l.checked_in,"companions":l.estimated_companions,"active_patients":l.active_patients,"delay":l.delay} for l in reversed(logs)]

@app.get("/stats", tags=["Dashboard"])
def stats(db: Session = Depends(get_db)):
    log = db.query(QueueLog).order_by(QueueLog.timestamp.desc()).first()
    return {
        "total_patients":     db.query(Patient).count(),
        "total_appointments": db.query(Appointment).count(),
        "upcoming":           db.query(Appointment).filter(Appointment.appointment_time >= datetime.utcnow(), Appointment.status != "cancelled").count(),
        "active_checkins":    db.query(CheckIn).filter(CheckIn.is_active == True).count(),
        "detected_people":    log.detected_people if log else 0,
        "checked_in":         log.checked_in if log else 0,
        "companions":         log.estimated_companions if log else 0,
        "active_patients":    log.active_patients if log else 0,
        "current_delay":      log.delay if log else 0,
    }
