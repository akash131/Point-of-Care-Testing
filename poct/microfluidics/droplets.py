"""
Droplet Generation and Manipulation

Droplet-based microfluidics enables high-throughput assays by compartmentalizing
reactions in discrete droplets.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import numpy as np


class DropletGenerationMethod(Enum):
    """Methods for droplet generation."""

    T_JUNCTION = "t_junction"
    FLOW_FOCUSING = "flow_focusing"
    CO_FLOW = "co_flow"
    STEP_EMULSIFICATION = "step_emulsification"


class DropletStatus(Enum):
    """Droplet status in the system."""

    GENERATED = "generated"
    IN_TRANSIT = "in_transit"
    INCUBATING = "incubating"
    DETECTED = "detected"
    SORTED = "sorted"
    COLLECTED = "collected"


@dataclass
class Droplet:
    """
    A single droplet in the microfluidic system.

    Attributes:
        volume: Droplet volume in picoliters (pL)
        diameter: Droplet diameter in micrometers (µm)
        contents: Description of droplet contents
        droplet_id: Unique identifier
    """

    volume: float  # pL
    diameter: float  # µm
    contents: str = ""
    droplet_id: str = field(default_factory=lambda: str(uuid4()))

    # Position tracking
    position: Optional[tuple[float, float]] = None  # (x, y) in µm
    velocity: float = 0.0  # µm/s

    # State
    status: DropletStatus = DropletStatus.GENERATED
    created_at: datetime = field(default_factory=datetime.now)

    # Detection data
    fluorescence: Optional[float] = None
    absorbance: Optional[float] = None

    @classmethod
    def from_diameter(cls, diameter: float, **kwargs: Any) -> Droplet:
        """
        Create droplet from diameter.

        Args:
            diameter: Droplet diameter in µm

        Returns:
            Droplet instance
        """
        # Volume of sphere: V = (4/3)πr³
        # Convert µm³ to pL: 1 pL = 10⁶ µm³
        radius = diameter / 2
        volume = (4/3) * np.pi * radius**3 / 1e6
        return cls(volume=volume, diameter=diameter, **kwargs)

    @classmethod
    def from_volume(cls, volume: float, **kwargs: Any) -> Droplet:
        """
        Create droplet from volume.

        Args:
            volume: Droplet volume in pL

        Returns:
            Droplet instance
        """
        # Diameter from volume: d = 2 * (3V/4π)^(1/3)
        # Convert pL to µm³: 1 pL = 10⁶ µm³
        volume_um3 = volume * 1e6
        diameter = 2 * (3 * volume_um3 / (4 * np.pi))**(1/3)
        return cls(volume=volume, diameter=diameter, **kwargs)

    @property
    def surface_area(self) -> float:
        """Calculate surface area in µm²."""
        return 4 * np.pi * (self.diameter / 2)**2

    def to_dict(self) -> dict[str, Any]:
        """Serialize droplet to dictionary."""
        return {
            "droplet_id": self.droplet_id,
            "volume_pL": self.volume,
            "diameter_um": self.diameter,
            "contents": self.contents,
            "position": self.position,
            "velocity_um_s": self.velocity,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "detection": {
                "fluorescence": self.fluorescence,
                "absorbance": self.absorbance,
            },
        }

    def __repr__(self) -> str:
        return f"Droplet(d={self.diameter:.1f}µm, V={self.volume:.2f}pL)"


@dataclass
class DropletGeneratorConfig:
    """Configuration for droplet generator."""

    method: DropletGenerationMethod = DropletGenerationMethod.T_JUNCTION

    # Channel dimensions
    main_channel_width: float = 100.0  # µm
    inlet_channel_width: float = 50.0  # µm
    channel_depth: float = 50.0  # µm

    # Flow conditions
    continuous_flow_rate: float = 5.0  # µL/min
    dispersed_flow_rate: float = 1.0  # µL/min

    # Fluid properties
    continuous_viscosity: float = 50.0  # mPa·s (e.g., mineral oil)
    dispersed_viscosity: float = 1.0  # mPa·s (e.g., water)
    interfacial_tension: float = 0.005  # N/m

    @property
    def flow_rate_ratio(self) -> float:
        """Ratio of dispersed to continuous flow rate."""
        return self.dispersed_flow_rate / self.continuous_flow_rate

    @property
    def capillary_number(self) -> float:
        """Calculate Capillary number."""
        # Mean velocity in main channel
        area = self.main_channel_width * self.channel_depth * 1e-12  # m²
        Q = self.continuous_flow_rate * 1e-9 / 60  # m³/s
        v = Q / area

        mu = self.continuous_viscosity * 1e-3  # Pa·s
        return mu * v / self.interfacial_tension


class DropletGenerator:
    """
    Droplet generator for creating monodisperse droplets.

    Supports various generation methods including T-junction,
    flow-focusing, and co-flow geometries.
    """

    def __init__(
        self,
        config: Optional[DropletGeneratorConfig] = None,
        name: Optional[str] = None,
        generator_id: Optional[str] = None,
    ) -> None:
        """
        Initialize droplet generator.

        Args:
            config: Generator configuration
            name: Human-readable name
            generator_id: Unique identifier
        """
        self.config = config or DropletGeneratorConfig()
        self.name = name
        self.generator_id = generator_id or str(uuid4())

        self._droplet_count = 0
        self._droplets: list[Droplet] = []
        self._is_running = False

    @property
    def is_running(self) -> bool:
        """Check if generator is running."""
        return self._is_running

    @property
    def droplet_count(self) -> int:
        """Total droplets generated."""
        return self._droplet_count

    def estimate_droplet_size(self) -> float:
        """
        Estimate droplet diameter based on configuration.

        Returns:
            Estimated droplet diameter in µm
        """
        method = self.config.method
        w = self.config.main_channel_width
        q = self.config.flow_rate_ratio
        Ca = self.config.capillary_number

        if method == DropletGenerationMethod.T_JUNCTION:
            # Garstecki scaling: d/w ~ 1 + α*Q_d/Q_c
            alpha = 0.5
            d_over_w = 1 + alpha * q

        elif method == DropletGenerationMethod.FLOW_FOCUSING:
            # Flow focusing produces smaller droplets
            # d/w ~ (Q_d/Q_c)^(1/2)
            d_over_w = np.sqrt(q)

        elif method == DropletGenerationMethod.CO_FLOW:
            # Co-flow: depends more on capillary number
            d_over_w = 1 / (1 + Ca)

        else:
            d_over_w = 1.0

        return w * d_over_w

    def estimate_generation_frequency(self) -> float:
        """
        Estimate droplet generation frequency.

        Returns:
            Generation frequency in Hz
        """
        # Volume of one droplet
        d = self.estimate_droplet_size() * 1e-6  # meters
        V_drop = (4/3) * np.pi * (d/2)**3  # m³

        # Dispersed phase flow rate
        Q_d = self.config.dispersed_flow_rate * 1e-9 / 60  # m³/s

        # Frequency = Q_d / V_drop
        freq = Q_d / V_drop
        return freq

    def start(self) -> None:
        """Start droplet generation."""
        self._is_running = True

    def stop(self) -> None:
        """Stop droplet generation."""
        self._is_running = False

    def generate_droplet(self, contents: str = "") -> Droplet:
        """
        Generate a single droplet.

        Args:
            contents: Description of droplet contents

        Returns:
            Generated droplet
        """
        diameter = self.estimate_droplet_size()

        # Add some variability (coefficient of variation ~2-5%)
        cv = 0.03
        diameter *= np.random.normal(1, cv)

        droplet = Droplet.from_diameter(
            diameter=diameter,
            contents=contents,
        )

        self._droplets.append(droplet)
        self._droplet_count += 1

        return droplet

    def generate_batch(
        self,
        count: int,
        contents: str = "",
    ) -> list[Droplet]:
        """
        Generate a batch of droplets.

        Args:
            count: Number of droplets to generate
            contents: Contents description

        Returns:
            List of generated droplets
        """
        return [self.generate_droplet(contents) for _ in range(count)]

    def generate_for_duration(
        self,
        duration_seconds: float,
        contents: str = "",
    ) -> list[Droplet]:
        """
        Generate droplets for a given duration.

        Args:
            duration_seconds: Generation duration
            contents: Contents description

        Returns:
            List of generated droplets
        """
        freq = self.estimate_generation_frequency()
        count = int(freq * duration_seconds)
        return self.generate_batch(count, contents)

    def get_droplet_statistics(self) -> dict[str, float]:
        """
        Get statistics of generated droplets.

        Returns:
            Dictionary with size statistics
        """
        if not self._droplets:
            return {"mean_diameter": 0, "std_diameter": 0, "cv": 0}

        diameters = [d.diameter for d in self._droplets]
        mean_d = np.mean(diameters)
        std_d = np.std(diameters)

        return {
            "mean_diameter_um": float(mean_d),
            "std_diameter_um": float(std_d),
            "cv_percent": float(100 * std_d / mean_d) if mean_d > 0 else 0,
            "total_count": len(self._droplets),
        }

    def clear_droplets(self) -> None:
        """Clear generated droplets list."""
        self._droplets = []

    def to_dict(self) -> dict[str, Any]:
        """Serialize generator to dictionary."""
        return {
            "generator_id": self.generator_id,
            "name": self.name,
            "method": self.config.method.value,
            "is_running": self._is_running,
            "droplet_count": self._droplet_count,
            "estimated_droplet_size_um": self.estimate_droplet_size(),
            "estimated_frequency_hz": self.estimate_generation_frequency(),
            "config": {
                "main_channel_width_um": self.config.main_channel_width,
                "inlet_channel_width_um": self.config.inlet_channel_width,
                "continuous_flow_rate_uL_min": self.config.continuous_flow_rate,
                "dispersed_flow_rate_uL_min": self.config.dispersed_flow_rate,
            },
        }

    def __repr__(self) -> str:
        return (
            f"DropletGenerator(method={self.config.method.value}, "
            f"size≈{self.estimate_droplet_size():.1f}µm)"
        )


class DropletSorter:
    """
    Droplet sorter for selecting droplets based on detection signals.

    Typically uses dielectrophoresis (DEP) or acoustic sorting.
    """

    def __init__(
        self,
        threshold: float = 0.5,
        sorting_method: str = "fluorescence",
    ) -> None:
        """
        Initialize droplet sorter.

        Args:
            threshold: Sorting threshold
            sorting_method: Signal used for sorting
        """
        self.threshold = threshold
        self.sorting_method = sorting_method

        self._sorted_positive: list[Droplet] = []
        self._sorted_negative: list[Droplet] = []

    def sort(self, droplet: Droplet) -> bool:
        """
        Sort a droplet.

        Args:
            droplet: Droplet to sort

        Returns:
            True if sorted to positive collection
        """
        # Get signal based on sorting method
        if self.sorting_method == "fluorescence":
            signal = droplet.fluorescence or 0
        elif self.sorting_method == "absorbance":
            signal = droplet.absorbance or 0
        else:
            signal = 0

        # Sort based on threshold
        is_positive = signal > self.threshold

        droplet.status = DropletStatus.SORTED

        if is_positive:
            self._sorted_positive.append(droplet)
        else:
            self._sorted_negative.append(droplet)

        return is_positive

    @property
    def positive_count(self) -> int:
        """Number of positive droplets."""
        return len(self._sorted_positive)

    @property
    def negative_count(self) -> int:
        """Number of negative droplets."""
        return len(self._sorted_negative)

    @property
    def total_sorted(self) -> int:
        """Total droplets sorted."""
        return self.positive_count + self.negative_count

    @property
    def positive_rate(self) -> float:
        """Fraction of positive droplets."""
        if self.total_sorted == 0:
            return 0
        return self.positive_count / self.total_sorted
