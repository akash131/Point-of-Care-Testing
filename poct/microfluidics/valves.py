"""
Microfluidic Valve Control

Valves control fluid routing in microfluidic devices, enabling complex
fluid manipulation and sample processing protocols.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
from uuid import uuid4


class ValveType(Enum):
    """Types of microfluidic valves."""

    PNEUMATIC = "pneumatic"  # PDMS membrane valve
    SOLENOID = "solenoid"  # Solenoid-actuated
    PINCH = "pinch"  # Tube pinch valve
    ROTARY = "rotary"  # Rotary selector valve
    CHECK = "check"  # One-way check valve
    QUAKE = "quake"  # Quake-style push-down valve
    ELECTROCHEMICAL = "electrochemical"  # Electrochemically actuated


class ValveState(Enum):
    """Valve state."""

    OPEN = "open"
    CLOSED = "closed"
    PARTIAL = "partial"  # For proportional valves


class ValveMode(Enum):
    """Valve operation mode."""

    NORMALLY_OPEN = "normally_open"
    NORMALLY_CLOSED = "normally_closed"


@dataclass
class Valve:
    """
    A microfluidic valve for flow control.

    Valves can be binary (open/closed) or proportional, and may be
    normally open or normally closed.

    Attributes:
        valve_type: Type of valve mechanism
        mode: Normal state (open or closed)
        name: Human-readable name
        valve_id: Unique identifier
        response_time_ms: Actuation response time
        max_pressure_kpa: Maximum operating pressure
    """

    valve_type: ValveType = ValveType.PNEUMATIC
    mode: ValveMode = ValveMode.NORMALLY_CLOSED
    name: Optional[str] = None
    valve_id: str = field(default_factory=lambda: str(uuid4()))
    response_time_ms: float = 10.0  # milliseconds
    max_pressure_kpa: float = 200.0  # kPa

    # Proportional valve parameters
    is_proportional: bool = False
    position: float = field(default=0.0)  # 0.0 = closed, 1.0 = open

    # Connected channels
    inlet_channel_id: Optional[str] = None
    outlet_channel_id: Optional[str] = None

    # State
    _state: ValveState = field(init=False)
    _actuation_count: int = field(default=0, init=False)
    _last_actuation: Optional[datetime] = field(default=None, init=False)

    def __post_init__(self) -> None:
        """Initialize valve state based on mode."""
        if self.mode == ValveMode.NORMALLY_OPEN:
            self._state = ValveState.OPEN
            self.position = 1.0
        else:
            self._state = ValveState.CLOSED
            self.position = 0.0

    @property
    def state(self) -> ValveState:
        """Get current valve state."""
        return self._state

    @property
    def is_open(self) -> bool:
        """Check if valve is open."""
        return self._state == ValveState.OPEN

    @property
    def actuation_count(self) -> int:
        """Get total actuation count."""
        return self._actuation_count

    def open(self) -> None:
        """Open the valve."""
        self._state = ValveState.OPEN
        self.position = 1.0
        self._record_actuation()

    def close(self) -> None:
        """Close the valve."""
        self._state = ValveState.CLOSED
        self.position = 0.0
        self._record_actuation()

    def toggle(self) -> None:
        """Toggle valve state."""
        if self.is_open:
            self.close()
        else:
            self.open()

    def set_position(self, position: float) -> None:
        """
        Set valve position (for proportional valves).

        Args:
            position: Position from 0.0 (closed) to 1.0 (open)
        """
        if not self.is_proportional:
            raise NotImplementedError("Position control requires proportional valve")

        if not 0.0 <= position <= 1.0:
            raise ValueError("Position must be between 0.0 and 1.0")

        self.position = position

        if position == 0.0:
            self._state = ValveState.CLOSED
        elif position == 1.0:
            self._state = ValveState.OPEN
        else:
            self._state = ValveState.PARTIAL

        self._record_actuation()

    def _record_actuation(self) -> None:
        """Record actuation event."""
        self._actuation_count += 1
        self._last_actuation = datetime.now()

    def reset_to_normal(self) -> None:
        """Reset valve to normal state."""
        if self.mode == ValveMode.NORMALLY_OPEN:
            self.open()
        else:
            self.close()

    def calculate_flow_coefficient(self) -> float:
        """
        Calculate flow coefficient based on position.

        Returns:
            Flow coefficient (0.0 to 1.0)
        """
        if not self.is_proportional:
            return 1.0 if self.is_open else 0.0

        # Non-linear response typical of valves
        # Using equal percentage characteristic
        return self.position ** 2

    def to_dict(self) -> dict[str, Any]:
        """Serialize valve to dictionary."""
        return {
            "valve_id": self.valve_id,
            "name": self.name,
            "valve_type": self.valve_type.value,
            "mode": self.mode.value,
            "state": self._state.value,
            "is_proportional": self.is_proportional,
            "position": self.position,
            "response_time_ms": self.response_time_ms,
            "max_pressure_kpa": self.max_pressure_kpa,
            "actuation_count": self._actuation_count,
            "connected_channels": {
                "inlet": self.inlet_channel_id,
                "outlet": self.outlet_channel_id,
            },
        }

    def __repr__(self) -> str:
        return (
            f"Valve(type={self.valve_type.value}, "
            f"state={self._state.value}, "
            f"mode={self.mode.value})"
        )


@dataclass
class MultiplexerValve:
    """
    A rotary multiplexer valve for selecting between multiple channels.

    Common in sample injection and fraction collection.
    """

    num_positions: int = 6
    name: Optional[str] = None
    valve_id: str = field(default_factory=lambda: str(uuid4()))

    _current_position: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.num_positions < 2:
            raise ValueError("Multiplexer must have at least 2 positions")

    @property
    def position(self) -> int:
        """Get current position (1-indexed)."""
        return self._current_position

    def select(self, position: int) -> None:
        """
        Select a position.

        Args:
            position: Position number (1-indexed)
        """
        if not 1 <= position <= self.num_positions:
            raise ValueError(f"Position must be between 1 and {self.num_positions}")
        self._current_position = position

    def next_position(self) -> int:
        """Advance to next position."""
        self._current_position = (self._current_position % self.num_positions) + 1
        return self._current_position

    def previous_position(self) -> int:
        """Go to previous position."""
        self._current_position = ((self._current_position - 2) % self.num_positions) + 1
        return self._current_position

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "valve_id": self.valve_id,
            "name": self.name,
            "num_positions": self.num_positions,
            "current_position": self._current_position,
        }


class ValveController:
    """
    Controller for managing multiple valves.

    Provides synchronized control and valve sequencing.
    """

    def __init__(self) -> None:
        """Initialize valve controller."""
        self._valves: dict[str, Valve] = {}
        self._multiplexers: dict[str, MultiplexerValve] = {}
        self._sequences: dict[str, list[tuple[str, bool]]] = {}

    def add_valve(self, valve: Valve) -> None:
        """Add a valve to the controller."""
        self._valves[valve.valve_id] = valve

    def add_multiplexer(self, multiplexer: MultiplexerValve) -> None:
        """Add a multiplexer valve to the controller."""
        self._multiplexers[multiplexer.valve_id] = multiplexer

    def get_valve(self, valve_id: str) -> Valve:
        """Get valve by ID."""
        if valve_id not in self._valves:
            raise KeyError(f"Valve {valve_id} not found")
        return self._valves[valve_id]

    def open_valve(self, valve_id: str) -> None:
        """Open a valve by ID."""
        self.get_valve(valve_id).open()

    def close_valve(self, valve_id: str) -> None:
        """Close a valve by ID."""
        self.get_valve(valve_id).close()

    def close_all(self) -> None:
        """Close all valves."""
        for valve in self._valves.values():
            valve.close()

    def open_all(self) -> None:
        """Open all valves."""
        for valve in self._valves.values():
            valve.open()

    def reset_all(self) -> None:
        """Reset all valves to normal state."""
        for valve in self._valves.values():
            valve.reset_to_normal()

    def define_sequence(
        self,
        name: str,
        steps: list[tuple[str, bool]],
    ) -> None:
        """
        Define a valve actuation sequence.

        Args:
            name: Sequence name
            steps: List of (valve_id, is_open) tuples
        """
        for valve_id, _ in steps:
            if valve_id not in self._valves:
                raise KeyError(f"Valve {valve_id} not found")
        self._sequences[name] = steps

    def execute_sequence(self, name: str) -> None:
        """Execute a defined sequence."""
        if name not in self._sequences:
            raise KeyError(f"Sequence {name} not found")

        for valve_id, is_open in self._sequences[name]:
            valve = self._valves[valve_id]
            if is_open:
                valve.open()
            else:
                valve.close()

    def get_status(self) -> dict[str, dict[str, Any]]:
        """Get status of all valves."""
        return {vid: v.to_dict() for vid, v in self._valves.items()}

    def __len__(self) -> int:
        return len(self._valves)

    def __repr__(self) -> str:
        return f"ValveController(valves={len(self._valves)})"
