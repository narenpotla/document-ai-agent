"""Pydantic models describing the structured extraction response."""

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


def calculate_age(dob: str, today: date) -> Optional[int]:
    """Return completed years for a valid, non-future YYYY-MM-DD date."""
    try:
        birth = date.fromisoformat(dob)
    except ValueError:
        return None
    if birth > today or birth.isoformat() != dob:
        return None

    before_birthday = (today.month, today.day) < (birth.month, birth.day)
    return today.year - birth.year - before_birthday


class Address(BaseModel):
    """Optional components of a mailing or residential address."""
    model_config = ConfigDict(str_max_length=512, str_strip_whitespace=True)
    full_address: Optional[str] = None
    house_number: Optional[str] = None
    street: Optional[str] = None
    area: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    pin_code: Optional[str] = None


class ExtractedData(BaseModel):
    """Identity and address information extracted from one document page."""
    model_config = ConfigDict(str_max_length=512, str_strip_whitespace=True)
    name: Optional[str] = None
    sex: Optional[str] = None
    age: Optional[int] = None
    date_of_birth: Optional[str] = None
    phone_number: Optional[str] = None
    address: Address = Field(default_factory=Address)
    id_number: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def derive_age(cls, data):
        if isinstance(data, dict) and isinstance(data.get("date_of_birth"), str):
            age = calculate_age(data["date_of_birth"], date.today())
            if age is not None:
                return {**data, "age": age}
        return data
