"""
Microfluidic Chip Design and Control

This module provides the main interface for microfluidic lab-on-chip devices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import numpy as np

from poct.microfluidics.channels import Channel, ChannelNetwork, Junction
from poct.microfluidics.pumps import Pump, PumpController
from poct.microfluidics.valves import Valve, ValveController
from poct.microfluidics.sensors import Sensor, SensorReading
from poct.microfluidics.flow import FlowSimulator, FluidProperties


class ChipMaterial(Enum):
    """Materials commonly used for microfluidic chip fabrication."""

    PDMS = "pdms"  # Polydimethylsiloxane - most common
    GLASS = "glass"
    SILICON = "silicon"
    PMMA = "pmma"  # Poly(methyl methacrylate)
    COC = "coc"  # Cyclic olefin copolymer
    PAPER = "paper"  # Paper-based microfluidics


class ChipStatus(Enum):
    """Operational status of a microfluidic chip."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"
    CALIBRATING = "calibrating"
    CLEANING = "cleaning"


@dataclass
class ChipDesign:
    """Design specifications for a microfluidic chip."""

    name: str
    version: str = "1.0"
    material: ChipMaterial = ChipMaterial.PDMS
    width_mm: float = 75.0  # Standard microscope slide width
    height_mm: float = 25.0  # Standard microscope slide height
    thickness_mm: float = 1.0
    description: str = ""
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """Convert design to dictionary."""
        return {
            "name": self.name,
            "version": self.version,
            "material": self.material.value,
            "dimensions": {
                "width_mm": self.width_mm,
                "height_mm": self.height_mm,
                "thickness_mm": self.thickness_mm,
            },
            "description": self.description,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class SimulationResult:
    """Results from a microfluidic simulation."""

    duration_seconds: float
    time_steps: np.ndarray
    flow_rates: dict[str, np.ndarray]  # channel_id -> flow rates over time
    pressures: dict[str, np.ndarray]  # node_id -> pressures over time
    concentrations: Optional[dict[str, np.ndarray]] = None
    temperature: Optional[np.ndarray] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def num_time_steps(self) -> int:
        """Number of time steps in the simulation."""
        return len(self.time_steps)

    def get_average_flow_rate(self, channel_id: str) -> float:
        """Get average flow rate for a channel."""
        if channel_id in self.flow_rates:
            return float(np.mean(self.flow_rates[channel_id]))
        raise KeyError(f"Channel {channel_id} not found in results")


class MicrofluidicChip:
    """
    Main class for microfluidic lab-on-chip device control and simulation.

    A microfluidic chip integrates multiple laboratory functions on a single
    chip of only millimeters to centimeters in size. This class provides:

    - Chip design and configuration
    - Channel network management
    - Pump and valve control
    - Sensor data acquisition
    - Flow simulation

    Example:
        >>> chip = MicrofluidicChip(name="sample_processor")
        >>> chip.add_channel(Channel(width=100, depth=50, length=1000))
        >>> chip.add_pump(Pump(flow_rate=10))
        >>> result = chip.simulate(duration=60)
    """

    def __init__(
        self,
        name: str,
        design: Optional[ChipDesign] = None,
        chip_id: Optional[str] = None,
    ) -> None:
        """
        Initialize a microfluidic chip.

        Args:
            name: Human-readable name for the chip
            design: Optional chip design specifications
            chip_id: Optional unique identifier (auto-generated if not provided)
        """
        self.name = name
        self.chip_id = chip_id or str(uuid4())
        self.design = design or ChipDesign(name=name)
        self.status = ChipStatus.IDLE

        # Components
        self._channels: dict[str, Channel] = {}
        self._channel_network: Optional[ChannelNetwork] = None
        self._pumps: dict[str, Pump] = {}
        self._valves: dict[str, Valve] = {}
        self._sensors: dict[str, Sensor] = {}

        # Controllers
        self._pump_controller: Optional[PumpController] = None
        self._valve_controller: Optional[ValveController] = None

        # Simulation
        self._simulator: Optional[FlowSimulator] = None
        self._fluid_properties = FluidProperties()

        # State
        self._created_at = datetime.now()
        self._last_run: Optional[datetime] = None
        self._run_count = 0

    @property
    def channels(self) -> list[Channel]:
        """Get all channels on the chip."""
        return list(self._channels.values())

    @property
    def pumps(self) -> list[Pump]:
        """Get all pumps connected to the chip."""
        return list(self._pumps.values())

    @property
    def valves(self) -> list[Valve]:
        """Get all valves on the chip."""
        return list(self._valves.values())

    @property
    def sensors(self) -> list[Sensor]:
        """Get all sensors on the chip."""
        return list(self._sensors.values())

    def add_channel(self, channel: Channel) -> str:
        """
        Add a channel to the chip.

        Args:
            channel: Channel to add

        Returns:
            Channel ID
        """
        self._channels[channel.channel_id] = channel
        self._invalidate_network()
        return channel.channel_id

    def add_pump(self, pump: Pump) -> str:
        """
        Add a pump to the chip.

        Args:
            pump: Pump to add

        Returns:
            Pump ID
        """
        self._pumps[pump.pump_id] = pump
        return pump.pump_id

    def add_valve(self, valve: Valve) -> str:
        """
        Add a valve to the chip.

        Args:
            valve: Valve to add

        Returns:
            Valve ID
        """
        self._valves[valve.valve_id] = valve
        return valve.valve_id

    def add_sensor(self, sensor: Sensor) -> str:
        """
        Add a sensor to the chip.

        Args:
            sensor: Sensor to add

        Returns:
            Sensor ID
        """
        self._sensors[sensor.sensor_id] = sensor
        return sensor.sensor_id

    def connect_channels(
        self,
        channel1_id: str,
        channel2_id: str,
        junction_type: str = "t_junction",
    ) -> Junction:
        """
        Connect two channels with a junction.

        Args:
            channel1_id: First channel ID
            channel2_id: Second channel ID
            junction_type: Type of junction (t_junction, cross, y_junction)

        Returns:
            Created junction
        """
        if channel1_id not in self._channels:
            raise ValueError(f"Channel {channel1_id} not found")
        if channel2_id not in self._channels:
            raise ValueError(f"Channel {channel2_id} not found")

        junction = Junction(
            connected_channels=[channel1_id, channel2_id],
            junction_type=junction_type,
        )
        self._invalidate_network()
        return junction

    def _invalidate_network(self) -> None:
        """Invalidate the channel network cache."""
        self._channel_network = None

    def _build_network(self) -> ChannelNetwork:
        """Build or retrieve the channel network."""
        if self._channel_network is None:
            self._channel_network = ChannelNetwork(
                channels=list(self._channels.values())
            )
        return self._channel_network

    def set_fluid_properties(
        self,
        viscosity: float = 1.0,
        density: float = 1000.0,
        surface_tension: float = 0.072,
    ) -> None:
        """
        Set fluid properties for simulation.

        Args:
            viscosity: Dynamic viscosity in mPa·s (default: water = 1.0)
            density: Density in kg/m³ (default: water = 1000)
            surface_tension: Surface tension in N/m (default: water = 0.072)
        """
        self._fluid_properties = FluidProperties(
            viscosity=viscosity,
            density=density,
            surface_tension=surface_tension,
        )

    def simulate(
        self,
        duration: float,
        time_step: float = 0.1,
        include_mixing: bool = False,
    ) -> SimulationResult:
        """
        Run a flow simulation on the chip.

        Args:
            duration: Simulation duration in seconds
            time_step: Time step in seconds
            include_mixing: Whether to simulate mixing/diffusion

        Returns:
            SimulationResult with flow rates, pressures, etc.
        """
        self.status = ChipStatus.RUNNING

        try:
            network = self._build_network()

            simulator = FlowSimulator(
                network=network,
                pumps=list(self._pumps.values()),
                valves=list(self._valves.values()),
                fluid_properties=self._fluid_properties,
            )

            result = simulator.run(
                duration=duration,
                time_step=time_step,
                include_mixing=include_mixing,
            )

            self._last_run = datetime.now()
            self._run_count += 1
            self.status = ChipStatus.IDLE

            return result

        except Exception as e:
            self.status = ChipStatus.ERROR
            raise RuntimeError(f"Simulation failed: {e}") from e

    def read_sensors(self) -> dict[str, SensorReading]:
        """
        Read current values from all sensors.

        Returns:
            Dictionary mapping sensor ID to reading
        """
        readings = {}
        for sensor_id, sensor in self._sensors.items():
            readings[sensor_id] = sensor.read()
        return readings

    def start_flow(self, pump_id: Optional[str] = None) -> None:
        """
        Start flow through the chip.

        Args:
            pump_id: Specific pump to start (all if None)
        """
        self.status = ChipStatus.RUNNING

        if pump_id:
            if pump_id not in self._pumps:
                raise ValueError(f"Pump {pump_id} not found")
            self._pumps[pump_id].start()
        else:
            for pump in self._pumps.values():
                pump.start()

    def stop_flow(self, pump_id: Optional[str] = None) -> None:
        """
        Stop flow through the chip.

        Args:
            pump_id: Specific pump to stop (all if None)
        """
        if pump_id:
            if pump_id not in self._pumps:
                raise ValueError(f"Pump {pump_id} not found")
            self._pumps[pump_id].stop()
        else:
            for pump in self._pumps.values():
                pump.stop()

        if all(not p.is_running for p in self._pumps.values()):
            self.status = ChipStatus.IDLE

    def set_valve_state(self, valve_id: str, is_open: bool) -> None:
        """
        Set the state of a valve.

        Args:
            valve_id: Valve ID
            is_open: True to open, False to close
        """
        if valve_id not in self._valves:
            raise ValueError(f"Valve {valve_id} not found")

        if is_open:
            self._valves[valve_id].open()
        else:
            self._valves[valve_id].close()

    def calibrate(self) -> dict[str, Any]:
        """
        Run calibration routine for all sensors.

        Returns:
            Calibration results
        """
        self.status = ChipStatus.CALIBRATING

        results = {}
        for sensor_id, sensor in self._sensors.items():
            results[sensor_id] = sensor.calibrate()

        self.status = ChipStatus.IDLE
        return results

    def clean(self, flush_volume: float = 1000.0) -> None:
        """
        Run cleaning routine.

        Args:
            flush_volume: Volume of cleaning solution in µL
        """
        self.status = ChipStatus.CLEANING
        # In a real implementation, this would control pumps
        # to flush cleaning solution through the channels
        self.status = ChipStatus.IDLE

    def get_status(self) -> dict[str, Any]:
        """Get comprehensive chip status."""
        return {
            "chip_id": self.chip_id,
            "name": self.name,
            "status": self.status.value,
            "design": self.design.to_dict(),
            "components": {
                "channels": len(self._channels),
                "pumps": len(self._pumps),
                "valves": len(self._valves),
                "sensors": len(self._sensors),
            },
            "statistics": {
                "created_at": self._created_at.isoformat(),
                "last_run": self._last_run.isoformat() if self._last_run else None,
                "run_count": self._run_count,
            },
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize chip to dictionary."""
        return {
            "chip_id": self.chip_id,
            "name": self.name,
            "design": self.design.to_dict(),
            "channels": [c.to_dict() for c in self._channels.values()],
            "pumps": [p.to_dict() for p in self._pumps.values()],
            "valves": [v.to_dict() for v in self._valves.values()],
            "sensors": [s.to_dict() for s in self._sensors.values()],
        }

    def __repr__(self) -> str:
        return (
            f"MicrofluidicChip(name='{self.name}', "
            f"channels={len(self._channels)}, "
            f"pumps={len(self._pumps)}, "
            f"status={self.status.value})"
        )
