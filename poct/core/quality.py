"""
Quality Control

Provides quality control tracking and Westgard rules implementation
for POCT devices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import numpy as np


class QCLevel(Enum):
    """QC material levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class QCViolation(Enum):
    """Westgard rule violations."""

    NONE = "none"
    RULE_1_2S = "1:2s"  # 1 observation > 2SD
    RULE_1_3S = "1:3s"  # 1 observation > 3SD
    RULE_2_2S = "2:2s"  # 2 consecutive > 2SD same direction
    RULE_R_4S = "R:4s"  # Range of 4SD between 2 consecutive
    RULE_4_1S = "4:1s"  # 4 consecutive > 1SD same direction
    RULE_10X = "10x"  # 10 consecutive on same side of mean


@dataclass
class QCResult:
    """
    Quality control result.

    Represents a single QC measurement with rule evaluation.
    """

    result_id: str = field(default_factory=lambda: str(uuid4()))
    device_id: str = ""
    analyte: str = ""
    qc_level: QCLevel = QCLevel.NORMAL
    lot_number: str = ""

    # Target values
    target_value: float = 0.0
    target_sd: float = 0.0

    # Measured value
    measured_value: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
    performed_by: Optional[str] = None

    # Evaluation
    z_score: float = 0.0
    passed: bool = True
    violation: QCViolation = QCViolation.NONE
    comment: Optional[str] = None

    def __post_init__(self) -> None:
        """Calculate z-score."""
        if self.target_sd > 0:
            self.z_score = (self.measured_value - self.target_value) / self.target_sd

    @property
    def deviation_percent(self) -> float:
        """Calculate percent deviation from target."""
        if self.target_value == 0:
            return 0.0
        return (self.measured_value - self.target_value) / self.target_value * 100

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "result_id": self.result_id,
            "device_id": self.device_id,
            "analyte": self.analyte,
            "qc_level": self.qc_level.value,
            "lot_number": self.lot_number,
            "target_value": self.target_value,
            "target_sd": self.target_sd,
            "measured_value": self.measured_value,
            "z_score": round(self.z_score, 2),
            "deviation_percent": round(self.deviation_percent, 2),
            "passed": self.passed,
            "violation": self.violation.value,
            "timestamp": self.timestamp.isoformat(),
        }


class WestgardRules:
    """
    Implementation of Westgard multi-rules for QC evaluation.

    Evaluates QC results against standard laboratory QC rules.
    """

    def __init__(self, use_warning_rules: bool = True) -> None:
        """
        Initialize Westgard rules evaluator.

        Args:
            use_warning_rules: Include warning rules (1:2s)
        """
        self.use_warning_rules = use_warning_rules

    def evaluate(
        self,
        current_result: QCResult,
        previous_results: list[QCResult],
    ) -> tuple[bool, QCViolation]:
        """
        Evaluate a QC result against Westgard rules.

        Args:
            current_result: Current QC result to evaluate
            previous_results: Previous results for multi-point rules

        Returns:
            Tuple of (passed, violation)
        """
        z = current_result.z_score

        # Rule 1:3s - Single observation > 3SD (rejection rule)
        if abs(z) > 3:
            return False, QCViolation.RULE_1_3S

        # Get z-scores of previous results
        prev_z = [r.z_score for r in previous_results[-9:]]  # Last 9 results

        # Rule 1:2s - Single observation > 2SD (warning rule)
        if self.use_warning_rules and abs(z) > 2:
            # Check additional rules when 1:2s warning is triggered

            # Rule 2:2s - 2 consecutive > 2SD same direction
            if prev_z and len(prev_z) >= 1:
                if (z > 2 and prev_z[-1] > 2) or (z < -2 and prev_z[-1] < -2):
                    return False, QCViolation.RULE_2_2S

            # Rule R:4s - Range > 4SD between 2 consecutive
            if prev_z and len(prev_z) >= 1:
                if abs(z - prev_z[-1]) > 4:
                    return False, QCViolation.RULE_R_4S

            return True, QCViolation.RULE_1_2S  # Warning only

        # Rule 4:1s - 4 consecutive > 1SD same direction
        if len(prev_z) >= 3:
            last_4 = prev_z[-3:] + [z]
            if all(x > 1 for x in last_4) or all(x < -1 for x in last_4):
                return False, QCViolation.RULE_4_1S

        # Rule 10x - 10 consecutive on same side of mean
        if len(prev_z) >= 9:
            last_10 = prev_z[-9:] + [z]
            if all(x > 0 for x in last_10) or all(x < 0 for x in last_10):
                return False, QCViolation.RULE_10X

        return True, QCViolation.NONE

    def evaluate_batch(self, results: list[QCResult]) -> list[QCResult]:
        """
        Evaluate a batch of QC results.

        Args:
            results: List of QC results to evaluate

        Returns:
            Results with evaluation applied
        """
        for i, result in enumerate(results):
            previous = results[:i]
            passed, violation = self.evaluate(result, previous)
            result.passed = passed
            result.violation = violation

        return results


