"""
Microfluidic Pump Control

Pumps drive fluid flow through microfluidic devices. This module supports
various pump types commonly used in point-of-care applications.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
from uuid import uuid4


class PumpType(Enum):
    """Types of microfluidic pumps."""

    SYRINGE = "syringe"  # Syringe pump - precise volume control
    PERISTALTIC = "peristaltic"  # Peristaltic pump - continuous flow
    PRESSURE = "pressure"  # Pressure-driven flow
    PNEUMATIC = "pneumatic"  # Pneumatic pump
    ELECTROOSMOTIC = "electroosmotic"  # EOF pump
    PIEZOELECTRIC = "piezoelectric"  # Piezo-driven micropump
    CAPILLARY = "capillary"  # Passive capillary-driven


class PumpStatus(Enum):
    """Pump operational status."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"
    REFILLING = "refilling"


@dataclass
class PumpProfile:
    """Flow rate profile for programmable pumps."""

    name: str
    time_points: list[float]  # seconds
    flow_rates: list[float]  # µL/min

    def get_flow_rate(self, time: float) -> float:
        """
        Get interpolated flow rate at given time.

        Args:
            time: Time in seconds

        Returns:
            Flow rate in µL/min
        """
        if time <= self.time_points[0]:
            return self.flow_rates[0]
        if time >= self.time_points[-1]:
            return self.flow_rates[-1]

        # Linear interpolation
        for i in range(len(self.time_points) - 1):
            if self.time_points[i] <= time <= self.time_points[i + 1]:
                t1, t2 = self.time_points[i], self.time_points[i + 1]
                r1, r2 = self.flow_rates[i], self.flow_rates[i + 1]
                return r1 + (r2 - r1) * (time - t1) / (t2 - t1)

        return self.flow_rates[-1]


@dataclass
class Pump:
    """
    A microfluidic pump for driving fluid flow.

    Supports various pump types with configurable flow rates and profiles.

    Attributes:
        flow_rate: Target flow rate in µL/min
        pump_type: Type of pump mechanism
        name: Human-readable name
        pump_id: Unique identifier
        max_flow_rate: Maximum achievable flow rate
        min_flow_rate: Minimum achievable flow rate
    """

    flow_rate: float = 10.0  # µL/min
    pump_type: PumpType = PumpType.SYRINGE
    name: Optional[str] = None
    pump_id: str = field(default_factory=lambda: str(uuid4()))
    max_flow_rate: float = 1000.0  # µL/min
    min_flow_rate: float = 0.1  # µL/min

    # Syringe-specific parameters
    syringe_volume: Optional[float] = None  # µL

    # State
    _status: PumpStatus = field(default=PumpStatus.IDLE, init=False)
    _current_flow_rate: float = field(default=0.0, init=False)
    _total_volume_dispensed: float = field(default=0.0, init=False)
    _profile: Optional[PumpProfile] = field(default=None, init=False)
    _start_time: Optional[datetime] = field(default=None, init=False)

    def __post_init__(self) -> None:
        """Validate pump parameters."""
        if self.flow_rate < 0:
            raise ValueError("Flow rate must be non-negative")
        if self.flow_rate > self.max_flow_rate:
            raise ValueError(f"Flow rate exceeds maximum ({self.max_flow_rate} µL/min)")
        if self.flow_rate < self.min_flow_rate and self.flow_rate != 0:
            raise ValueError(f"Flow rate below minimum ({self.min_flow_rate} µL/min)")

    @property
    def status(self) -> PumpStatus:
        """Get current pump status."""
        return self._status

    @property
    def is_running(self) -> bool:
        """Check if pump is running."""
        return self._status == PumpStatus.RUNNING

    @property
    def current_flow_rate(self) -> float:
        """Get current flow rate."""
        return self._current_flow_rate

    @property
    def total_volume_dispensed(self) -> float:
        """Get total volume dispensed in µL."""
        return self._total_volume_dispensed

    def set_flow_rate(self, flow_rate: float) -> None:
        """
        Set the target flow rate.

        Args:
            flow_rate: Flow rate in µL/min
        """
        if flow_rate < 0:
            raise ValueError("Flow rate must be non-negative")
        if flow_rate > self.max_flow_rate:
            raise ValueError(f"Flow rate exceeds maximum ({self.max_flow_rate} µL/min)")
        if flow_rate < self.min_flow_rate and flow_rate != 0:
            raise ValueError(f"Flow rate below minimum ({self.min_flow_rate} µL/min)")

        self.flow_rate = flow_rate
        if self.is_running:
            self._current_flow_rate = flow_rate

    def set_profile(self, profile: PumpProfile) -> None:
        """
        Set a flow rate profile for time-varying flow.

        Args:
            profile: Flow rate profile
        """
        self._profile = profile

    def start(self) -> None:
        """Start the pump."""
        if self._status == PumpStatus.ERROR:
            raise RuntimeError("Cannot start pump in error state")

        self._status = PumpStatus.RUNNING
        self._current_flow_rate = self.flow_rate
        self._start_time = datetime.now()

    def stop(self) -> None:
        """Stop the pump."""
        self._status = PumpStatus.IDLE
        self._current_flow_rate = 0.0
        self._start_time = None

    def pause(self) -> None:
        """Pause the pump."""
        if self._status == PumpStatus.RUNNING:
            self._status = PumpStatus.PAUSED
            self._current_flow_rate = 0.0

    def resume(self) -> None:
        """Resume the pump from paused state."""
        if self._status == PumpStatus.PAUSED:
            self._status = PumpStatus.RUNNING
            self._current_flow_rate = self.flow_rate

    def dispense(self, volume: float) -> float:
        """
        Dispense a specific volume.

        Args:
            volume: Volume to dispense in µL

        Returns:
            Time required in seconds
        """
        if volume <= 0:
            raise ValueError("Volume must be positive")

        # Calculate time required
        time_required = (volume / self.flow_rate) * 60  # seconds
        self._total_volume_dispensed += volume

        return time_required

    def refill(self) -> None:
        """Initiate syringe refill (for syringe pumps)."""
        if self.pump_type != PumpType.SYRINGE:
            raise NotImplementedError("Refill only available for syringe pumps")

        self._status = PumpStatus.REFILLING
        self._total_volume_dispensed = 0.0

    def calculate_shear_rate(
        self,
        channel_width: float,
        channel_depth: float,
    ) -> float:
        """
        Calculate wall shear rate in a rectangular channel.

        Args:
            channel_width: Channel width in µm
            channel_depth: Channel depth in µm

        Returns:
            Wall shear rate in s⁻¹
        """
        # Flow rate in m³/s
        Q = self.flow_rate * 1e-9 / 60

        # Channel dimensions in m
        w = channel_width * 1e-6
        h = channel_depth * 1e-6

        # Wall shear rate for rectangular channel: γ = 6Q / (w * h²)
        shear_rate = 6 * Q / (w * h**2)

        return shear_rate

    def to_dict(self) -> dict[str, Any]:
        """Serialize pump to dictionary."""
        return {
            "pump_id": self.pump_id,
            "name": self.name,
            "pump_type": self.pump_type.value,
            "flow_rate_uL_min": self.flow_rate,
            "max_flow_rate_uL_min": self.max_flow_rate,
            "min_flow_rate_uL_min": self.min_flow_rate,
            "status": self._status.value,
            "current_flow_rate_uL_min": self._current_flow_rate,
            "total_volume_dispensed_uL": self._total_volume_dispensed,
        }

    def __repr__(self) -> str:
        return (
            f"Pump(type={self.pump_type.value}, "
            f"flow_rate={self.flow_rate} µL/min, "
            f"status={self._status.value})"
        )


