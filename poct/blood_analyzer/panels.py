"""
Test Panel Definitions

Defines test panels and their configurations for blood analyzers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4


class TestPanel(Enum):
    """Types of test panels available."""

    # Hematology
    CBC = "cbc"  # Complete Blood Count
    CBC_DIFF = "cbc_diff"  # CBC with Differential

    # Chemistry
    BMP = "bmp"  # Basic Metabolic Panel
    CMP = "cmp"  # Comprehensive Metabolic Panel
    LIPID = "lipid"  # Lipid Panel
    LFT = "lft"  # Liver Function Tests
    RFT = "rft"  # Renal Function Tests

    # Coagulation
    PT_INR = "pt_inr"  # Prothrombin Time / INR
    APTT = "aptt"  # Activated Partial Thromboplastin Time

    # Special tests
    HBA1C = "hba1c"  # Hemoglobin A1c
    CARDIAC = "cardiac"  # Cardiac Panel (Troponin, BNP)
    CRP = "crp"  # C-Reactive Protein
    BLOOD_GAS = "blood_gas"  # Blood Gas Analysis


class SampleType(Enum):
    """Types of blood samples."""

    WHOLE_BLOOD = "whole_blood"
    PLASMA = "plasma"
    SERUM = "serum"
    CAPILLARY = "capillary"


class FlagStatus(Enum):
    """Result flag status."""

    NORMAL = "normal"
    LOW = "low"
    HIGH = "high"
    CRITICAL_LOW = "critical_low"
    CRITICAL_HIGH = "critical_high"
    ABNORMAL = "abnormal"


@dataclass
class ReferenceRange:
    """Reference range for a test parameter."""

    low: float
    high: float
    unit: str
    critical_low: Optional[float] = None
    critical_high: Optional[float] = None
    age_group: str = "adult"
    sex: str = "all"

    def get_flag(self, value: float) -> FlagStatus:
        """Determine flag status for a value."""
        if self.critical_low is not None and value < self.critical_low:
            return FlagStatus.CRITICAL_LOW
        if self.critical_high is not None and value > self.critical_high:
            return FlagStatus.CRITICAL_HIGH
        if value < self.low:
            return FlagStatus.LOW
        if value > self.high:
            return FlagStatus.HIGH
        return FlagStatus.NORMAL

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "low": self.low,
            "high": self.high,
            "unit": self.unit,
            "critical_low": self.critical_low,
            "critical_high": self.critical_high,
        }


@dataclass
class TestParameter:
    """A single test parameter within a panel."""

    name: str
    abbreviation: str
    value: float
    unit: str
    reference_range: ReferenceRange
    flag: FlagStatus = FlagStatus.NORMAL

    def __post_init__(self) -> None:
        """Calculate flag from reference range."""
        self.flag = self.reference_range.get_flag(self.value)

    @property
    def is_abnormal(self) -> bool:
        """Check if value is outside normal range."""
        return self.flag != FlagStatus.NORMAL

    @property
    def is_critical(self) -> bool:
        """Check if value is in critical range."""
        return self.flag in [FlagStatus.CRITICAL_LOW, FlagStatus.CRITICAL_HIGH]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "name": self.name,
            "abbreviation": self.abbreviation,
            "value": self.value,
            "unit": self.unit,
            "reference_range": self.reference_range.to_dict(),
            "flag": self.flag.value,
            "is_abnormal": self.is_abnormal,
            "is_critical": self.is_critical,
        }


@dataclass
class PanelConfiguration:
    """Configuration for a test panel."""

    panel: TestPanel
    name: str
    parameters: list[str]
    sample_type: SampleType
    sample_volume_ul: float
    turnaround_time_seconds: int

    # CLIA complexity
    complexity: str = "moderate"  # waived, moderate, high

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "panel": self.panel.value,
            "name": self.name,
            "parameters": self.parameters,
            "sample_type": self.sample_type.value,
            "sample_volume_ul": self.sample_volume_ul,
            "turnaround_time_seconds": self.turnaround_time_seconds,
            "complexity": self.complexity,
        }


# Standard panel configurations
PANEL_CONFIGS: dict[TestPanel, PanelConfiguration] = {
    TestPanel.CBC: PanelConfiguration(
        panel=TestPanel.CBC,
        name="Complete Blood Count",
        parameters=["WBC", "RBC", "HGB", "HCT", "MCV", "MCH", "MCHC", "PLT"],
        sample_type=SampleType.WHOLE_BLOOD,
        sample_volume_ul=50.0,
        turnaround_time_seconds=60,
        complexity="waived",
    ),
    TestPanel.CBC_DIFF: PanelConfiguration(
        panel=TestPanel.CBC_DIFF,
        name="Complete Blood Count with Differential",
        parameters=[
            "WBC", "RBC", "HGB", "HCT", "MCV", "MCH", "MCHC", "PLT",
            "NEU%", "LYM%", "MONO%", "EOS%", "BASO%",
            "NEU#", "LYM#", "MONO#", "EOS#", "BASO#",
        ],
        sample_type=SampleType.WHOLE_BLOOD,
        sample_volume_ul=50.0,
        turnaround_time_seconds=90,
        complexity="moderate",
    ),
    TestPanel.BMP: PanelConfiguration(
        panel=TestPanel.BMP,
        name="Basic Metabolic Panel",
        parameters=["GLU", "BUN", "CREA", "NA", "K", "CL", "CO2", "CA"],
        sample_type=SampleType.SERUM,
        sample_volume_ul=100.0,
        turnaround_time_seconds=120,
        complexity="waived",
    ),
    TestPanel.CMP: PanelConfiguration(
        panel=TestPanel.CMP,
        name="Comprehensive Metabolic Panel",
        parameters=[
            "GLU", "BUN", "CREA", "NA", "K", "CL", "CO2", "CA",
            "TP", "ALB", "TBIL", "ALP", "AST", "ALT",
        ],
        sample_type=SampleType.SERUM,
        sample_volume_ul=150.0,
        turnaround_time_seconds=180,
        complexity="moderate",
    ),
    TestPanel.LIPID: PanelConfiguration(
        panel=TestPanel.LIPID,
        name="Lipid Panel",
        parameters=["CHOL", "TRIG", "HDL", "LDL", "VLDL"],
        sample_type=SampleType.SERUM,
        sample_volume_ul=80.0,
        turnaround_time_seconds=120,
        complexity="waived",
    ),
    TestPanel.PT_INR: PanelConfiguration(
        panel=TestPanel.PT_INR,
        name="Prothrombin Time / INR",
        parameters=["PT", "INR"],
        sample_type=SampleType.WHOLE_BLOOD,
        sample_volume_ul=25.0,
        turnaround_time_seconds=60,
        complexity="waived",
    ),
    TestPanel.APTT: PanelConfiguration(
        panel=TestPanel.APTT,
        name="Activated Partial Thromboplastin Time",
        parameters=["APTT"],
        sample_type=SampleType.PLASMA,
        sample_volume_ul=50.0,
        turnaround_time_seconds=60,
        complexity="moderate",
    ),
    TestPanel.HBA1C: PanelConfiguration(
        panel=TestPanel.HBA1C,
        name="Hemoglobin A1c",
        parameters=["HBA1C"],
        sample_type=SampleType.WHOLE_BLOOD,
        sample_volume_ul=4.0,
        turnaround_time_seconds=180,
        complexity="waived",
    ),
}


@dataclass
class PanelResult:
    """
    Result from a test panel.

    Contains all parameters and metadata for a panel test.
    """

    panel: TestPanel
    result_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)

    # Sample information
    sample_id: Optional[str] = None
    sample_type: SampleType = SampleType.WHOLE_BLOOD

    # Patient/device information
    patient_id: Optional[str] = None
    device_id: Optional[str] = None
    operator_id: Optional[str] = None

    # Results
    parameters: list[TestParameter] = field(default_factory=list)

    # Quality indicators
    is_valid: bool = True
    quality_flags: list[str] = field(default_factory=list)

    @property
    def has_critical_values(self) -> bool:
        """Check if any values are in critical range."""
        return any(p.is_critical for p in self.parameters)

    @property
    def has_abnormal_values(self) -> bool:
        """Check if any values are abnormal."""
        return any(p.is_abnormal for p in self.parameters)

    @property
    def abnormal_parameters(self) -> list[TestParameter]:
        """Get list of abnormal parameters."""
        return [p for p in self.parameters if p.is_abnormal]

    def get_parameter(self, abbreviation: str) -> Optional[TestParameter]:
        """Get a specific parameter by abbreviation."""
        for param in self.parameters:
            if param.abbreviation == abbreviation:
                return param
        return None

    def get_value(self, abbreviation: str) -> Optional[float]:
        """Get value of a specific parameter."""
        param = self.get_parameter(abbreviation)
        return param.value if param else None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "result_id": self.result_id,
            "panel": self.panel.value,
            "timestamp": self.timestamp.isoformat(),
            "sample_id": self.sample_id,
            "sample_type": self.sample_type.value,
            "patient_id": self.patient_id,
            "device_id": self.device_id,
            "parameters": [p.to_dict() for p in self.parameters],
            "is_valid": self.is_valid,
            "has_critical_values": self.has_critical_values,
            "has_abnormal_values": self.has_abnormal_values,
            "quality_flags": self.quality_flags,
        }

    def __repr__(self) -> str:
        return (
            f"PanelResult(panel={self.panel.value}, "
            f"parameters={len(self.parameters)}, "
            f"abnormal={self.has_abnormal_values})"
        )