class LeveyJennings:
    """
    Levey-Jennings chart for QC visualization.

    Provides statistical analysis and data for L-J chart generation.
    """

    def __init__(
        self,
        target_mean: float,
        target_sd: float,
    ) -> None:
        """
        Initialize Levey-Jennings chart.

        Args:
            target_mean: Target mean value
            target_sd: Target standard deviation
        """
        self.target_mean = target_mean
        self.target_sd = target_sd
        self._data_points: list[tuple[datetime, float]] = []

    @property
    def plus_1sd(self) -> float:
        """Mean + 1SD."""
        return self.target_mean + self.target_sd

    @property
    def plus_2sd(self) -> float:
        """Mean + 2SD."""
        return self.target_mean + 2 * self.target_sd

    @property
    def plus_3sd(self) -> float:
        """Mean + 3SD."""
        return self.target_mean + 3 * self.target_sd

    @property
    def minus_1sd(self) -> float:
        """Mean - 1SD."""
        return self.target_mean - self.target_sd

    @property
    def minus_2sd(self) -> float:
        """Mean - 2SD."""
        return self.target_mean - 2 * self.target_sd

    @property
    def minus_3sd(self) -> float:
        """Mean - 3SD."""
        return self.target_mean - 3 * self.target_sd

    def add_point(self, timestamp: datetime, value: float) -> None:
        """Add a data point to the chart."""
        self._data_points.append((timestamp, value))

    def add_qc_result(self, result: QCResult) -> None:
        """Add a QC result to the chart."""
        self.add_point(result.timestamp, result.measured_value)

    @property
    def data_points(self) -> list[tuple[datetime, float]]:
        """Get all data points."""
        return self._data_points.copy()

    def calculate_statistics(self) -> dict[str, float]:
        """Calculate statistics from data points."""
        if not self._data_points:
            return {"mean": 0, "sd": 0, "cv": 0, "n": 0}

        values = [v for _, v in self._data_points]
        mean = np.mean(values)
        sd = np.std(values)
        cv = (sd / mean * 100) if mean != 0 else 0

        return {
            "mean": float(mean),
            "sd": float(sd),
            "cv": float(cv),
            "n": len(values),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
        }

    def get_chart_data(self) -> dict[str, Any]:
        """Get data for chart rendering."""
        return {
            "target_mean": self.target_mean,
            "target_sd": self.target_sd,
            "control_limits": {
                "plus_3sd": self.plus_3sd,
                "plus_2sd": self.plus_2sd,
                "plus_1sd": self.plus_1sd,
                "mean": self.target_mean,
                "minus_1sd": self.minus_1sd,
                "minus_2sd": self.minus_2sd,
                "minus_3sd": self.minus_3sd,
            },
            "data_points": [
                {"timestamp": ts.isoformat(), "value": val}
                for ts, val in self._data_points
            ],
            "statistics": self.calculate_statistics(),
        }