class PumpController:
    """
    Controller for managing multiple pumps.

    Provides synchronized control and monitoring of pump arrays.
    """

    def __init__(self) -> None:
        """Initialize pump controller."""
        self._pumps: dict[str, Pump] = {}
        self._callbacks: list[Callable[[str, PumpStatus], None]] = []

    def add_pump(self, pump: Pump) -> None:
        """Add a pump to the controller."""
        self._pumps[pump.pump_id] = pump

    def remove_pump(self, pump_id: str) -> None:
        """Remove a pump from the controller."""
        if pump_id in self._pumps:
            del self._pumps[pump_id]

    def get_pump(self, pump_id: str) -> Pump:
        """Get pump by ID."""
        if pump_id not in self._pumps:
            raise KeyError(f"Pump {pump_id} not found")
        return self._pumps[pump_id]

    def start_all(self) -> None:
        """Start all pumps."""
        for pump in self._pumps.values():
            pump.start()

    def stop_all(self) -> None:
        """Stop all pumps."""
        for pump in self._pumps.values():
            pump.stop()

    def set_all_flow_rates(self, flow_rate: float) -> None:
        """Set flow rate for all pumps."""
        for pump in self._pumps.values():
            pump.set_flow_rate(flow_rate)

    def get_status(self) -> dict[str, dict[str, Any]]:
        """Get status of all pumps."""
        return {pid: p.to_dict() for pid, p in self._pumps.items()}

    def register_callback(
        self,
        callback: Callable[[str, PumpStatus], None],
    ) -> None:
        """
        Register callback for pump status changes.

        Args:
            callback: Function called with (pump_id, new_status)
        """
        self._callbacks.append(callback)

    def __len__(self) -> int:
        return len(self._pumps)

    def __repr__(self) -> str:
        return f"PumpController(pumps={len(self._pumps)})"
