"""
Coagulation Testing

Provides prothrombin time (PT/INR) and activated partial thromboplastin
time (aPTT) testing for point-of-care coagulation monitoring.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

import numpy as np

from poct.blood_analyzer.panels import (
    TestPanel,
    PanelResult,
    TestParameter,
    ReferenceRange,
)


# Reference ranges for coagulation parameters
COAGULATION_REFERENCE_RANGES = {
    "PT": ReferenceRange(11.0, 13.5, "seconds", critical_high=30.0),
    "INR": ReferenceRange(0.8, 1.2, "ratio", critical_high=5.0),
    "APTT": ReferenceRange(25.0, 35.0, "seconds", critical_high=100.0),
    "FIBRINOGEN": ReferenceRange(200.0, 400.0, "mg/dL", critical_low=100.0),
    "D_DIMER": ReferenceRange(0.0, 0.5, "µg/mL", critical_high=10.0),
    "ACT": ReferenceRange(80.0, 120.0, "seconds"),
}


@dataclass
class PTINRResult(PanelResult):
    """
    Prothrombin Time / INR result.

    Used for monitoring warfarin therapy and assessing
    extrinsic coagulation pathway.
    """

    # ISI of the thromboplastin reagent used
    isi: float = 1.0

    @property
    def pt(self) -> Optional[float]:
        """Prothrombin time in seconds."""
        return self.get_value("PT")

    @property
    def inr(self) -> Optional[float]:
        """International Normalized Ratio."""
        return self.get_value("INR")

    @property
    def is_therapeutic(self) -> bool:
        """
        Check if INR is in therapeutic range for warfarin.

        Standard therapeutic range is 2.0-3.0 for most indications.
        """
        inr = self.inr
        return inr is not None and 2.0 <= inr <= 3.0

    @property
    def is_supratherapeutic(self) -> bool:
        """Check if INR is above therapeutic range."""
        inr = self.inr
        return inr is not None and inr > 3.0

    @property
    def is_subtherapeutic(self) -> bool:
        """Check if INR is below therapeutic range (for anticoagulated patients)."""
        inr = self.inr
        return inr is not None and inr < 2.0

    @property
    def bleeding_risk(self) -> str:
        """Assess bleeding risk based on INR."""
        inr = self.inr
        if inr is None:
            return "unknown"
        if inr < 2.0:
            return "low"
        if inr <= 3.0:
            return "moderate"
        if inr <= 4.0:
            return "elevated"
        return "high"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        result = super().to_dict()
        result["interpretation"] = {
            "is_therapeutic": self.is_therapeutic,
            "is_supratherapeutic": self.is_supratherapeutic,
            "is_subtherapeutic": self.is_subtherapeutic,
            "bleeding_risk": self.bleeding_risk,
        }
        result["isi"] = self.isi
        return result


@dataclass
class APTTResult(PanelResult):
    """
    Activated Partial Thromboplastin Time result.

    Used for monitoring heparin therapy and assessing
    intrinsic coagulation pathway.
    """

    @property
    def aptt(self) -> Optional[float]:
        """aPTT in seconds."""
        return self.get_value("APTT")

    @property
    def is_therapeutic(self) -> bool:
        """
        Check if aPTT is in therapeutic range for heparin.

        Typically 1.5-2.5 times normal (approximately 46-70 seconds).
        """
        aptt = self.aptt
        return aptt is not None and 46.0 <= aptt <= 70.0

    @property
    def ratio(self) -> Optional[float]:
        """Calculate aPTT ratio vs normal mean."""
        aptt = self.aptt
        if aptt is not None:
            # Normal mean aPTT approximately 30 seconds
            return round(aptt / 30.0, 2)
        return None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        result = super().to_dict()
        result["interpretation"] = {
            "is_therapeutic": self.is_therapeutic,
            "ratio": self.ratio,
        }
        return result


@dataclass
class CoagulationResult(PanelResult):
    """
    Comprehensive coagulation result.

    Includes PT/INR, aPTT, and optionally fibrinogen and D-dimer.
    """

    @property
    def pt(self) -> Optional[float]:
        """Prothrombin time."""
        return self.get_value("PT")

    @property
    def inr(self) -> Optional[float]:
        """INR."""
        return self.get_value("INR")

    @property
    def aptt(self) -> Optional[float]:
        """aPTT."""
        return self.get_value("APTT")

    @property
    def fibrinogen(self) -> Optional[float]:
        """Fibrinogen level."""
        return self.get_value("FIBRINOGEN")

    @property
    def d_dimer(self) -> Optional[float]:
        """D-dimer level."""
        return self.get_value("D_DIMER")

    @property
    def has_coagulopathy(self) -> bool:
        """Check for evidence of coagulopathy."""
        pt = self.pt
        aptt = self.aptt
        fib = self.fibrinogen

        if pt is not None and pt > 15.0:
            return True
        if aptt is not None and aptt > 45.0:
            return True
        if fib is not None and fib < 150.0:
            return True
        return False


class CoagulationAnalyzer:
    """
    Coagulation analyzer for PT/INR and aPTT testing.

    Simulates a portable coagulation analyzer using optical
    or mechanical clot detection.
    """

    def __init__(self, isi: float = 1.0) -> None:
        """
        Initialize coagulation analyzer.

        Args:
            isi: International Sensitivity Index of PT reagent
        """
        self.isi = isi
        self._reference_ranges = COAGULATION_REFERENCE_RANGES.copy()

        # Mean normal PT for INR calculation
        self._mean_normal_pt = 12.0

    def run_pt_inr(self) -> PTINRResult:
        """
        Run Prothrombin Time / INR test.

        Returns:
            PT/INR result
        """
        # Measure PT
        pt = self._measure_pt()

        # Calculate INR: INR = (PT_patient / PT_normal)^ISI
        inr = (pt / self._mean_normal_pt) ** self.isi

        parameters = [
            self._create_parameter("PT", "Prothrombin Time", pt),
            self._create_parameter("INR", "International Normalized Ratio", round(inr, 2)),
        ]

        return PTINRResult(
            panel=TestPanel.PT_INR,
            parameters=parameters,
            isi=self.isi,
        )

    def run_aptt(self) -> APTTResult:
        """
        Run Activated Partial Thromboplastin Time test.

        Returns:
            aPTT result
        """
        aptt = self._measure_aptt()

        parameters = [
            self._create_parameter("APTT", "Activated Partial Thromboplastin Time", aptt),
        ]

        return APTTResult(
            panel=TestPanel.APTT,
            parameters=parameters,
        )

    def run_coagulation_panel(self) -> CoagulationResult:
        """
        Run comprehensive coagulation panel.

        Returns:
            Coagulation result including PT, INR, aPTT
        """
        pt = self._measure_pt()
        inr = (pt / self._mean_normal_pt) ** self.isi
        aptt = self._measure_aptt()

        parameters = [
            self._create_parameter("PT", "Prothrombin Time", pt),
            self._create_parameter("INR", "International Normalized Ratio", round(inr, 2)),
            self._create_parameter("APTT", "Activated Partial Thromboplastin Time", aptt),
        ]

        return CoagulationResult(
            panel=TestPanel.PT_INR,  # or could be a combined panel type
            parameters=parameters,
        )

    def run_act(self) -> float:
        """
        Run Activated Clotting Time test.

        Used for high-dose heparin monitoring during procedures.

        Returns:
            ACT in seconds
        """
        # Normal ACT: 80-120 seconds
        # Therapeutic during procedures: 180-240 seconds
        act = 100.0 + np.random.normal(0, 10)
        return round(max(60, act), 0)

    def _measure_pt(self) -> float:
        """Simulate PT measurement."""
        # Normal PT: 11-13.5 seconds
        pt = 12.0 + np.random.normal(0, 0.5)
        return round(max(8, pt), 1)

    def _measure_aptt(self) -> float:
        """Simulate aPTT measurement."""
        # Normal aPTT: 25-35 seconds
        aptt = 30.0 + np.random.normal(0, 3)
        return round(max(15, aptt), 1)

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

    def calculate_heparin_dose_adjustment(
        self,
        current_aptt: float,
        target_aptt_low: float = 46.0,
        target_aptt_high: float = 70.0,
        current_rate: float = 1000.0,
    ) -> dict[str, Any]:
        """
        Calculate heparin dose adjustment based on aPTT.

        Args:
            current_aptt: Current aPTT in seconds
            target_aptt_low: Lower target aPTT
            target_aptt_high: Upper target aPTT
            current_rate: Current heparin infusion rate (units/hour)

        Returns:
            Dose adjustment recommendation
        """
        if current_aptt < target_aptt_low:
            if current_aptt < 35:
                # Very low - increase significantly
                adjustment = "+4 units/kg/hr"
                new_rate = current_rate * 1.3
                bolus = "80 units/kg"
            else:
                # Low - moderate increase
                adjustment = "+2 units/kg/hr"
                new_rate = current_rate * 1.1
                bolus = "40 units/kg"
        elif current_aptt > target_aptt_high:
            if current_aptt > 100:
                # Very high - hold and decrease
                adjustment = "Hold 1hr, decrease 3 units/kg/hr"
                new_rate = current_rate * 0.7
                bolus = "None"
            else:
                # High - moderate decrease
                adjustment = "Decrease 2 units/kg/hr"
                new_rate = current_rate * 0.9
                bolus = "None"
        else:
            # Therapeutic - no change
            adjustment = "No change"
            new_rate = current_rate
            bolus = "None"

        return {
            "current_aptt": current_aptt,
            "target_range": f"{target_aptt_low}-{target_aptt_high}",
            "adjustment": adjustment,
            "bolus_recommendation": bolus,
            "new_rate": round(new_rate, 0),
            "recheck_hours": 6 if current_aptt < target_aptt_low or current_aptt > target_aptt_high else 24,
        }

    def calculate_warfarin_dose_adjustment(
        self,
        current_inr: float,
        target_inr_low: float = 2.0,
        target_inr_high: float = 3.0,
        current_weekly_dose: float = 35.0,
    ) -> dict[str, Any]:
        """
        Calculate warfarin dose adjustment based on INR.

        Args:
            current_inr: Current INR
            target_inr_low: Lower target INR
            target_inr_high: Upper target INR
            current_weekly_dose: Current weekly warfarin dose (mg)

        Returns:
            Dose adjustment recommendation
        """
        if current_inr < 1.5:
            adjustment = "Increase weekly dose by 10-15%"
            new_weekly = current_weekly_dose * 1.15
            action = "May give loading dose"
        elif current_inr < target_inr_low:
            adjustment = "Increase weekly dose by 5-10%"
            new_weekly = current_weekly_dose * 1.075
            action = "Continue current dose, recheck"
        elif current_inr > 5.0:
            adjustment = "Hold warfarin, consider vitamin K"
            new_weekly = current_weekly_dose * 0.75
            action = "Hold 1-2 doses, decrease dose"
        elif current_inr > target_inr_high:
            adjustment = "Decrease weekly dose by 5-10%"
            new_weekly = current_weekly_dose * 0.925
            action = "May hold 1 dose"
        else:
            adjustment = "No change"
            new_weekly = current_weekly_dose
            action = "Continue current dose"

        return {
            "current_inr": current_inr,
            "target_range": f"{target_inr_low}-{target_inr_high}",
            "adjustment": adjustment,
            "action": action,
            "new_weekly_dose_mg": round(new_weekly, 1),
            "new_daily_dose_mg": round(new_weekly / 7, 1),
            "recheck_days": 3 if current_inr < target_inr_low or current_inr > target_inr_high else 7,
        }
