"""
API Schemas

Pydantic models for API request/response validation.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class TestPanelEnum(str, Enum):
    """Test panel types."""

    CBC = "cbc"
    CBC_DIFF = "cbc_diff"
    BMP = "bmp"
    CMP = "cmp"
    LIPID = "lipid"
    PT_INR = "pt_inr"
    APTT = "aptt"
    HBA1C = "hba1c"


class QCLevelEnum(str, Enum):
    """QC levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class DeviceStatusEnum(str, Enum):
    """Device status."""

    READY = "ready"
    RUNNING = "running"
    ERROR = "error"
    CALIBRATING = "calibrating"
    OFFLINE = "offline"


# Request Schemas


class TestRequest(BaseModel):
    """Request to run a test."""

    panel: TestPanelEnum
    patient_id: Optional[str] = None
    sample_id: Optional[str] = None
    operator_id: Optional[str] = None
    priority: str = "routine"

    class Config:
        use_enum_values = True


class QCRequest(BaseModel):
    """Request to run QC."""

    analyte: str
    qc_level: QCLevelEnum = QCLevelEnum.NORMAL
    lot_number: str
    measured_value: float
    operator_id: Optional[str] = None

    class Config:
        use_enum_values = True


class CalibrationRequest(BaseModel):
    """Request to perform calibration."""

    analyte: str
    concentrations: list[float]
    signals: list[float]
    operator_id: Optional[str] = None


class PatientRequest(BaseModel):
    """Patient information."""

    first_name: str
    last_name: str
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    medical_record_number: Optional[str] = None


# Response Schemas


class ParameterResult(BaseModel):
    """Single parameter result."""

    name: str
    abbreviation: str
    value: float
    unit: str
    reference_low: float
    reference_high: float
    flag: str
    is_critical: bool = False


class TestResponse(BaseModel):
    """Response from a test run."""

    result_id: str
    panel: str
    timestamp: datetime
    parameters: list[ParameterResult]
    is_valid: bool
    has_critical_values: bool
    device_id: Optional[str] = None
    patient_id: Optional[str] = None


class QCResponse(BaseModel):
    """Response from a QC run."""

    result_id: str
    analyte: str
    qc_level: str
    target_value: float
    measured_value: float
    z_score: float
    passed: bool
    violation: Optional[str] = None
    timestamp: datetime


class CalibrationResponse(BaseModel):
    """Response from calibration."""

    record_id: str
    analyte: str
    passed: bool
    r_squared: float
    valid_until: Optional[datetime] = None
    failure_reason: Optional[str] = None


class DeviceStatus(BaseModel):
    """Device status response."""

    device_id: str
    name: str
    status: DeviceStatusEnum
    is_calibrated: bool
    test_count: int
    last_test: Optional[datetime] = None
    last_qc: Optional[datetime] = None
    reagent_warnings: list[str] = []


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str
    timestamp: datetime
    devices: dict[str, str] = {}


class ErrorResponse(BaseModel):
    """Error response."""

    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.now)
