"""
Microfluidic Sensor Integration

Sensors enable real-time monitoring of conditions within microfluidic devices,
including flow, pressure, temperature, and chemical detection.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import numpy as np


class SensorType(Enum):
    """Types of sensors used in microfluidic devices."""

    FLOW = "flow"  # Flow rate sensor
    PRESSURE = "pressure"  # Pressure sensor
    TEMPERATURE = "temperature"  # Temperature sensor
    PH = "ph"  # pH sensor
    CONDUCTIVITY = "conductivity"  # Electrical conductivity
    OPTICAL = "optical"  # Optical detection (absorbance, fluorescence)
    ELECTROCHEMICAL = "electrochemical"  # Electrochemical detection
    IMPEDANCE = "impedance"  # Electrical impedance


class SensorStatus(Enum):
    """Sensor operational status."""

    READY = "ready"
    READING = "reading"
    CALIBRATING = "calibrating"
    ERROR = "error"
    OFFLINE = "offline"


@dataclass
class SensorReading:
    """
    A single sensor reading with metadata.

    Attributes:
        value: Measured value
        unit: Unit of measurement
        timestamp: When the reading was taken
        sensor_id: ID of the sensor that took the reading
        quality: Data quality indicator (0-1)
    """

    value: float
    unit: str
    timestamp: datetime = field(default_factory=datetime.now)
    sensor_id: Optional[str] = None
    quality: float = 1.0

    # Optional uncertainty
    uncertainty: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize reading to dictionary."""
        return {
            "value": self.value,
            "unit": self.unit,
            "timestamp": self.timestamp.isoformat(),
            "sensor_id": self.sensor_id,
            "quality": self.quality,
            "uncertainty": self.uncertainty,
        }

    def __repr__(self) -> str:
        return f"SensorReading({self.value} {self.unit})"


@dataclass
class CalibrationData:
    """Sensor calibration data."""

    calibration_date: datetime
    calibration_points: list[tuple[float, float]]  # (reference, measured)
    slope: float
    intercept: float
    r_squared: float
    valid_range: tuple[float, float]

    def apply(self, raw_value: float) -> float:
        """Apply calibration to raw value."""
        return self.slope * raw_value + self.intercept

    def is_in_range(self, value: float) -> bool:
        """Check if value is within valid calibration range."""
        return self.valid_range[0] <= value <= self.valid_range[1]