class QualityControl:
    """
    Quality control management for POCT devices.

    Tracks QC results, evaluates against rules, and maintains
    QC material information.
    """

    def __init__(self) -> None:
        """Initialize QC manager."""
        self._results: dict[str, list[QCResult]] = {}  # device_id -> results
        self._targets: dict[str, dict[str, tuple[float, float]]] = {}  # lot -> analyte -> (mean, sd)
        self._westgard = WestgardRules()

    def set_qc_target(
        self,
        lot_number: str,
        analyte: str,
        mean: float,
        sd: float,
    ) -> None:
        """
        Set QC target values for a lot/analyte.

        Args:
            lot_number: QC material lot number
            analyte: Analyte name
            mean: Target mean
            sd: Target SD
        """
        if lot_number not in self._targets:
            self._targets[lot_number] = {}
        self._targets[lot_number][analyte] = (mean, sd)

    def get_qc_target(
        self,
        lot_number: str,
        analyte: str,
    ) -> Optional[tuple[float, float]]:
        """Get QC target values."""
        if lot_number in self._targets:
            return self._targets[lot_number].get(analyte)
        return None

    def record_qc(
        self,
        device_id: str,
        analyte: str,
        measured_value: float,
        lot_number: str,
        qc_level: QCLevel = QCLevel.NORMAL,
        performed_by: Optional[str] = None,
    ) -> QCResult:
        """
        Record a QC measurement.

        Args:
            device_id: Device identifier
            analyte: Analyte name
            measured_value: Measured QC value
            lot_number: QC material lot number
            qc_level: QC level (low/normal/high)
            performed_by: Operator ID

        Returns:
            QC result with evaluation
        """
        # Get target values
        target = self.get_qc_target(lot_number, analyte)
        if target is None:
            target = (measured_value, measured_value * 0.05)  # Default 5% CV

        target_mean, target_sd = target

        # Create result
        result = QCResult(
            device_id=device_id,
            analyte=analyte,
            qc_level=qc_level,
            lot_number=lot_number,
            target_value=target_mean,
            target_sd=target_sd,
            measured_value=measured_value,
            performed_by=performed_by,
        )

        # Get previous results for this device/analyte
        device_results = self._results.get(device_id, [])
        analyte_results = [r for r in device_results if r.analyte == analyte]

        # Evaluate against Westgard rules
        passed, violation = self._westgard.evaluate(result, analyte_results)
        result.passed = passed
        result.violation = violation

        # Store result
        if device_id not in self._results:
            self._results[device_id] = []
        self._results[device_id].append(result)

        return result

    def get_qc_history(
        self,
        device_id: str,
        analyte: Optional[str] = None,
        limit: int = 100,
    ) -> list[QCResult]:
        """
        Get QC history for a device.

        Args:
            device_id: Device identifier
            analyte: Optional filter by analyte
            limit: Maximum results

        Returns:
            List of QC results
        """
        results = self._results.get(device_id, [])

        if analyte:
            results = [r for r in results if r.analyte == analyte]

        return results[-limit:]

    def get_lj_chart(
        self,
        device_id: str,
        analyte: str,
        lot_number: str,
    ) -> LeveyJennings:
        """
        Get Levey-Jennings chart for device/analyte.

        Args:
            device_id: Device identifier
            analyte: Analyte name
            lot_number: QC lot number

        Returns:
            Levey-Jennings chart with data
        """
        target = self.get_qc_target(lot_number, analyte)
        if target is None:
            raise ValueError(f"No QC target for lot {lot_number}, analyte {analyte}")

        lj = LeveyJennings(target[0], target[1])

        # Add historical data
        results = self.get_qc_history(device_id, analyte)
        for result in results:
            if result.lot_number == lot_number:
                lj.add_qc_result(result)

        return lj

    def is_qc_current(
        self,
        device_id: str,
        analyte: str,
        max_hours: int = 24,
    ) -> bool:
        """
        Check if QC is current (performed within time limit).

        Args:
            device_id: Device identifier
            analyte: Analyte name
            max_hours: Maximum hours since last QC

        Returns:
            True if QC is current
        """
        results = self.get_qc_history(device_id, analyte, limit=1)

        if not results:
            return False

        last_qc = results[-1]
        hours_since_qc = (datetime.now() - last_qc.timestamp).total_seconds() / 3600

        return hours_since_qc <= max_hours and last_qc.passed

    def get_status(self, device_id: str) -> dict[str, Any]:
        """Get QC status for a device."""
        results = self._results.get(device_id, [])

        analytes = set(r.analyte for r in results)
        analyte_status = {}

        for analyte in analytes:
            analyte_results = [r for r in results if r.analyte == analyte]
            last_result = analyte_results[-1] if analyte_results else None

            analyte_status[analyte] = {
                "total_qc_runs": len(analyte_results),
                "last_qc_time": last_result.timestamp.isoformat() if last_result else None,
                "last_qc_passed": last_result.passed if last_result else None,
                "is_current": self.is_qc_current(device_id, analyte),
            }

        return {
            "device_id": device_id,
            "total_qc_results": len(results),
            "analytes": analyte_status,
        }
