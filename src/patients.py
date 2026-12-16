"""Reception records. Run python src/patients.py once to create the table."""
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import JSON, DateTime, String, and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, load_only, mapped_column

from patient_export import HOSPITAL_TZ, export_patients
from database import get_db, get_engine
from schemas import Address, calculate_age


class Base(DeclarativeBase):
    pass


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_uuid: Mapped[UUID] = mapped_column(unique=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(150))
    date_of_birth: Mapped[date | None]
    reported_age: Mapped[int | None]
    sex: Mapped[str | None]
    phone_number: Mapped[str | None]
    phone_digits: Mapped[str] = mapped_column(index=True)
    id_number: Mapped[str | None] = mapped_column(unique=True)
    address: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def patient_number(self) -> str:
        return f"PAT-{self.id:06d}"

    @property
    def age(self) -> int | None:
        if self.date_of_birth:
            return calculate_age(self.date_of_birth.isoformat(), date.today())
        return self.reported_age


class Registration(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=150)
    date_of_birth: date | None = None
    age: int | None = Field(None, ge=0, le=150)
    sex: str | None = Field(None, max_length=40)
    phone_number: str | None = Field(None, max_length=32)
    id_number: str | None = Field(None, max_length=80)
    address: Address = Field(default_factory=Address)

    @field_validator("date_of_birth")
    @classmethod
    def check_date(cls, dob):
        if dob and dob > date.today():
            raise ValueError("Date of birth cannot be in the future.")
        return dob

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, phone):
        if phone and (not re.fullmatch(r"[0-9+(). -]+", phone)
                      or not 7 <= len(re.sub(r"\D", "", phone)) <= 15):
            raise ValueError("Enter a phone number with 7 to 15 digits.")
        return phone


class Record(Registration):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_uuid: UUID
    created_at: datetime
    updated_at: datetime
    patient_number: str


class Summary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_uuid: UUID
    created_at: datetime
    updated_at: datetime
    patient_number: str
    name: str
    sex: str | None
    age: int | None


router = APIRouter(prefix="/patients", tags=["Patients"])


def find_patient(db, patient_id):
    record = db.get(Patient, patient_id)
    if not record:
        raise HTTPException(404, "Patient not found.")
    return record


def save(db, patient, data):
    values = data.model_dump()
    age = values.pop("age")
    patient.reported_age = None if data.date_of_birth else age
    patient.phone_digits = re.sub(r"\D", "", data.phone_number or "")
    values["id_number"] = re.sub(r"\s+", "", data.id_number or "").upper() or None
    for key, value in values.items():
        setattr(patient, key, value)
    db.add(patient)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "That ID number is already registered. Search for the patient first.") from error
    return patient


@router.post("", status_code=201, response_model=Record)
def register(data: Registration, db: Session = Depends(get_db)):
    return save(db, Patient(), data)


class Filters(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_max_length=150, extra="forbid")
    search: str = ""
    registered_from: date | None = None
    registered_to: date | None = None
    updated_from: date | None = None
    updated_to: date | None = None
    dob_from: date | None = None
    dob_to: date | None = None
    min_age: int | None = Field(None, ge=0, le=150)
    max_age: int | None = Field(None, ge=0, le=150)
    sex: str = ""
    name: str = ""
    patient_uuid: UUID | None = None
    patient_number: str = Field("", pattern=r"^(?:[Pp][Aa][Tt]-?)?[0-9]{0,10}$")
    phone_number: str = ""
    id_number: str = ""
    full_address: str = ""
    house_number: str = ""
    street: str = ""
    area: str = ""
    city: str = ""
    district: str = ""
    state: str = ""
    pin_code: str = ""
    country: str = ""
    page: int = Field(1, ge=1, le=1000000)

    @model_validator(mode="after")
    def check_ranges(self):
        for start, end in [(self.registered_from, self.registered_to),
                           (self.updated_from, self.updated_to),
                           (self.dob_from, self.dob_to), (self.min_age, self.max_age)]:
            if start is not None and end is not None and start > end:
                raise ValueError("Range start cannot exceed the end.")
        return self


def birthday_cutoff(years):
    today = date.today()
    try:
        return today.replace(year=today.year - years)
    except ValueError:  # February 29 falls after February 28 in a non-leap year.
        return today.replace(year=today.year - years, day=28)


