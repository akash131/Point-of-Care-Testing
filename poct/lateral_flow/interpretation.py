"""
Lateral Flow Result Interpretation

Provides interpretation logic for lateral flow assay results,
converting detected signals to clinical interpretations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import numpy as np

from poct.lateral_flow.assay import AssayConfiguration, ResultType


class QualitativeResult(Enum):
    """Qualitative result interpretation."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    INVALID = "invalid"
    INDETERMINATE = "indeterminate"


class SemiQuantitativeResult(Enum):
    """Semi-quantitative result levels."""

    NEGATIVE = "negative"
    WEAK_POSITIVE = "weak_positive"
    MODERATE_POSITIVE = "moderate_positive"
    STRONG_POSITIVE = "strong_positive"
    INVALID = "invalid"


@dataclass
class QuantitativeResult:
    """Quantitative result with numerical value."""

    value: float
    unit: str
    reference_range: tuple[float, float]
    is_within_range: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "value": self.value,
            "unit": self.unit,
            "reference_range": {
                "low": self.reference_range[0],
                "high": self.reference_range[1],
            },
            "is_within_range": self.is_within_range,
        }


@dataclass
class TestResult:
    """
    Complete result from a lateral flow assay.

    Contains the interpretation, confidence, and supporting data.
    """

    result_id: str = field(default_factory=lambda: str(uuid4()))
    assay_type: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    # Result interpretation
    interpretation: str = ""  # Primary interpretation string
    qualitative_result: Optional[QualitativeResult] = None
    semi_quantitative_result: Optional[SemiQuantitativeResult] = None
    quantitative_result: Optional[QuantitativeResult] = None

    # Confidence metrics
    confidence: float = 0.0  # 0-1 confidence score
    is_valid: bool = False  # Whether test is valid (control line present)

    # Line intensities
    test_line_intensity: Optional[float] = None
    control_line_intensity: Optional[float] = None
    test_to_control_ratio: Optional[float] = None

    # Additional lines (for multiplex)
    additional_lines: dict[str, float] = field(default_factory=dict)

    # Raw analysis data (optional)
    analysis_details: Optional[Any] = None

    # Quality flags
    quality_warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Set interpretation string if not provided."""
        if not self.interpretation:
            if self.qualitative_result:
                self.interpretation = self.qualitative_result.value.replace("_", " ").title()
            elif self.semi_quantitative_result:
                self.interpretation = self.semi_quantitative_result.value.replace("_", " ").title()
            elif self.quantitative_result:
                self.interpretation = f"{self.quantitative_result.value} {self.quantitative_result.unit}"

    @property
    def is_positive(self) -> bool:
        """Check if result is positive."""
        if self.qualitative_result:
            return self.qualitative_result == QualitativeResult.POSITIVE
        if self.semi_quantitative_result:
            return self.semi_quantitative_result not in [
                SemiQuantitativeResult.NEGATIVE,
                SemiQuantitativeResult.INVALID,
            ]
        return False

    @property
    def is_negative(self) -> bool:
        """Check if result is negative."""
        if self.qualitative_result:
            return self.qualitative_result == QualitativeResult.NEGATIVE
        if self.semi_quantitative_result:
            return self.semi_quantitative_result == SemiQuantitativeResult.NEGATIVE
        return False

    def to_dict(self) -> dict[str, Any]:
        """Serialize result to dictionary."""
        result = {
            "result_id": self.result_id,
            "assay_type": self.assay_type,
            "timestamp": self.timestamp.isoformat(),
            "interpretation": self.interpretation,
            "confidence": self.confidence,
            "is_valid": self.is_valid,
            "is_positive": self.is_positive,
            "is_negative": self.is_negative,
            "quality_warnings": self.quality_warnings,
        }

        if self.qualitative_result:
            result["qualitative_result"] = self.qualitative_result.value

        if self.semi_quantitative_result:
            result["semi_quantitative_result"] = self.semi_quantitative_result.value

        if self.quantitative_result:
            result["quantitative_result"] = self.quantitative_result.to_dict()

        result["line_intensities"] = {
            "test": self.test_line_intensity,
            "control": self.control_line_intensity,
            "ratio": self.test_to_control_ratio,
        }

        if self.additional_lines:
            result["additional_lines"] = self.additional_lines

        return result

    def __repr__(self) -> str:
        return (
            f"TestResult(interpretation='{self.interpretation}', "
            f"valid={self.is_valid}, confidence={self.confidence:.2f})"
        )


class ResultInterpreter:
    """
    Interpreter for lateral flow assay results.

    Converts analysis data to clinical interpretations based on
    assay configuration and cutoff values.
    """

    def __init__(self, config: AssayConfiguration) -> None:
        """
        Initialize result interpreter.

        Args:
            config: Assay configuration
        """
        self.config = config

        # Interpretation thresholds
        self._weak_threshold = 0.15
        self._moderate_threshold = 0.3
        self._strong_threshold = 0.5

    def interpret(self, analysis: Any) -> TestResult:
        """
        Interpret analysis results.

        Args:
            analysis: AnalysisResult from image analysis

        Returns:
            Interpreted test result
        """
        result = TestResult(
            assay_type=self.config.assay_type.value,
        )

        # Check for valid test (control line must be present)
        control_detected = analysis.control_line_detected
        result.is_valid = control_detected and analysis.test_zone_valid

        if not result.is_valid:
            result.qualitative_result = QualitativeResult.INVALID
            result.interpretation = "Invalid - Control line not detected" if not control_detected else "Invalid - Test zone error"
            result.confidence = 0.0

            if not control_detected:
                result.quality_warnings.append("Control line not detected")
            if not analysis.test_zone_valid:
                result.quality_warnings.append("Test zone validation failed")

            return result

        # Extract line intensities
        control_intensity = None
        test_intensity = None
        additional_lines = {}

        for detection in analysis.line_detections:
            if detection.line_config.is_control:
                control_intensity = detection.intensity
                result.control_line_intensity = control_intensity
            elif detection.line_config.name == "T" or detection.line_config.name == "Test":
                test_intensity = detection.intensity
                result.test_line_intensity = test_intensity
            else:
                additional_lines[detection.line_config.name] = detection.intensity

        result.additional_lines = additional_lines

        # Calculate test-to-control ratio
        if control_intensity and control_intensity > 0:
            result.test_to_control_ratio = (test_intensity or 0) / control_intensity

        # Interpret based on result type
        if self.config.result_type == ResultType.QUALITATIVE:
            result = self._interpret_qualitative(result, test_intensity, analysis)
        elif self.config.result_type == ResultType.SEMI_QUANTITATIVE:
            result = self._interpret_semi_quantitative(result, test_intensity, analysis)
        elif self.config.result_type == ResultType.QUANTITATIVE:
            result = self._interpret_quantitative(result, test_intensity, analysis)

        # Add image quality warnings
        if not analysis.image_quality.is_acceptable:
            result.quality_warnings.extend(analysis.image_quality.issues)

        # Calculate overall confidence
        result.confidence = self._calculate_confidence(result, analysis)

        return result

    def _interpret_qualitative(
        self,
        result: TestResult,
        test_intensity: Optional[float],
        analysis: Any,
    ) -> TestResult:
        """Interpret as qualitative (positive/negative) result."""
        # Get cutoff from config
        test_line_config = self.config.test_line
        cutoff = test_line_config.cutoff_intensity if test_line_config else 0.1

        if test_intensity is None:
            test_intensity = 0.0

        # Determine if any test lines are detected
        test_lines_detected = analysis.test_lines_detected

        if len(test_lines_detected) > 0:
            result.qualitative_result = QualitativeResult.POSITIVE
            result.interpretation = "Positive"
        elif test_intensity < cutoff * 0.5:
            result.qualitative_result = QualitativeResult.NEGATIVE
            result.interpretation = "Negative"
        elif test_intensity < cutoff:
            result.qualitative_result = QualitativeResult.INDETERMINATE
            result.interpretation = "Indeterminate - Retest recommended"
            result.quality_warnings.append("Test line intensity near cutoff")
        else:
            result.qualitative_result = QualitativeResult.POSITIVE
            result.interpretation = "Positive"

        return result

    def _interpret_semi_quantitative(
        self,
        result: TestResult,
        test_intensity: Optional[float],
        analysis: Any,
    ) -> TestResult:
        """Interpret as semi-quantitative result."""
        if test_intensity is None:
            test_intensity = 0.0

        test_line_config = self.config.test_line
        cutoff = test_line_config.cutoff_intensity if test_line_config else 0.1

        if test_intensity < cutoff:
            result.semi_quantitative_result = SemiQuantitativeResult.NEGATIVE
            result.interpretation = "Negative"
        elif test_intensity < self._weak_threshold:
            result.semi_quantitative_result = SemiQuantitativeResult.WEAK_POSITIVE
            result.interpretation = "Weak Positive"
        elif test_intensity < self._moderate_threshold:
            result.semi_quantitative_result = SemiQuantitativeResult.MODERATE_POSITIVE
            result.interpretation = "Moderate Positive"
        else:
            result.semi_quantitative_result = SemiQuantitativeResult.STRONG_POSITIVE
            result.interpretation = "Strong Positive"

        return result

    def _interpret_quantitative(
        self,
        result: TestResult,
        test_intensity: Optional[float],
        analysis: Any,
    ) -> TestResult:
        """Interpret as quantitative result with calibration."""
        if test_intensity is None:
            test_intensity = 0.0

        # Get calibration curve from test line config
        test_line_config = self.config.test_line
        cal_curve = test_line_config.calibration_curve if test_line_config else None

        if cal_curve:
            # Interpolate to get concentration
            cal_intensities = [p[1] for p in cal_curve]
            cal_concentrations = [p[0] for p in cal_curve]
            concentration = float(np.interp(
                test_intensity,
                cal_intensities,
                cal_concentrations,
            ))
        else:
            # Linear estimate
            concentration = test_intensity * 10  # Arbitrary scaling

        # Define reference range based on assay type
        reference_range = self._get_reference_range()

        result.quantitative_result = QuantitativeResult(
            value=round(concentration, 2),
            unit=self._get_unit(),
            reference_range=reference_range,
            is_within_range=reference_range[0] <= concentration <= reference_range[1],
        )

        result.interpretation = f"{concentration:.2f} {self._get_unit()}"

        if concentration > reference_range[1]:
            result.interpretation += " (Elevated)"
        elif concentration < reference_range[0]:
            result.interpretation += " (Low)"

        return result

    def _calculate_confidence(self, result: TestResult, analysis: Any) -> float:
        """Calculate overall confidence score."""
        confidence = 1.0

        # Factor in image quality
        confidence *= analysis.image_quality.score

        # Factor in control line strength
        if result.control_line_intensity:
            control_confidence = min(1.0, result.control_line_intensity / 0.3)
            confidence *= control_confidence

        # Factor in result clarity
        if result.qualitative_result == QualitativeResult.INDETERMINATE:
            confidence *= 0.5

        # Reduce confidence for warnings
        confidence *= max(0.5, 1.0 - 0.1 * len(result.quality_warnings))

        return round(confidence, 3)

    def _get_reference_range(self) -> tuple[float, float]:
        """Get reference range for quantitative assays."""
        ranges = {
            "troponin": (0.0, 0.04),  # ng/mL
            "bnp": (0.0, 100.0),  # pg/mL
            "crp": (0.0, 3.0),  # mg/L
            "psa": (0.0, 4.0),  # ng/mL
        }
        assay_key = self.config.assay_type.value.lower()
        return ranges.get(assay_key, (0.0, 1.0))

    def _get_unit(self) -> str:
        """Get unit for quantitative result."""
        units = {
            "troponin": "ng/mL",
            "bnp": "pg/mL",
            "crp": "mg/L",
            "psa": "ng/mL",
            "d_dimer": "µg/mL",
        }
        assay_key = self.config.assay_type.value.lower()
        return units.get(assay_key, "units")


class MultiplexInterpreter(ResultInterpreter):
    """
    Interpreter for multiplex lateral flow assays.

    Handles assays with multiple test lines for different analytes.
    """

    def __init__(
        self,
        config: AssayConfiguration,
        line_interpretations: Optional[dict[str, str]] = None,
    ) -> None:
        """
        Initialize multiplex interpreter.

        Args:
            config: Assay configuration
            line_interpretations: Mapping of line names to analyte names
        """
        super().__init__(config)

        # Default line interpretations
        self.line_interpretations = line_interpretations or {
            "A": "Influenza A",
            "B": "Influenza B",
            "T": "Target",
            "T1": "Target 1",
            "T2": "Target 2",
        }

    def interpret(self, analysis: Any) -> TestResult:
        """Interpret multiplex assay results."""
        result = super().interpret(analysis)

        if not result.is_valid:
            return result

        # Build multiplex interpretation
        detected_analytes = []

        for detection in analysis.line_detections:
            if detection.detected and not detection.line_config.is_control:
                name = detection.line_config.name
                analyte = self.line_interpretations.get(name, name)
                detected_analytes.append(analyte)

        if detected_analytes:
            result.qualitative_result = QualitativeResult.POSITIVE
            result.interpretation = f"Positive: {', '.join(detected_analytes)}"
        else:
            result.qualitative_result = QualitativeResult.NEGATIVE
            result.interpretation = "Negative (All targets)"

        return result
