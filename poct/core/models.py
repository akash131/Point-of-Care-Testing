"""
Core Data Models

Defines shared data models for patients, samples, and test results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, date
from enum import Enum
from typing import Any, Optional
from uuid import uuid4


class Gender(Enum):
    """Patient gender."""

    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    UNKNOWN = "unknown"


class SampleStatus(Enum):
    """Status of a sample."""

    COLLECTED = "collected"
    RECEIVED = "received"
    IN_PROCESS = "in_process"
    COMPLETED = "completed"
    REJECTED = "rejected"


class OrderStatus(Enum):
    """Status of a test order."""

    ORDERED = "ordered"
    COLLECTED = "collected"
    IN_PROGRESS = "in_progress"
    RESULTED = "resulted"
    VERIFIED = "verified"
    CANCELLED = "cancelled"


@dataclass
class Patient:
    """
    Patient information for POCT testing.

    Contains demographic information needed for test ordering
    and result interpretation.
    """

    patient_id: str = field(default_factory=lambda: str(uuid4()))
    first_name: str = ""
    last_name: str = ""
    date_of_birth: Optional[date] = None
    gender: Gender = Gender.UNKNOWN
    medical_record_number: Optional[str] = None

    # Contact information
    phone: Optional[str] = None
    email: Optional[str] = None

    # Clinical information
    weight_kg: Optional[float] = None
    height_cm: Optional[float] = None

    @property
    def full_name(self) -> str:
        """Get full name."""
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def age(self) -> Optional[int]:
        """Calculate age in years."""
        if self.date_of_birth is None:
            return None
        today = date.today()
        years = today.year - self.date_of_birth.year
        if (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day):
            years -= 1
        return years

    @property
    def bmi(self) -> Optional[float]:
        """Calculate BMI if weight and height available."""
        if self.weight_kg and self.height_cm:
            height_m = self.height_cm / 100
            return round(self.weight_kg / (height_m ** 2), 1)
        return None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "patient_id": self.patient_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "full_name": self.full_name,
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "age": self.age,
            "gender": self.gender.value,
            "medical_record_number": self.medical_record_number,
            "weight_kg": self.weight_kg,
            "height_cm": self.height_cm,
            "bmi": self.bmi,
        }

    def __repr__(self) -> str:
        return f"Patient(id={self.patient_id[:8]}, name='{self.full_name}')"


@dataclass
class Sample:
    """
    Biological sample for testing.

    Tracks sample collection, handling, and testing status.
    """

    sample_id: str = field(default_factory=lambda: str(uuid4()))
    sample_type: str = "blood"  # blood, urine, saliva, swab, etc.
    patient_id: Optional[str] = None

    # Collection information
    collection_time: datetime = field(default_factory=datetime.now)
    collected_by: Optional[str] = None
    collection_site: Optional[str] = None

    # Sample details
    volume_ul: Optional[float] = None
    container_type: Optional[str] = None
    anticoagulant: Optional[str] = None  # EDTA, heparin, citrate, none

    # Status
    status: SampleStatus = SampleStatus.COLLECTED
    received_time: Optional[datetime] = None

    # Quality indicators
    is_hemolyzed: bool = False
    is_lipemic: bool = False
    is_icteric: bool = False

    @property
    def is_acceptable(self) -> bool:
        """Check if sample is acceptable for testing."""
        return self.status != SampleStatus.REJECTED and not (
            self.is_hemolyzed or self.is_lipemic or self.is_icteric
        )

    @property
    def age_minutes(self) -> float:
        """Calculate sample age in minutes."""
        return (datetime.now() - self.collection_time).total_seconds() / 60

    def receive(self) -> None:
        """Mark sample as received."""
        self.status = SampleStatus.RECEIVED
        self.received_time = datetime.now()

    def reject(self, reason: str = "") -> None:
        """Reject sample."""
        self.status = SampleStatus.REJECTED

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "sample_id": self.sample_id,
            "sample_type": self.sample_type,
            "patient_id": self.patient_id,
            "collection_time": self.collection_time.isoformat(),
            "collected_by": self.collected_by,
            "status": self.status.value,
            "volume_ul": self.volume_ul,
            "is_acceptable": self.is_acceptable,
            "quality": {
                "hemolyzed": self.is_hemolyzed,
                "lipemic": self.is_lipemic,
                "icteric": self.is_icteric,
            },
        }


@dataclass
class TestOrder:
    """
    Test order for POCT.

    Represents an order for one or more tests on a sample.
    """

    order_id: str = field(default_factory=lambda: str(uuid4()))
    patient_id: Optional[str] = None
    sample_id: Optional[str] = None

    # Order details
    tests_ordered: list[str] = field(default_factory=list)
    ordering_provider: Optional[str] = None
    order_time: datetime = field(default_factory=datetime.now)

    # Clinical information
    diagnosis_codes: list[str] = field(default_factory=list)
    clinical_notes: Optional[str] = None
    priority: str = "routine"  # stat, routine, urgent

    # Status
    status: OrderStatus = OrderStatus.ORDERED

    def add_test(self, test: str) -> None:
        """Add a test to the order."""
        if test not in self.tests_ordered:
            self.tests_ordered.append(test)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "sample_id": self.sample_id,
            "tests_ordered": self.tests_ordered,
            "ordering_provider": self.ordering_provider,
            "order_time": self.order_time.isoformat(),
            "priority": self.priority,
            "status": self.status.value,
        }


@dataclass
class TestResultBase:
    """
    Base class for test results.

    Common attributes for all test result types.
    """

    result_id: str = field(default_factory=lambda: str(uuid4()))
    order_id: Optional[str] = None
    patient_id: Optional[str] = None
    sample_id: Optional[str] = None
    device_id: Optional[str] = None

    # Timing
    test_time: datetime = field(default_factory=datetime.now)
    result_time: Optional[datetime] = None

    # Operator
    performed_by: Optional[str] = None
    verified_by: Optional[str] = None

    # Status
    is_verified: bool = False
    is_final: bool = False

    # Flags
    has_critical_values: bool = False
    critical_values_reported: bool = False
    critical_values_reported_to: Optional[str] = None
    critical_values_reported_time: Optional[datetime] = None

    def verify(self, verifier: str) -> None:
        """Verify the result."""
        self.is_verified = True
        self.verified_by = verifier
        self.result_time = datetime.now()

    def finalize(self) -> None:
        """Mark result as final."""
        self.is_final = True
        self.result_time = datetime.now()

    def report_critical(self, reported_to: str) -> None:
        """Record critical value reporting."""
        self.critical_values_reported = True
        self.critical_values_reported_to = reported_to
        self.critical_values_reported_time = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "result_id": self.result_id,
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "sample_id": self.sample_id,
            "device_id": self.device_id,
            "test_time": self.test_time.isoformat(),
            "result_time": self.result_time.isoformat() if self.result_time else None,
            "performed_by": self.performed_by,
            "verified_by": self.verified_by,
            "is_verified": self.is_verified,
            "is_final": self.is_final,
            "critical_values": {
                "has_critical": self.has_critical_values,
                "reported": self.critical_values_reported,
                "reported_to": self.critical_values_reported_to,
            },
        }