def filtered_patients(filters):
    f = filters
    query = select(Patient)
    if f.search:
        term = f.search
        normalized = re.sub(r"\s+", "", term).upper()
        matches = [Patient.name.icontains(term, autoescape=True),
                   Patient.id_number.contains(normalized, autoescape=True)]
        if re.fullmatch(r"[0-9+(). -]+", term):
            digits = re.sub(r"\D", "", term)
            if digits:
                matches.append(Patient.phone_digits.contains(digits))
        if re.fullmatch(r"(?:PAT-?)?[0-9]{1,10}", normalized):
            matches.append(Patient.id == int(re.sub(r"\D", "", normalized)))
        try:
            matches.append(Patient.patient_uuid == UUID(term))
        except ValueError:
            pass
        query = query.where(or_(*matches))

    for column, start, end in [(Patient.created_at, f.registered_from, f.registered_to),
                               (Patient.updated_at, f.updated_from, f.updated_to)]:
        if start:
            query = query.where(column >= datetime.combine(start, time.min, HOSPITAL_TZ).astimezone(timezone.utc))
        if end and end < date.max:
            exclusive = datetime.combine(end + timedelta(days=1), time.min, HOSPITAL_TZ)
            query = query.where(column < exclusive.astimezone(timezone.utc))
    dob = Patient.date_of_birth
    if f.dob_from:
        query = query.where(dob >= f.dob_from)
    if f.dob_to:
        query = query.where(dob <= f.dob_to)
    if f.min_age is not None:
        query = query.where(or_(dob <= birthday_cutoff(f.min_age),
                                 and_(dob.is_(None), Patient.reported_age >= f.min_age)))
    if f.max_age is not None:
        query = query.where(or_(dob > birthday_cutoff(f.max_age + 1),
                                 and_(dob.is_(None), Patient.reported_age <= f.max_age)))
    if f.patient_uuid:
        query = query.where(Patient.patient_uuid == f.patient_uuid)
    if f.patient_number:
        query = query.where(Patient.id == int(re.sub(r"\D", "", f.patient_number) or 0))
    if f.sex:
        query = query.where(func.lower(Patient.sex) == f.sex.lower())
    if f.name:
        query = query.where(Patient.name.icontains(f.name, autoescape=True))
    if f.id_number:
        query = query.where(Patient.id_number.contains(re.sub(r"\s+", "", f.id_number).upper(), autoescape=True))
    if f.phone_number:
        digits = re.sub(r"\D", "", f.phone_number)
        if not digits:
            raise HTTPException(422, "Phone filter must contain digits.")
        query = query.where(Patient.phone_digits.contains(digits))
    for key in Address.model_fields:
        value = getattr(f, key)
        if value:
            column = Patient.address[key].as_string()
            if key in ("city", "district", "state", "country", "pin_code"):
                query = query.where(func.lower(func.trim(column)) == value.lower())
            else:
                query = query.where(column.icontains(value, autoescape=True))
    return query.order_by(Patient.id.desc())


@router.get("", response_model=list[Summary])
def search_patients(response: Response, filters: Annotated[Filters, Query()],
                    db: Session = Depends(get_db)):
    query = filtered_patients(filters)
    count = db.scalar(query.with_only_columns(func.count(Patient.id)).order_by(None))
    response.headers["X-Total-Count"] = str(count)
    query = query.options(load_only(
        Patient.id, Patient.patient_uuid, Patient.name, Patient.date_of_birth,
        Patient.sex, Patient.reported_age, Patient.created_at, Patient.updated_at,
        raiseload=True,
    ))
    return db.scalars(query.offset((filters.page - 1) * 30).limit(30)).all()


@router.get("/export", response_class=Response)
def download_patients(filters: Annotated[Filters, Query()], db: Session = Depends(get_db)):
    query = filtered_patients(filters).execution_options(yield_per=500)
    response = export_patients(db.scalars(query))
    db.close()  # Release the connection before streaming to a slow client.
    return response


@router.get("/{patient_id}", response_model=Record)
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    return find_patient(db, patient_id)


@router.put("/{patient_id}", response_model=Record)
def update_patient(patient_id: int, data: Registration, request: Request, db: Session = Depends(get_db)):
    patient = db.get(Patient, patient_id, with_for_update=True)
    if patient is None:
        raise HTTPException(404, "Patient not found.")
    version = request.headers.get("x-record-version")
    if request.state.production and not version:
        raise HTTPException(428, "Open the current patient record before editing.")
    if version and patient.updated_at.isoformat() != version.replace("Z", "+00:00"):
        raise HTTPException(409, "This record changed. Reopen it before saving your changes.")
    return save(db, patient, data)


if __name__ == "__main__":
    with get_engine().begin() as connection:
        Base.metadata.create_all(connection)
        # PostgreSQL evaluates the volatile default separately for each existing row.
        connection.execute(text("""
            ALTER TABLE patients ADD COLUMN IF NOT EXISTS patient_uuid
            uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE
        """))
        connection.execute(text("""
            ALTER TABLE patients ALTER COLUMN patient_uuid SET DEFAULT gen_random_uuid()
        """))
