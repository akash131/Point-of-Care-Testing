"""
Lateral Flow Assay Configuration

Defines assay types and configurations for various lateral flow immunoassays.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional
from uuid import uuid4


class AssayType(Enum):
    """Types of lateral flow assays."""

    # Infectious diseases
    COVID_ANTIGEN = "covid_antigen"
    COVID_ANTIBODY = "covid_antibody"
    INFLUENZA_A = "influenza_a"
    INFLUENZA_B = "influenza_b"
    INFLUENZA_AB = "influenza_ab"
    RSV = "rsv"  # Respiratory Syncytial Virus
    STREP_A = "strep_a"
    HIV = "hiv"
    MALARIA = "malaria"
    DENGUE = "dengue"
    HEPATITIS_B = "hepatitis_b"
    HEPATITIS_C = "hepatitis_c"

    # Reproductive health
    PREGNANCY_HCG = "pregnancy_hcg"
    OVULATION_LH = "ovulation_lh"
    FSH = "fsh"

    # Cardiac markers
    TROPONIN = "troponin"
    BNP = "bnp"  # B-type Natriuretic Peptide
    D_DIMER = "d_dimer"
    MYOGLOBIN = "myoglobin"

    # Drug screening
    DRUG_MULTI_PANEL = "drug_multi_panel"
    DRUG_THC = "drug_thc"
    DRUG_COCAINE = "drug_cocaine"
    DRUG_AMPHETAMINE = "drug_amphetamine"
    DRUG_OPIATES = "drug_opiates"

    # Other biomarkers
    CRP = "crp"  # C-Reactive Protein
    PROCALCITONIN = "procalcitonin"
    PSA = "psa"  # Prostate-Specific Antigen
    FOB = "fob"  # Fecal Occult Blood
    H_PYLORI = "h_pylori"

    # Food safety
    ALLERGEN_GLUTEN = "allergen_gluten"
    ALLERGEN_PEANUT = "allergen_peanut"

    # Custom
    CUSTOM = "custom"


class SampleType(Enum):
    """Types of samples for lateral flow assays."""

    BLOOD = "blood"
    SERUM = "serum"
    PLASMA = "plasma"
    URINE = "urine"
    SALIVA = "saliva"
    NASAL_SWAB = "nasal_swab"
    THROAT_SWAB = "throat_swab"
    STOOL = "stool"
    FOOD_EXTRACT = "food_extract"


class ResultType(Enum):
    """Type of result from lateral flow assay."""

    QUALITATIVE = "qualitative"  # Positive/Negative
    SEMI_QUANTITATIVE = "semi_quantitative"  # Weak/Moderate/Strong
    QUANTITATIVE = "quantitative"  # Numerical value


@dataclass
class TestLineConfig:
    """Configuration for a test line on the strip."""

    name: str
    position_mm: float  # Distance from sample pad
    target_analyte: str
    cutoff_intensity: float = 0.1  # Minimum intensity for positive
    is_control: bool = False

    # For quantitative assays
    calibration_curve: Optional[list[tuple[float, float]]] = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "name": self.name,
            "position_mm": self.position_mm,
            "target_analyte": self.target_analyte,
            "cutoff_intensity": self.cutoff_intensity,
            "is_control": self.is_control,
        }


@dataclass
class AssayConfiguration:
    """
    Configuration for a lateral flow assay.

    Defines the physical layout and interpretation rules for a specific
    assay type.
    """

    assay_type: AssayType
    name: str
    sample_type: SampleType
    result_type: ResultType = ResultType.QUALITATIVE

    # Strip dimensions
    strip_length_mm: float = 60.0
    strip_width_mm: float = 5.0

    # Zone positions (from sample application point)
    sample_pad_length_mm: float = 15.0
    conjugate_pad_length_mm: float = 5.0
    test_zone_start_mm: float = 25.0
    test_zone_end_mm: float = 45.0
    absorbent_pad_start_mm: float = 50.0

    # Test lines
    test_lines: list[TestLineConfig] = field(default_factory=list)

    # Timing
    read_time_min: float = 15.0  # Minutes after sample application
    max_read_time_min: float = 30.0  # Maximum valid read time

    # Sample requirements
    sample_volume_ul: float = 100.0  # Microliters

    def __post_init__(self) -> None:
        """Initialize default test lines if not provided."""
        if not self.test_lines:
            self.test_lines = self._default_test_lines()

    def _default_test_lines(self) -> list[TestLineConfig]:
        """Generate default test line configuration."""
        return [
            TestLineConfig(
                name="Test",
                position_mm=30.0,
                target_analyte=self.assay_type.value,
                cutoff_intensity=0.1,
                is_control=False,
            ),
            TestLineConfig(
                name="Control",
                position_mm=40.0,
                target_analyte="control_antibody",
                cutoff_intensity=0.1,
                is_control=True,
            ),
        ]

    @property
    def control_line(self) -> Optional[TestLineConfig]:
        """Get the control line configuration."""
        for line in self.test_lines:
            if line.is_control:
                return line
        return None

    @property
    def test_line(self) -> Optional[TestLineConfig]:
        """Get the primary test line configuration."""
        for line in self.test_lines:
            if not line.is_control:
                return line
        return None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "assay_type": self.assay_type.value,
            "name": self.name,
            "sample_type": self.sample_type.value,
            "result_type": self.result_type.value,
            "dimensions": {
                "strip_length_mm": self.strip_length_mm,
                "strip_width_mm": self.strip_width_mm,
            },
            "zones": {
                "sample_pad_length_mm": self.sample_pad_length_mm,
                "test_zone_start_mm": self.test_zone_start_mm,
                "test_zone_end_mm": self.test_zone_end_mm,
            },
            "test_lines": [line.to_dict() for line in self.test_lines],
            "timing": {
                "read_time_min": self.read_time_min,
                "max_read_time_min": self.max_read_time_min,
            },
        }


# Pre-defined assay configurations
ASSAY_CONFIGS: dict[AssayType, AssayConfiguration] = {
    AssayType.COVID_ANTIGEN: AssayConfiguration(
        assay_type=AssayType.COVID_ANTIGEN,
        name="SARS-CoV-2 Antigen Rapid Test",
        sample_type=SampleType.NASAL_SWAB,
        result_type=ResultType.QUALITATIVE,
        test_lines=[
            TestLineConfig(
                name="T",
                position_mm=28.0,
                target_analyte="SARS-CoV-2 nucleocapsid",
                cutoff_intensity=0.08,
            ),
            TestLineConfig(
                name="C",
                position_mm=38.0,
                target_analyte="control",
                cutoff_intensity=0.1,
                is_control=True,
            ),
        ],
        read_time_min=15.0,
        max_read_time_min=30.0,
    ),
    AssayType.PREGNANCY_HCG: AssayConfiguration(
        assay_type=AssayType.PREGNANCY_HCG,
        name="Pregnancy Test (hCG)",
        sample_type=SampleType.URINE,
        result_type=ResultType.QUALITATIVE,
        test_lines=[
            TestLineConfig(
                name="T",
                position_mm=25.0,
                target_analyte="hCG",
                cutoff_intensity=0.1,
            ),
            TestLineConfig(
                name="C",
                position_mm=35.0,
                target_analyte="control",
                cutoff_intensity=0.1,
                is_control=True,
            ),
        ],
        read_time_min=3.0,
        max_read_time_min=10.0,
        sample_volume_ul=50.0,
    ),
    AssayType.INFLUENZA_AB: AssayConfiguration(
        assay_type=AssayType.INFLUENZA_AB,
        name="Influenza A+B Rapid Test",
        sample_type=SampleType.NASAL_SWAB,
        result_type=ResultType.QUALITATIVE,
        test_lines=[
            TestLineConfig(
                name="A",
                position_mm=25.0,
                target_analyte="Influenza A nucleoprotein",
                cutoff_intensity=0.1,
            ),
            TestLineConfig(
                name="B",
                position_mm=32.0,
                target_analyte="Influenza B nucleoprotein",
                cutoff_intensity=0.1,
            ),
            TestLineConfig(
                name="C",
                position_mm=40.0,
                target_analyte="control",
                cutoff_intensity=0.1,
                is_control=True,
            ),
        ],
        read_time_min=10.0,
        max_read_time_min=20.0,
    ),
    AssayType.TROPONIN: AssayConfiguration(
        assay_type=AssayType.TROPONIN,
        name="Cardiac Troponin I Rapid Test",
        sample_type=SampleType.BLOOD,
        result_type=ResultType.SEMI_QUANTITATIVE,
        test_lines=[
            TestLineConfig(
                name="T",
                position_mm=28.0,
                target_analyte="cTnI",
                cutoff_intensity=0.05,
                calibration_curve=[(0.0, 0.0), (0.1, 0.3), (1.0, 0.6), (10.0, 0.9)],
            ),
            TestLineConfig(
                name="C",
                position_mm=38.0,
                target_analyte="control",
                cutoff_intensity=0.1,
                is_control=True,
            ),
        ],
        read_time_min=15.0,
        max_read_time_min=20.0,
        sample_volume_ul=120.0,
    ),
}


class LateralFlowAssay:
    """
    Represents a lateral flow assay test.

    Manages the test workflow from sample application to result.
    """

    def __init__(
        self,
        config: AssayConfiguration,
        test_id: Optional[str] = None,
    ) -> None:
        """
        Initialize a lateral flow assay.

        Args:
            config: Assay configuration
            test_id: Optional unique identifier
        """
        self.config = config
        self.test_id = test_id or str(uuid4())

        self._sample_applied = False
        self._sample_applied_time: Optional[float] = None
        self._is_read = False
        self._result: Optional[Any] = None

    @classmethod
    def create(cls, assay_type: AssayType) -> LateralFlowAssay:
        """
        Create an assay from a predefined type.

        Args:
            assay_type: Type of assay

        Returns:
            Configured LateralFlowAssay
        """
        if assay_type in ASSAY_CONFIGS:
            config = ASSAY_CONFIGS[assay_type]
        else:
            config = AssayConfiguration(
                assay_type=assay_type,
                name=assay_type.value,
                sample_type=SampleType.BLOOD,
            )
        return cls(config)

    @property
    def is_ready_to_read(self) -> bool:
        """Check if assay is ready to be read."""
        if not self._sample_applied:
            return False
        # In real implementation, would check elapsed time
        return True

    @property
    def assay_type(self) -> AssayType:
        """Get assay type."""
        return self.config.assay_type

    def apply_sample(self) -> None:
        """Record sample application."""
        self._sample_applied = True
        import time
        self._sample_applied_time = time.time()

    def get_status(self) -> dict[str, Any]:
        """Get assay status."""
        return {
            "test_id": self.test_id,
            "assay_type": self.config.assay_type.value,
            "sample_applied": self._sample_applied,
            "is_read": self._is_read,
            "ready_to_read": self.is_ready_to_read,
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize assay to dictionary."""
        return {
            "test_id": self.test_id,
            "config": self.config.to_dict(),
            "sample_applied": self._sample_applied,
            "is_read": self._is_read,
        }

    def __repr__(self) -> str:
        return f"LateralFlowAssay(type={self.config.assay_type.value}, id={self.test_id[:8]})"
