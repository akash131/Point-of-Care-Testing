"""
Hematology Analysis

Provides complete blood count (CBC) and differential analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

import numpy as np

from poct.blood_analyzer.panels import (
    TestPanel,
    PanelResult,
    TestParameter,
    ReferenceRange,
    FlagStatus,
)


# Reference ranges for hematology parameters (adult values)
HEMATOLOGY_REFERENCE_RANGES = {
    "WBC": ReferenceRange(4.5, 11.0, "×10^9/L", critical_low=2.0, critical_high=30.0),
    "RBC": ReferenceRange(4.5, 5.5, "×10^12/L", critical_low=2.5, critical_high=7.0),
    "HGB": ReferenceRange(13.5, 17.5, "g/dL", critical_low=7.0, critical_high=20.0),
    "HCT": ReferenceRange(38.0, 50.0, "%", critical_low=20.0, critical_high=60.0),
    "MCV": ReferenceRange(80.0, 100.0, "fL"),
    "MCH": ReferenceRange(27.0, 33.0, "pg"),
    "MCHC": ReferenceRange(32.0, 36.0, "g/dL"),
    "RDW": ReferenceRange(11.5, 14.5, "%"),
    "PLT": ReferenceRange(150.0, 400.0, "×10^9/L", critical_low=50.0, critical_high=1000.0),
    "MPV": ReferenceRange(7.5, 11.5, "fL"),
    # Differential percentages
    "NEU%": ReferenceRange(40.0, 70.0, "%"),
    "LYM%": ReferenceRange(20.0, 40.0, "%"),
    "MONO%": ReferenceRange(2.0, 8.0, "%"),
    "EOS%": ReferenceRange(1.0, 4.0, "%"),
    "BASO%": ReferenceRange(0.0, 1.0, "%"),
    # Differential absolute counts
    "NEU#": ReferenceRange(1.8, 7.7, "×10^9/L", critical_low=0.5),
    "LYM#": ReferenceRange(1.0, 4.0, "×10^9/L", critical_low=0.5),
    "MONO#": ReferenceRange(0.2, 0.8, "×10^9/L"),
    "EOS#": ReferenceRange(0.0, 0.4, "×10^9/L"),
    "BASO#": ReferenceRange(0.0, 0.1, "×10^9/L"),
}


@dataclass
class RBCIndices:
    """Red blood cell indices."""

    mcv: float  # Mean Corpuscular Volume (fL)
    mch: float  # Mean Corpuscular Hemoglobin (pg)
    mchc: float  # Mean Corpuscular Hemoglobin Concentration (g/dL)
    rdw: float  # Red Cell Distribution Width (%)

    @classmethod
    def calculate(cls, rbc: float, hgb: float, hct: float) -> RBCIndices:
        """
        Calculate RBC indices from primary values.

        Args:
            rbc: RBC count (×10^12/L)
            hgb: Hemoglobin (g/dL)
            hct: Hematocrit (%)

        Returns:
            Calculated indices
        """
        # MCV = HCT / RBC × 10
        mcv = (hct / rbc) * 10 if rbc > 0 else 0

        # MCH = HGB / RBC × 10
        mch = (hgb / rbc) * 10 if rbc > 0 else 0

        # MCHC = HGB / HCT × 100
        mchc = (hgb / hct) * 100 if hct > 0 else 0

        # RDW - would be measured, simulate with normal value
        rdw = 13.0 + np.random.normal(0, 0.5)

        return cls(
            mcv=round(mcv, 1),
            mch=round(mch, 1),
            mchc=round(mchc, 1),
            rdw=round(rdw, 1),
        )

    def to_dict(self) -> dict[str, float]:
        """Serialize to dictionary."""
        return {
            "mcv": self.mcv,
            "mch": self.mch,
            "mchc": self.mchc,
            "rdw": self.rdw,
        }


@dataclass
class DifferentialResult:
    """White blood cell differential results."""

    # Percentages
    neutrophils_pct: float
    lymphocytes_pct: float
    monocytes_pct: float
    eosinophils_pct: float
    basophils_pct: float

    # Absolute counts (calculated from WBC and percentages)
    neutrophils_abs: float
    lymphocytes_abs: float
    monocytes_abs: float
    eosinophils_abs: float
    basophils_abs: float

    @classmethod
    def generate(cls, wbc: float) -> DifferentialResult:
        """
        Generate differential results.

        Args:
            wbc: Total WBC count (×10^9/L)

        Returns:
            Differential results
        """
        # Generate percentages (must sum to 100)
        neu_pct = 55.0 + np.random.normal(0, 5)
        lym_pct = 30.0 + np.random.normal(0, 4)
        mono_pct = 5.0 + np.random.normal(0, 1)
        eos_pct = 2.0 + np.random.normal(0, 0.5)

        # Ensure non-negative
        neu_pct = max(0, min(100, neu_pct))
        lym_pct = max(0, min(100 - neu_pct, lym_pct))
        mono_pct = max(0, min(100 - neu_pct - lym_pct, mono_pct))
        eos_pct = max(0, min(100 - neu_pct - lym_pct - mono_pct, eos_pct))
        baso_pct = max(0, 100 - neu_pct - lym_pct - mono_pct - eos_pct)

        # Calculate absolute counts
        neu_abs = wbc * neu_pct / 100
        lym_abs = wbc * lym_pct / 100
        mono_abs = wbc * mono_pct / 100
        eos_abs = wbc * eos_pct / 100
        baso_abs = wbc * baso_pct / 100

        return cls(
            neutrophils_pct=round(neu_pct, 1),
            lymphocytes_pct=round(lym_pct, 1),
            monocytes_pct=round(mono_pct, 1),
            eosinophils_pct=round(eos_pct, 1),
            basophils_pct=round(baso_pct, 1),
            neutrophils_abs=round(neu_abs, 2),
            lymphocytes_abs=round(lym_abs, 2),
            monocytes_abs=round(mono_abs, 2),
            eosinophils_abs=round(eos_abs, 2),
            basophils_abs=round(baso_abs, 2),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "percentages": {
                "neutrophils": self.neutrophils_pct,
                "lymphocytes": self.lymphocytes_pct,
                "monocytes": self.monocytes_pct,
                "eosinophils": self.eosinophils_pct,
                "basophils": self.basophils_pct,
            },
            "absolute": {
                "neutrophils": self.neutrophils_abs,
                "lymphocytes": self.lymphocytes_abs,
                "monocytes": self.monocytes_abs,
                "eosinophils": self.eosinophils_abs,
                "basophils": self.basophils_abs,
            },
        }


@dataclass
class CBCResult(PanelResult):
    """
    Complete Blood Count result.

    Extends PanelResult with CBC-specific accessors.
    """

    indices: Optional[RBCIndices] = None
    differential: Optional[DifferentialResult] = None

    @property
    def wbc(self) -> Optional[float]:
        """White blood cell count."""
        return self.get_value("WBC")

    @property
    def rbc(self) -> Optional[float]:
        """Red blood cell count."""
        return self.get_value("RBC")

    @property
    def hemoglobin(self) -> Optional[float]:
        """Hemoglobin level."""
        return self.get_value("HGB")

    @property
    def hematocrit(self) -> Optional[float]:
        """Hematocrit percentage."""
        return self.get_value("HCT")

    @property
    def platelets(self) -> Optional[float]:
        """Platelet count."""
        return self.get_value("PLT")

    @property
    def mcv(self) -> Optional[float]:
        """Mean corpuscular volume."""
        return self.get_value("MCV")

    @property
    def has_anemia(self) -> bool:
        """Check for possible anemia (low Hgb or Hct)."""
        hgb = self.hemoglobin
        hct = self.hematocrit
        if hgb is not None and hgb < 12.0:
            return True
        if hct is not None and hct < 36.0:
            return True
        return False

    @property
    def has_leukocytosis(self) -> bool:
        """Check for elevated WBC."""
        wbc = self.wbc
        return wbc is not None and wbc > 11.0

    @property
    def has_leukopenia(self) -> bool:
        """Check for low WBC."""
        wbc = self.wbc
        return wbc is not None and wbc < 4.0

    @property
    def has_thrombocytopenia(self) -> bool:
        """Check for low platelet count."""
        plt = self.platelets
        return plt is not None and plt < 150.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        result = super().to_dict()
        if self.indices:
            result["indices"] = self.indices.to_dict()
        if self.differential:
            result["differential"] = self.differential.to_dict()
        result["interpretations"] = {
            "anemia": self.has_anemia,
            "leukocytosis": self.has_leukocytosis,
            "leukopenia": self.has_leukopenia,
            "thrombocytopenia": self.has_thrombocytopenia,
        }
        return result


class HematologyAnalyzer:
    """
    Hematology analyzer for CBC testing.

    Simulates a portable hematology analyzer with impedance-based
    cell counting and hemoglobin measurement.
    """

    def __init__(self) -> None:
        """Initialize hematology analyzer."""
        self._reference_ranges = HEMATOLOGY_REFERENCE_RANGES.copy()

    def run_cbc(self, include_differential: bool = False) -> CBCResult:
        """
        Run complete blood count.

        Args:
            include_differential: Include WBC differential

        Returns:
            CBC result
        """
        panel = TestPanel.CBC_DIFF if include_differential else TestPanel.CBC

        # Simulate primary measurements
        wbc = self._measure_wbc()
        rbc = self._measure_rbc()
        hgb = self._measure_hemoglobin()
        hct = self._calculate_hematocrit(rbc, hgb)
        plt = self._measure_platelets()

        # Calculate indices
        indices = RBCIndices.calculate(rbc, hgb, hct)

        # Build parameter list
        parameters = [
            self._create_parameter("WBC", "White Blood Cell Count", wbc),
            self._create_parameter("RBC", "Red Blood Cell Count", rbc),
            self._create_parameter("HGB", "Hemoglobin", hgb),
            self._create_parameter("HCT", "Hematocrit", hct),
            self._create_parameter("MCV", "Mean Corpuscular Volume", indices.mcv),
            self._create_parameter("MCH", "Mean Corpuscular Hemoglobin", indices.mch),
            self._create_parameter("MCHC", "Mean Corpuscular Hemoglobin Concentration", indices.mchc),
            self._create_parameter("RDW", "Red Cell Distribution Width", indices.rdw),
            self._create_parameter("PLT", "Platelet Count", plt),
        ]

        differential = None
        if include_differential:
            differential = DifferentialResult.generate(wbc)
            parameters.extend([
                self._create_parameter("NEU%", "Neutrophils %", differential.neutrophils_pct),
                self._create_parameter("LYM%", "Lymphocytes %", differential.lymphocytes_pct),
                self._create_parameter("MONO%", "Monocytes %", differential.monocytes_pct),
                self._create_parameter("EOS%", "Eosinophils %", differential.eosinophils_pct),
                self._create_parameter("BASO%", "Basophils %", differential.basophils_pct),
                self._create_parameter("NEU#", "Neutrophils #", differential.neutrophils_abs),
                self._create_parameter("LYM#", "Lymphocytes #", differential.lymphocytes_abs),
                self._create_parameter("MONO#", "Monocytes #", differential.monocytes_abs),
                self._create_parameter("EOS#", "Eosinophils #", differential.eosinophils_abs),
                self._create_parameter("BASO#", "Basophils #", differential.basophils_abs),
            ])

        return CBCResult(
            panel=panel,
            parameters=parameters,
            indices=indices,
            differential=differential,
        )

    def _measure_wbc(self) -> float:
        """Simulate WBC measurement."""
        # Normal distribution around 7.0
        value = 7.0 + np.random.normal(0, 1.5)
        return round(max(0.1, value), 2)

    def _measure_rbc(self) -> float:
        """Simulate RBC measurement."""
        value = 4.8 + np.random.normal(0, 0.3)
        return round(max(0.1, value), 2)

    def _measure_hemoglobin(self) -> float:
        """Simulate hemoglobin measurement."""
        value = 14.5 + np.random.normal(0, 1.0)
        return round(max(1.0, value), 1)

    def _calculate_hematocrit(self, rbc: float, hgb: float) -> float:
        """Calculate hematocrit from RBC and Hgb."""
        # Approximate: HCT ≈ 3 × Hgb
        hct = hgb * 3.0 + np.random.normal(0, 1)
        return round(max(1.0, hct), 1)

    def _measure_platelets(self) -> float:
        """Simulate platelet measurement."""
        value = 250.0 + np.random.normal(0, 50)
        return round(max(1.0, value), 0)

    def _create_parameter(
        self,
        abbrev: str,
        name: str,
        value: float,
    ) -> TestParameter:
        """Create a test parameter with reference range."""
        ref_range = self._reference_ranges.get(
            abbrev,
            ReferenceRange(0, 100, "units"),
        )
        return TestParameter(
            name=name,
            abbreviation=abbrev,
            value=value,
            unit=ref_range.unit,
            reference_range=ref_range,
        )

    def set_reference_range(
        self,
        parameter: str,
        ref_range: ReferenceRange,
    ) -> None:
        """Set custom reference range for a parameter."""
        self._reference_ranges[parameter] = ref_range