@dataclass
class Sensor:
    """
    A sensor for microfluidic measurements.

    Provides reading acquisition, calibration, and data logging.

    Attributes:
        sensor_type: Type of sensor
        name: Human-readable name
        sensor_id: Unique identifier
        unit: Unit of measurement
        range_min: Minimum measurable value
        range_max: Maximum measurable value
        resolution: Measurement resolution
        sampling_rate_hz: Maximum sampling rate
    """

    sensor_type: SensorType
    name: Optional[str] = None
    sensor_id: str = field(default_factory=lambda: str(uuid4()))
    unit: str = ""
    range_min: float = 0.0
    range_max: float = 100.0
    resolution: float = 0.1
    sampling_rate_hz: float = 10.0

    # Location on chip
    channel_id: Optional[str] = None
    position_um: Optional[tuple[float, float]] = None

    # State
    _status: SensorStatus = field(default=SensorStatus.READY, init=False)
    _calibration: Optional[CalibrationData] = field(default=None, init=False)
    _reading_history: list[SensorReading] = field(default_factory=list, init=False)
    _last_reading: Optional[SensorReading] = field(default=None, init=False)

    def __post_init__(self) -> None:
        """Set default unit based on sensor type."""
        if not self.unit:
            self.unit = self._default_unit()

    def _default_unit(self) -> str:
        """Get default unit for sensor type."""
        units = {
            SensorType.FLOW: "µL/min",
            SensorType.PRESSURE: "kPa",
            SensorType.TEMPERATURE: "°C",
            SensorType.PH: "pH",
            SensorType.CONDUCTIVITY: "µS/cm",
            SensorType.OPTICAL: "AU",
            SensorType.ELECTROCHEMICAL: "µA",
            SensorType.IMPEDANCE: "Ω",
        }
        return units.get(self.sensor_type, "")

    @property
    def status(self) -> SensorStatus:
        """Get sensor status."""
        return self._status

    @property
    def last_reading(self) -> Optional[SensorReading]:
        """Get most recent reading."""
        return self._last_reading

    @property
    def is_calibrated(self) -> bool:
        """Check if sensor is calibrated."""
        return self._calibration is not None

    def read(self) -> SensorReading:
        """
        Take a sensor reading.

        In a real implementation, this would interface with hardware.
        Here we simulate a reading with noise.

        Returns:
            Sensor reading
        """
        self._status = SensorStatus.READING

        # Simulate reading (in real implementation, read from hardware)
        mid_range = (self.range_max + self.range_min) / 2
        noise = np.random.normal(0, self.resolution)
        raw_value = mid_range + noise

        # Apply calibration if available
        if self._calibration:
            value = self._calibration.apply(raw_value)
        else:
            value = raw_value

        # Clamp to range
        value = max(self.range_min, min(self.range_max, value))

        reading = SensorReading(
            value=round(value, 3),
            unit=self.unit,
            sensor_id=self.sensor_id,
            quality=self._calculate_quality(value),
        )

        self._last_reading = reading
        self._reading_history.append(reading)
        self._status = SensorStatus.READY

        return reading

    def read_continuous(
        self,
        duration_seconds: float,
        callback: Optional[callable] = None,
    ) -> list[SensorReading]:
        """
        Take continuous readings over a duration.

        Args:
            duration_seconds: Duration to read
            callback: Optional callback for each reading

        Returns:
            List of readings
        """
        num_samples = int(duration_seconds * self.sampling_rate_hz)
        readings = []

        for _ in range(num_samples):
            reading = self.read()
            readings.append(reading)
            if callback:
                callback(reading)

        return readings

    def _calculate_quality(self, value: float) -> float:
        """Calculate data quality indicator."""
        # Quality decreases near range limits
        range_span = self.range_max - self.range_min
        distance_from_center = abs(value - (self.range_max + self.range_min) / 2)
        relative_distance = distance_from_center / (range_span / 2)

        # Quality drops at extremes
        return max(0.5, 1.0 - 0.5 * relative_distance**2)

    def calibrate(
        self,
        reference_values: Optional[list[float]] = None,
    ) -> dict[str, Any]:
        """
        Perform sensor calibration.

        Args:
            reference_values: Known reference values for calibration

        Returns:
            Calibration results
        """
        self._status = SensorStatus.CALIBRATING

        # Default two-point calibration
        if reference_values is None:
            reference_values = [self.range_min, self.range_max]

        # Take readings at reference points (simulated)
        measured_values = []
        for ref in reference_values:
            # Simulate measurement with some offset
            measured = ref * 1.02 + 0.5  # Simulate uncalibrated sensor
            measured_values.append(measured)

        # Linear regression
        measured = np.array(measured_values)
        reference = np.array(reference_values)

        slope, intercept = np.polyfit(measured, reference, 1)

        # Calculate R²
        predicted = slope * measured + intercept
        ss_res = np.sum((reference - predicted) ** 2)
        ss_tot = np.sum((reference - np.mean(reference)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 1.0

        self._calibration = CalibrationData(
            calibration_date=datetime.now(),
            calibration_points=list(zip(reference_values, measured_values)),
            slope=slope,
            intercept=intercept,
            r_squared=r_squared,
            valid_range=(min(reference_values), max(reference_values)),
        )

        self._status = SensorStatus.READY

        return {
            "slope": slope,
            "intercept": intercept,
            "r_squared": r_squared,
            "calibration_date": self._calibration.calibration_date.isoformat(),
        }

    def get_statistics(self, num_readings: int = 100) -> dict[str, float]:
        """
        Get statistics from recent readings.

        Args:
            num_readings: Number of recent readings to analyze

        Returns:
            Dictionary with mean, std, min, max
        """
        if not self._reading_history:
            return {"mean": 0, "std": 0, "min": 0, "max": 0}

        recent = self._reading_history[-num_readings:]
        values = [r.value for r in recent]

        return {
            "mean": float(np.mean(values)),
            "std": float(np.std(values)),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
            "count": len(values),
        }

    def clear_history(self) -> None:
        """Clear reading history."""
        self._reading_history = []

    def to_dict(self) -> dict[str, Any]:
        """Serialize sensor to dictionary."""
        return {
            "sensor_id": self.sensor_id,
            "name": self.name,
            "sensor_type": self.sensor_type.value,
            "unit": self.unit,
            "range": {"min": self.range_min, "max": self.range_max},
            "resolution": self.resolution,
            "sampling_rate_hz": self.sampling_rate_hz,
            "status": self._status.value,
            "is_calibrated": self.is_calibrated,
            "last_reading": self._last_reading.to_dict() if self._last_reading else None,
            "location": {
                "channel_id": self.channel_id,
                "position_um": self.position_um,
            },
        }

    def __repr__(self) -> str:
        return (
            f"Sensor(type={self.sensor_type.value}, "
            f"range=[{self.range_min}, {self.range_max}] {self.unit})"
        )


class SensorArray:
    """
    An array of sensors for multi-point measurement.

    Common in detection arrays and spatial monitoring.
    """

    def __init__(
        self,
        sensors: Optional[list[Sensor]] = None,
        name: Optional[str] = None,
    ) -> None:
        """Initialize sensor array."""
        self.name = name
        self._sensors: dict[str, Sensor] = {}

        if sensors:
            for sensor in sensors:
                self.add_sensor(sensor)

    def add_sensor(self, sensor: Sensor) -> None:
        """Add sensor to array."""
        self._sensors[sensor.sensor_id] = sensor

    def read_all(self) -> dict[str, SensorReading]:
        """Read all sensors simultaneously."""
        return {sid: s.read() for sid, s in self._sensors.items()}

    def calibrate_all(self) -> dict[str, dict[str, Any]]:
        """Calibrate all sensors."""
        return {sid: s.calibrate() for sid, s in self._sensors.items()}

    def get_sensor(self, sensor_id: str) -> Sensor:
        """Get sensor by ID."""
        return self._sensors[sensor_id]

    @property
    def sensors(self) -> list[Sensor]:
        """Get all sensors."""
        return list(self._sensors.values())

    def __len__(self) -> int:
        return len(self._sensors)
