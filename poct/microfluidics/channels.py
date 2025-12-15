"""
Microfluidic Channel Definitions and Network Management

Channels are the fundamental building blocks of microfluidic devices,
carrying fluids between different functional areas of the chip.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import numpy as np


class ChannelGeometry(Enum):
    """Cross-sectional geometry of microfluidic channels."""

    RECTANGULAR = "rectangular"
    CIRCULAR = "circular"
    TRAPEZOIDAL = "trapezoidal"
    SEMICIRCULAR = "semicircular"


class ChannelType(Enum):
    """Functional type of channel."""

    MAIN = "main"  # Primary flow channel
    INLET = "inlet"  # Sample/reagent input
    OUTLET = "outlet"  # Output/waste
    MIXING = "mixing"  # Mixing channel (serpentine, herringbone)
    DETECTION = "detection"  # Detection zone
    SEPARATION = "separation"  # Separation channel


@dataclass
class Channel:
    """
    A microfluidic channel segment.

    Channels are characterized by their geometry and dimensions,
    typically in the micrometer range for microfluidic applications.

    Attributes:
        width: Channel width in micrometers (µm)
        depth: Channel depth in micrometers (µm)
        length: Channel length in micrometers (µm)
        geometry: Cross-sectional geometry
        channel_type: Functional type
        name: Optional human-readable name
        channel_id: Unique identifier
    """

    width: float  # µm
    depth: float  # µm
    length: float  # µm
    geometry: ChannelGeometry = ChannelGeometry.RECTANGULAR
    channel_type: ChannelType = ChannelType.MAIN
    name: Optional[str] = None
    channel_id: str = field(default_factory=lambda: str(uuid4()))

    # Position on chip (optional)
    start_position: Optional[tuple[float, float]] = None  # (x, y) in µm
    end_position: Optional[tuple[float, float]] = None

    def __post_init__(self) -> None:
        """Validate channel dimensions."""
        if self.width <= 0:
            raise ValueError("Channel width must be positive")
        if self.depth <= 0:
            raise ValueError("Channel depth must be positive")
        if self.length <= 0:
            raise ValueError("Channel length must be positive")

    @property
    def cross_sectional_area(self) -> float:
        """
        Calculate cross-sectional area in µm².

        Returns:
            Cross-sectional area based on geometry
        """
        if self.geometry == ChannelGeometry.RECTANGULAR:
            return self.width * self.depth
        elif self.geometry == ChannelGeometry.CIRCULAR:
            # Width is diameter
            return np.pi * (self.width / 2) ** 2
        elif self.geometry == ChannelGeometry.SEMICIRCULAR:
            return 0.5 * np.pi * (self.width / 2) ** 2
        elif self.geometry == ChannelGeometry.TRAPEZOIDAL:
            # Assume 54.7° sidewall angle (common in silicon etching)
            bottom_width = self.width - 2 * self.depth / np.tan(np.radians(54.7))
            return 0.5 * (self.width + bottom_width) * self.depth
        return self.width * self.depth

    @property
    def hydraulic_diameter(self) -> float:
        """
        Calculate hydraulic diameter in µm.

        The hydraulic diameter is used for calculating flow characteristics
        in non-circular channels.

        Returns:
            Hydraulic diameter
        """
        if self.geometry == ChannelGeometry.CIRCULAR:
            return self.width

        # For rectangular channels: Dh = 4A/P
        area = self.cross_sectional_area
        perimeter = self._wetted_perimeter
        return 4 * area / perimeter

    @property
    def _wetted_perimeter(self) -> float:
        """Calculate wetted perimeter in µm."""
        if self.geometry == ChannelGeometry.RECTANGULAR:
            return 2 * (self.width + self.depth)
        elif self.geometry == ChannelGeometry.CIRCULAR:
            return np.pi * self.width
        elif self.geometry == ChannelGeometry.SEMICIRCULAR:
            return np.pi * self.width / 2 + self.width
        elif self.geometry == ChannelGeometry.TRAPEZOIDAL:
            bottom_width = self.width - 2 * self.depth / np.tan(np.radians(54.7))
            sidewall = self.depth / np.sin(np.radians(54.7))
            return bottom_width + 2 * sidewall
        return 2 * (self.width + self.depth)

    @property
    def aspect_ratio(self) -> float:
        """
        Calculate aspect ratio (width/depth).

        Returns:
            Aspect ratio
        """
        return self.width / self.depth

    @property
    def volume(self) -> float:
        """
        Calculate channel volume in µL.

        Returns:
            Channel volume in microliters
        """
        # Area in µm², length in µm, volume in µm³
        volume_um3 = self.cross_sectional_area * self.length
        # Convert µm³ to µL (1 µL = 10^9 µm³)
        return volume_um3 / 1e9

    def calculate_resistance(self, viscosity: float = 1.0) -> float:
        """
        Calculate hydraulic resistance.

        For rectangular channels with low aspect ratio, uses the
        approximation for Poiseuille flow.

        Args:
            viscosity: Dynamic viscosity in mPa·s (default: water = 1.0)

        Returns:
            Hydraulic resistance in Pa·s/m³
        """
        # Convert dimensions to meters
        w = self.width * 1e-6
        h = self.depth * 1e-6
        L = self.length * 1e-6
        mu = viscosity * 1e-3  # mPa·s to Pa·s

        # For rectangular channel with h < w
        if h < w:
            # Bruus approximation for rectangular channels
            R = (12 * mu * L) / (w * h**3 * (1 - 0.63 * h / w))
        else:
            # Swap dimensions if h > w
            R = (12 * mu * L) / (h * w**3 * (1 - 0.63 * w / h))

        return R

    def calculate_reynolds_number(
        self,
        flow_rate: float,
        density: float = 1000.0,
        viscosity: float = 1.0,
    ) -> float:
        """
        Calculate Reynolds number for given flow conditions.

        Args:
            flow_rate: Volumetric flow rate in µL/min
            density: Fluid density in kg/m³
            viscosity: Dynamic viscosity in mPa·s

        Returns:
            Reynolds number (dimensionless)
        """
        # Convert flow rate to m³/s
        Q = flow_rate * 1e-9 / 60  # µL/min to m³/s

        # Calculate velocity
        A = self.cross_sectional_area * 1e-12  # µm² to m²
        v = Q / A

        # Hydraulic diameter in meters
        Dh = self.hydraulic_diameter * 1e-6

        # Reynolds number: Re = ρvDh/µ
        mu = viscosity * 1e-3  # mPa·s to Pa·s
        Re = density * v * Dh / mu

        return Re

    def is_laminar(
        self,
        flow_rate: float,
        density: float = 1000.0,
        viscosity: float = 1.0,
    ) -> bool:
        """
        Check if flow is laminar at given flow rate.

        Microfluidic flows are typically laminar (Re < 2300).

        Args:
            flow_rate: Volumetric flow rate in µL/min
            density: Fluid density in kg/m³
            viscosity: Dynamic viscosity in mPa·s

        Returns:
            True if flow is laminar
        """
        Re = self.calculate_reynolds_number(flow_rate, density, viscosity)
        return Re < 2300

    def to_dict(self) -> dict[str, Any]:
        """Serialize channel to dictionary."""
        return {
            "channel_id": self.channel_id,
            "name": self.name,
            "dimensions": {
                "width_um": self.width,
                "depth_um": self.depth,
                "length_um": self.length,
            },
            "geometry": self.geometry.value,
            "channel_type": self.channel_type.value,
            "calculated": {
                "cross_sectional_area_um2": self.cross_sectional_area,
                "hydraulic_diameter_um": self.hydraulic_diameter,
                "volume_uL": self.volume,
                "aspect_ratio": self.aspect_ratio,
            },
        }

    def __repr__(self) -> str:
        return (
            f"Channel(width={self.width}µm, depth={self.depth}µm, "
            f"length={self.length}µm, type={self.channel_type.value})"
        )


@dataclass
class Junction:
    """
    A junction connecting multiple channels.

    Junctions are where channels meet and fluid can split or combine.
    """

    connected_channels: list[str]
    junction_type: str = "t_junction"
    position: Optional[tuple[float, float]] = None
    junction_id: str = field(default_factory=lambda: str(uuid4()))

    def to_dict(self) -> dict[str, Any]:
        """Serialize junction to dictionary."""
        return {
            "junction_id": self.junction_id,
            "type": self.junction_type,
            "connected_channels": self.connected_channels,
            "position": self.position,
        }


class ChannelNetwork:
    """
    A network of connected microfluidic channels.

    Manages the topology of channels and junctions for flow simulation.
    """

    def __init__(self, channels: Optional[list[Channel]] = None) -> None:
        """
        Initialize channel network.

        Args:
            channels: Initial list of channels
        """
        self._channels: dict[str, Channel] = {}
        self._junctions: dict[str, Junction] = {}
        self._adjacency: dict[str, list[str]] = {}  # channel_id -> connected channel_ids

        if channels:
            for channel in channels:
                self.add_channel(channel)

    def add_channel(self, channel: Channel) -> None:
        """Add a channel to the network."""
        self._channels[channel.channel_id] = channel
        self._adjacency[channel.channel_id] = []

    def add_junction(self, junction: Junction) -> None:
        """Add a junction to the network."""
        self._junctions[junction.junction_id] = junction

        # Update adjacency
        for i, ch1 in enumerate(junction.connected_channels):
            for ch2 in junction.connected_channels[i + 1:]:
                if ch1 in self._adjacency:
                    self._adjacency[ch1].append(ch2)
                if ch2 in self._adjacency:
                    self._adjacency[ch2].append(ch1)

    def get_channel(self, channel_id: str) -> Channel:
        """Get channel by ID."""
        if channel_id not in self._channels:
            raise KeyError(f"Channel {channel_id} not found")
        return self._channels[channel_id]

    def get_connected_channels(self, channel_id: str) -> list[Channel]:
        """Get channels connected to the given channel."""
        if channel_id not in self._adjacency:
            raise KeyError(f"Channel {channel_id} not found")
        return [self._channels[cid] for cid in self._adjacency[channel_id]]

    @property
    def total_volume(self) -> float:
        """Calculate total network volume in µL."""
        return sum(c.volume for c in self._channels.values())

    @property
    def inlet_channels(self) -> list[Channel]:
        """Get all inlet channels."""
        return [
            c for c in self._channels.values()
            if c.channel_type == ChannelType.INLET
        ]

    @property
    def outlet_channels(self) -> list[Channel]:
        """Get all outlet channels."""
        return [
            c for c in self._channels.values()
            if c.channel_type == ChannelType.OUTLET
        ]

    def calculate_total_resistance(self, viscosity: float = 1.0) -> float:
        """
        Calculate total network resistance.

        This is a simplified calculation assuming series flow.

        Args:
            viscosity: Dynamic viscosity in mPa·s

        Returns:
            Total hydraulic resistance
        """
        return sum(c.calculate_resistance(viscosity) for c in self._channels.values())

    def to_dict(self) -> dict[str, Any]:
        """Serialize network to dictionary."""
        return {
            "channels": [c.to_dict() for c in self._channels.values()],
            "junctions": [j.to_dict() for j in self._junctions.values()],
            "total_volume_uL": self.total_volume,
        }

    def __len__(self) -> int:
        return len(self._channels)

    def __repr__(self) -> str:
        return f"ChannelNetwork(channels={len(self._channels)}, junctions={len(self._junctions)})"
