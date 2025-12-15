"""
Calibration Management

Provides calibration tracking and curve fitting for POCT devices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional
from uuid import uuid4

import numpy as np


@dataclass
class CalibrationPoint:
    """A single calibration point."""

    concentration: float
    signal: float
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class CalibrationCurve:
    """
    Calibration curve for converting signals to concentrations.

    Supports linear, polynomial, and logistic curve fitting.
    """

    curve_id: str = field(default_factory=lambda: str(uuid4()))
    analyte: str = ""
    curve_type: str = "linear"  # linear, quadratic, logistic
    coefficients: list[float] = field(default_factory=list)
    r_squared: float = 0.0
    calibration_points: list[CalibrationPoint] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)

    # Valid range
    min_concentration: float = 0.0
    max_concentration: float = 100.0

    def calculate(self, signal: float) -> float:
        """
        Calculate concentration from signal.

        Args:
            signal: Measured signal value

        Returns:
            Calculated concentration
        """
        if self.curve_type == "linear":
            # y = mx + b -> x = (y - b) / m
            if len(self.coefficients) >= 2:
                m, b = self.coefficients[0], self.coefficients[1]
                if m != 0:
                    return (signal - b) / m
            return 0.0

        elif self.curve_type == "quadratic":
            # Signal = a*conc^2 + b*conc + c
            # Solve quadratic equation
            if len(self.coefficients) >= 3:
                a, b, c = self.coefficients[:3]
                c_adj = c - signal
                discriminant = b**2 - 4*a*c_adj
                if discriminant >= 0 and a != 0:
                    return (-b + np.sqrt(discriminant)) / (2*a)
            return 0.0

        elif self.curve_type == "logistic":
            # 4-parameter logistic: signal = d + (a-d)/(1 + (conc/c)^b)
            # Inverse requires numerical solution
            if len(self.coefficients) >= 4:
                a, b, c, d = self.coefficients[:4]
                if signal <= d or signal >= a:
                    return 0.0
                ratio = (a - signal) / (signal - d)
                if ratio > 0:
                    return c * (ratio ** (1/b))
            return 0.0

        return 0.0

    def is_in_range(self, concentration: float) -> bool:
        """Check if concentration is within calibration range."""
        return self.min_concentration <= concentration <= self.max_concentration

    @classmethod
    def fit_linear(
        cls,
        concentrations: list[float],
        signals: list[float],
        analyte: str = "",
    ) -> CalibrationCurve:
        """
        Fit a linear calibration curve.

        Args:
            concentrations: Known concentrations
            signals: Measured signals

        Returns:
            Fitted calibration curve
        """
        conc = np.array(concentrations)
        sig = np.array(signals)

        # Linear regression: signal = m*concentration + b
        coefficients = np.polyfit(conc, sig, 1)
        m, b = coefficients

        # Calculate R²
        predicted = m * conc + b
        ss_res = np.sum((sig - predicted) ** 2)
        ss_tot = np.sum((sig - np.mean(sig)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0

        # Create calibration points
        points = [
            CalibrationPoint(c, s)
            for c, s in zip(concentrations, signals)
        ]

        return cls(
            analyte=analyte,
            curve_type="linear",
            coefficients=[float(m), float(b)],
            r_squared=float(r_squared),
            calibration_points=points,
            min_concentration=min(concentrations),
            max_concentration=max(concentrations),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "curve_id": self.curve_id,
            "analyte": self.analyte,
            "curve_type": self.curve_type,
            "coefficients": self.coefficients,
            "r_squared": self.r_squared,
            "range": {
                "min": self.min_concentration,
                "max": self.max_concentration,
            },
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class CalibrationRecord:
    """
    Record of a calibration event.

    Tracks calibration history for devices and analytes.
    """

    record_id: str = field(default_factory=lambda: str(uuid4()))
    device_id: str = ""
    analyte: str = ""
    calibration_type: str = "two_point"  # one_point, two_point, multi_point
    calibration_time: datetime = field(default_factory=datetime.now)
    performed_by: Optional[str] = None

    # Calibration data
    calibrators_used: list[str] = field(default_factory=list)
    lot_numbers: list[str] = field(default_factory=list)
    expiration_dates: list[datetime] = field(default_factory=list)

    # Results
    passed: bool = False
    failure_reason: Optional[str] = None
    curve: Optional[CalibrationCurve] = None

    # Validity
    valid_until: Optional[datetime] = None

    @property
    def is_expired(self) -> bool:
        """Check if calibration has expired."""
        if self.valid_until is None:
            return False
        return datetime.now() > self.valid_until

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "record_id": self.record_id,
            "device_id": self.device_id,
            "analyte": self.analyte,
            "calibration_type": self.calibration_type,
            "calibration_time": self.calibration_time.isoformat(),
            "performed_by": self.performed_by,
            "passed": self.passed,
            "failure_reason": self.failure_reason,
            "is_expired": self.is_expired,
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "curve": self.curve.to_dict() if self.curve else None,
        }


class CalibrationManager:
    """
    Manager for device calibration.

    Tracks calibration status, schedules, and history for devices.
    """

    def __init__(self) -> None:
        """Initialize calibration manager."""
        self._records: dict[str, list[CalibrationRecord]] = {}  # device_id -> records
        self._curves: dict[str, dict[str, CalibrationCurve]] = {}  # device_id -> analyte -> curve
        self._schedules: dict[str, timedelta] = {}  # analyte -> interval

    def add_record(self, record: CalibrationRecord) -> None:
        """
        Add a calibration record.

        Args:
            record: Calibration record to add
        """
        if record.device_id not in self._records:
            self._records[record.device_id] = []
        self._records[record.device_id].append(record)

        # Update current curve if calibration passed
        if record.passed and record.curve:
            if record.device_id not in self._curves:
                self._curves[record.device_id] = {}
            self._curves[record.device_id][record.analyte] = record.curve

    def get_current_curve(
        self,
        device_id: str,
        analyte: str,
    ) -> Optional[CalibrationCurve]:
        """
        Get current calibration curve for a device/analyte.

        Args:
            device_id: Device identifier
            analyte: Analyte name

        Returns:
            Current calibration curve or None
        """
        if device_id in self._curves:
            return self._curves[device_id].get(analyte)
        return None

    def is_calibration_valid(
        self,
        device_id: str,
        analyte: str,
    ) -> bool:
        """
        Check if calibration is currently valid.

        Args:
            device_id: Device identifier
            analyte: Analyte name

        Returns:
            True if calibration is valid
        """
        records = self._records.get(device_id, [])

        # Find most recent successful calibration for analyte
        for record in reversed(records):
            if record.analyte == analyte and record.passed:
                return not record.is_expired

        return False

    def get_calibration_history(
        self,
        device_id: str,
        analyte: Optional[str] = None,
        limit: int = 100,
    ) -> list[CalibrationRecord]:
        """
        Get calibration history for a device.

        Args:
            device_id: Device identifier
            analyte: Optional filter by analyte
            limit: Maximum records to return

        Returns:
            List of calibration records
        """
        records = self._records.get(device_id, [])

        if analyte:
            records = [r for r in records if r.analyte == analyte]

        return records[-limit:]

    def set_calibration_interval(
        self,
        analyte: str,
        interval: timedelta,
    ) -> None:
        """
        Set calibration interval for an analyte.

        Args:
            analyte: Analyte name
            interval: Calibration interval
        """
        self._schedules[analyte] = interval

    def get_next_calibration_due(
        self,
        device_id: str,
        analyte: str,
    ) -> Optional[datetime]:
        """
        Get next calibration due date.

        Args:
            device_id: Device identifier
            analyte: Analyte name

        Returns:
            Next due date or None
        """
        records = self._records.get(device_id, [])

        # Find most recent calibration
        for record in reversed(records):
            if record.analyte == analyte and record.passed:
                interval = self._schedules.get(analyte, timedelta(days=1))
                return record.calibration_time + interval

        return None

    def calibrate(
        self,
        device_id: str,
        analyte: str,
        concentrations: list[float],
        signals: list[float],
        performed_by: Optional[str] = None,
        validity_hours: int = 24,
    ) -> CalibrationRecord:
        """
        Perform calibration and record result.

        Args:
            device_id: Device identifier
            analyte: Analyte name
            concentrations: Calibrator concentrations
            signals: Measured signals
            performed_by: Operator ID
            validity_hours: Hours calibration is valid

        Returns:
            Calibration record
        """
        # Fit calibration curve
        curve = CalibrationCurve.fit_linear(concentrations, signals, analyte)

        # Determine if calibration passed (R² > 0.99 for linear)
        passed = curve.r_squared >= 0.99

        record = CalibrationRecord(
            device_id=device_id,
            analyte=analyte,
            calibration_type="multi_point" if len(concentrations) > 2 else "two_point",
            performed_by=performed_by,
            passed=passed,
            failure_reason=None if passed else f"R² = {curve.r_squared:.4f} < 0.99",
            curve=curve if passed else None,
            valid_until=datetime.now() + timedelta(hours=validity_hours) if passed else None,
        )

        self.add_record(record)
        return record

    def get_status(self, device_id: str) -> dict[str, Any]:
        """Get calibration status for a device."""
        records = self._records.get(device_id, [])
        curves = self._curves.get(device_id, {})

        analytes_status = {}
        for analyte, curve in curves.items():
            analytes_status[analyte] = {
                "is_valid": self.is_calibration_valid(device_id, analyte),
                "r_squared": curve.r_squared,
                "next_due": self.get_next_calibration_due(device_id, analyte),
            }

        return {
            "device_id": device_id,
            "total_calibrations": len(records),
            "analytes": analytes_status,
        }
