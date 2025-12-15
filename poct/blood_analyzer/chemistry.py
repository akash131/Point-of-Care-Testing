"""
Blood Chemistry Analysis

Provides metabolic panel and lipid panel analysis.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import numpy as np

from poct.blood_analyzer.panels import (
    TestPanel,
    PanelResult,
    TestParameter,
    ReferenceRange,
)


# Reference ranges for chemistry parameters
CHEMISTRY_REFERENCE_RANGES = {
    # Basic Metabolic Panel
    "GLU": ReferenceRange(70.0, 100.0, "mg/dL", critical_low=40.0, critical_high=500.0),
    "BUN": ReferenceRange(7.0, 20.0, "mg/dL", critical_high=100.0),
    "CREA": ReferenceRange(0.7, 1.3, "mg/dL", critical_high=10.0),
    "NA": ReferenceRange(136.0, 145.0, "mEq/L", critical_low=120.0, critical_high=160.0),
    "K": ReferenceRange(3.5, 5.0, "mEq/L", critical_low=2.5, critical_high=6.5),
    "CL": ReferenceRange(98.0, 106.0, "mEq/L", critical_low=80.0, critical_high=120.0),
    "CO2": ReferenceRange(23.0, 29.0, "mEq/L", critical_low=10.0, critical_high=40.0),
    "CA": ReferenceRange(8.5, 10.5, "mg/dL", critical_low=6.0, critical_high=14.0),

    # Additional CMP parameters
    "TP": ReferenceRange(6.0, 8.3, "g/dL"),
    "ALB": ReferenceRange(3.5, 5.0, "g/dL"),
    "TBIL": ReferenceRange(0.1, 1.2, "mg/dL", critical_high=15.0),
    "ALP": ReferenceRange(44.0, 147.0, "U/L"),
    "AST": ReferenceRange(10.0, 40.0, "U/L", critical_high=1000.0),
    "ALT": ReferenceRange(7.0, 56.0, "U/L", critical_high=1000.0),

    # Lipid Panel
    "CHOL": ReferenceRange(0.0, 200.0, "mg/dL"),
    "TRIG": ReferenceRange(0.0, 150.0, "mg/dL", critical_high=500.0),
    "HDL": ReferenceRange(40.0, 60.0, "mg/dL"),
    "LDL": ReferenceRange(0.0, 100.0, "mg/dL"),
    "VLDL": ReferenceRange(0.0, 30.0, "mg/dL"),

    # Other chemistry
    "GFR": ReferenceRange(90.0, 120.0, "mL/min/1.73m²"),
    "BUN_CREA": ReferenceRange(10.0, 20.0, "ratio"),
    "AG": ReferenceRange(8.0, 12.0, "mEq/L"),  # Anion Gap
}


@dataclass
class BMPResult(PanelResult):
    """
    Basic Metabolic Panel result.

    Includes glucose, electrolytes, and kidney function markers.
    """

    @property
    def glucose(self) -> Optional[float]:
        """Glucose level."""
        return self.get_value("GLU")

    @property
    def sodium(self) -> Optional[float]:
        """Sodium level."""
        return self.get_value("NA")

    @property
    def potassium(self) -> Optional[float]:
        """Potassium level."""
        return self.get_value("K")

    @property
    def chloride(self) -> Optional[float]:
        """Chloride level."""
        return self.get_value("CL")

    @property
    def co2(self) -> Optional[float]:
        """CO2/Bicarbonate level."""
        return self.get_value("CO2")

    @property
    def bun(self) -> Optional[float]:
        """Blood Urea Nitrogen."""
        return self.get_value("BUN")

    @property
    def creatinine(self) -> Optional[float]:
        """Creatinine level."""
        return self.get_value("CREA")

    @property
    def calcium(self) -> Optional[float]:
        """Calcium level."""
        return self.get_value("CA")

    @property
    def anion_gap(self) -> Optional[float]:
        """Calculate anion gap."""
        na = self.sodium
        cl = self.chloride
        co2 = self.co2
        if all(v is not None for v in [na, cl, co2]):
            return na - cl - co2
        return None

    @property
    def bun_creatinine_ratio(self) -> Optional[float]:
        """Calculate BUN/Creatinine ratio."""
        bun = self.bun
        crea = self.creatinine
        if bun is not None and crea is not None and crea > 0:
            return round(bun / crea, 1)
        return None

    @property
    def has_hyperglycemia(self) -> bool:
        """Check for elevated glucose."""
        glu = self.glucose
        return glu is not None and glu > 126

    @property
    def has_hypoglycemia(self) -> bool:
        """Check for low glucose."""
        glu = self.glucose
        return glu is not None and glu < 70

    @property
    def has_electrolyte_abnormality(self) -> bool:
        """Check for any electrolyte abnormality."""
        for abbrev in ["NA", "K", "CL", "CO2"]:
            param = self.get_parameter(abbrev)
            if param and param.is_abnormal:
                return True
        return False

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        result = super().to_dict()
        result["calculated"] = {
            "anion_gap": self.anion_gap,
            "bun_creatinine_ratio": self.bun_creatinine_ratio,
        }
        result["interpretations"] = {
            "hyperglycemia": self.has_hyperglycemia,
            "hypoglycemia": self.has_hypoglycemia,
            "electrolyte_abnormality": self.has_electrolyte_abnormality,
        }
        return result


@dataclass
class CMPResult(BMPResult):
    """
    Comprehensive Metabolic Panel result.

    Extends BMP with liver function tests.
    """

    @property
    def total_protein(self) -> Optional[float]:
        """Total protein."""
        return self.get_value("TP")

    @property
    def albumin(self) -> Optional[float]:
        """Albumin level."""
        return self.get_value("ALB")

    @property
    def bilirubin(self) -> Optional[float]:
        """Total bilirubin."""
        return self.get_value("TBIL")

    @property
    def alp(self) -> Optional[float]:
        """Alkaline phosphatase."""
        return self.get_value("ALP")

    @property
    def ast(self) -> Optional[float]:
        """Aspartate aminotransferase."""
        return self.get_value("AST")

    @property
    def alt(self) -> Optional[float]:
        """Alanine aminotransferase."""
        return self.get_value("ALT")

    @property
    def has_liver_abnormality(self) -> bool:
        """Check for liver function abnormalities."""
        for abbrev in ["TBIL", "ALP", "AST", "ALT"]:
            param = self.get_parameter(abbrev)
            if param and param.is_abnormal:
                return True
        return False

    @property
    def ast_alt_ratio(self) -> Optional[float]:
        """Calculate AST/ALT ratio (De Ritis ratio)."""
        ast = self.ast
        alt = self.alt
        if ast is not None and alt is not None and alt > 0:
            return round(ast / alt, 2)
        return None


@dataclass
class LipidPanelResult(PanelResult):
    """
    Lipid Panel result.

    Includes cholesterol and triglyceride measurements.
    """

    @property
    def total_cholesterol(self) -> Optional[float]:
        """Total cholesterol."""
        return self.get_value("CHOL")

    @property
    def triglycerides(self) -> Optional[float]:
        """Triglycerides."""
        return self.get_value("TRIG")

    @property
    def hdl(self) -> Optional[float]:
        """HDL cholesterol."""
        return self.get_value("HDL")

    @property
    def ldl(self) -> Optional[float]:
        """LDL cholesterol."""
        return self.get_value("LDL")

    @property
    def vldl(self) -> Optional[float]:
        """VLDL cholesterol."""
        return self.get_value("VLDL")

    @property
    def non_hdl_cholesterol(self) -> Optional[float]:
        """Calculate non-HDL cholesterol."""
        chol = self.total_cholesterol
        hdl = self.hdl
        if chol is not None and hdl is not None:
            return round(chol - hdl, 1)
        return None

    @property
    def cholesterol_hdl_ratio(self) -> Optional[float]:
        """Calculate total cholesterol / HDL ratio."""
        chol = self.total_cholesterol
        hdl = self.hdl
        if chol is not None and hdl is not None and hdl > 0:
            return round(chol / hdl, 2)
        return None

    @property
    def cardiovascular_risk(self) -> str:
        """Assess cardiovascular risk based on lipids."""
        ratio = self.cholesterol_hdl_ratio
        if ratio is None:
            return "unknown"
        if ratio < 3.5:
            return "low"
        if ratio < 5.0:
            return "moderate"
        return "high"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        result = super().to_dict()
        result["calculated"] = {
            "non_hdl_cholesterol": self.non_hdl_cholesterol,
            "cholesterol_hdl_ratio": self.cholesterol_hdl_ratio,
        }
        result["cardiovascular_risk"] = self.cardiovascular_risk
        return result


class ChemistryAnalyzer:
    """
    Chemistry analyzer for metabolic and lipid panels.

    Simulates a portable chemistry analyzer using dry slide or
    biosensor technology.
    """

    def __init__(self) -> None:
        """Initialize chemistry analyzer."""
        self._reference_ranges = CHEMISTRY_REFERENCE_RANGES.copy()

    def run_bmp(self) -> BMPResult:
        """
        Run Basic Metabolic Panel.

        Returns:
            BMP result
        """
        parameters = [
            self._create_parameter("GLU", "Glucose", self._measure_glucose()),
            self._create_parameter("BUN", "Blood Urea Nitrogen", self._measure_bun()),
            self._create_parameter("CREA", "Creatinine", self._measure_creatinine()),
            self._create_parameter("NA", "Sodium", self._measure_sodium()),
            self._create_parameter("K", "Potassium", self._measure_potassium()),
            self._create_parameter("CL", "Chloride", self._measure_chloride()),
            self._create_parameter("CO2", "Carbon Dioxide", self._measure_co2()),
            self._create_parameter("CA", "Calcium", self._measure_calcium()),
        ]

        return BMPResult(
            panel=TestPanel.BMP,
            parameters=parameters,
        )

    def run_cmp(self) -> CMPResult:
        """
        Run Comprehensive Metabolic Panel.

        Returns:
            CMP result
        """
        # Get BMP parameters
        bmp = self.run_bmp()
        parameters = bmp.parameters.copy()

        # Add liver panel
        parameters.extend([
            self._create_parameter("TP", "Total Protein", self._measure_total_protein()),
            self._create_parameter("ALB", "Albumin", self._measure_albumin()),
            self._create_parameter("TBIL", "Total Bilirubin", self._measure_bilirubin()),
            self._create_parameter("ALP", "Alkaline Phosphatase", self._measure_alp()),
            self._create_parameter("AST", "Aspartate Aminotransferase", self._measure_ast()),
            self._create_parameter("ALT", "Alanine Aminotransferase", self._measure_alt()),
        ])

        return CMPResult(
            panel=TestPanel.CMP,
            parameters=parameters,
        )

    def run_lipid_panel(self) -> LipidPanelResult:
        """
        Run Lipid Panel.

        Returns:
            Lipid panel result
        """
        # Measure triglycerides first (needed for LDL calculation)
        trig = self._measure_triglycerides()
        chol = self._measure_cholesterol()
        hdl = self._measure_hdl()

        # Calculate LDL using Friedewald equation
        # LDL = Total Cholesterol - HDL - (Triglycerides / 5)
        vldl = trig / 5
        ldl = chol - hdl - vldl

        parameters = [
            self._create_parameter("CHOL", "Total Cholesterol", chol),
            self._create_parameter("TRIG", "Triglycerides", trig),
            self._create_parameter("HDL", "HDL Cholesterol", hdl),
            self._create_parameter("LDL", "LDL Cholesterol", max(0, ldl)),
            self._create_parameter("VLDL", "VLDL Cholesterol", vldl),
        ]

        return LipidPanelResult(
            panel=TestPanel.LIPID,
            parameters=parameters,
        )

    # Simulated measurements
    def _measure_glucose(self) -> float:
        return round(90.0 + np.random.normal(0, 10), 0)

    def _measure_bun(self) -> float:
        return round(15.0 + np.random.normal(0, 3), 0)

    def _measure_creatinine(self) -> float:
        return round(1.0 + np.random.normal(0, 0.15), 2)

    def _measure_sodium(self) -> float:
        return round(140.0 + np.random.normal(0, 2), 0)

    def _measure_potassium(self) -> float:
        return round(4.2 + np.random.normal(0, 0.3), 1)

    def _measure_chloride(self) -> float:
        return round(102.0 + np.random.normal(0, 2), 0)

    def _measure_co2(self) -> float:
        return round(25.0 + np.random.normal(0, 2), 0)

    def _measure_calcium(self) -> float:
        return round(9.5 + np.random.normal(0, 0.4), 1)

    def _measure_total_protein(self) -> float:
        return round(7.0 + np.random.normal(0, 0.4), 1)

    def _measure_albumin(self) -> float:
        return round(4.2 + np.random.normal(0, 0.3), 1)

    def _measure_bilirubin(self) -> float:
        return round(0.6 + np.random.normal(0, 0.2), 1)

    def _measure_alp(self) -> float:
        return round(80.0 + np.random.normal(0, 20), 0)

    def _measure_ast(self) -> float:
        return round(25.0 + np.random.normal(0, 8), 0)

    def _measure_alt(self) -> float:
        return round(30.0 + np.random.normal(0, 10), 0)

    def _measure_cholesterol(self) -> float:
        return round(185.0 + np.random.normal(0, 25), 0)

    def _measure_triglycerides(self) -> float:
        return round(120.0 + np.random.normal(0, 30), 0)

    def _measure_hdl(self) -> float:
        return round(55.0 + np.random.normal(0, 10), 0)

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
            value=max(0, value),
            unit=ref_range.unit,
            reference_range=ref_range,
        )

    def estimate_gfr(
        self,
        creatinine: float,
        age: int,
        is_female: bool = False,
        is_african_american: bool = False,
    ) -> float:
        """
        Estimate GFR using CKD-EPI equation.

        Args:
            creatinine: Serum creatinine (mg/dL)
            age: Patient age in years
            is_female: True if female
            is_african_american: True if African American

        Returns:
            Estimated GFR (mL/min/1.73m²)
        """
        # CKD-EPI equation (simplified)
        kappa = 0.7 if is_female else 0.9
        alpha = -0.329 if is_female else -0.411
        female_mult = 1.018 if is_female else 1.0
        race_mult = 1.159 if is_african_american else 1.0

        ratio = creatinine / kappa

        if ratio < 1:
            gfr = 141 * (ratio ** alpha) * (0.993 ** age) * female_mult * race_mult
        else:
            gfr = 141 * (ratio ** -1.209) * (0.993 ** age) * female_mult * race_mult

        return round(gfr, 1)
