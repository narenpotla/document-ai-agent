"""Pydantic models describing the structured extraction response."""

from pydantic import BaseModel
from typing import Optional


class Address(BaseModel):
    """Optional components of a mailing or residential address."""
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
    name: Optional[str] = None
    sex: Optional[str] = None
    age: Optional[int] = None
    date_of_birth: Optional[str] = None
    address: Address = Address()
    id_number: Optional[str] = None
