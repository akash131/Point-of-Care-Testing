"""
Fluid Flow Simulation

Simulates fluid dynamics in microfluidic channels, including laminar flow,
pressure-driven flow, and mixing phenomena.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

import numpy as np

from poct.microfluidics.channels import ChannelNetwork, Channel


class FlowRegime(Enum):
    """Flow regime classification."""

    LAMINAR = "laminar"  # Re < 2300
    TRANSITIONAL = "transitional"  # 2300 < Re < 4000
    TURBULENT = "turbulent"  # Re > 4000


@dataclass
class FluidProperties:
    """
    Physical properties of the fluid.

    Default values are for water at 20°C.
    """

    viscosity: float = 1.0  # Dynamic viscosity (mPa·s)
    density: float = 1000.0  # Density (kg/m³)
    surface_tension: float = 0.072  # Surface tension (N/m)

    # For mixing simulations
    diffusion_coefficient: float = 1e-9  # m²/s (typical for small molecules)

    def kinematic_viscosity(self) -> float:
        """Calculate kinematic viscosity (m²/s)."""
        return (self.viscosity * 1e-3) / self.density


@dataclass
class FlowProfile:
    """
    Flow velocity profile in a channel.

    For laminar flow in rectangular channels, the velocity profile
    is parabolic across the channel cross-section.
    """

    channel_id: str
    mean_velocity: float  # m/s
    max_velocity: float  # m/s
    flow_rate: float  # µL/min
    reynolds_number: float
    flow_regime: FlowRegime
    pressure_drop: float  # Pa

    def velocity_at_position(self, y: float, z: float, width: float, depth: float) -> float:
        """
        Calculate velocity at position (y, z) in channel cross-section.

        Args:
            y: Position across width (-width/2 to width/2)
            z: Position across depth (-depth/2 to depth/2)
            width: Channel width
            depth: Channel depth

        Returns:
            Local velocity
        """
        if self.flow_regime != FlowRegime.LAMINAR:
            # Simplified - return mean velocity for non-laminar
            return self.mean_velocity

        # Normalized positions
        y_norm = y / (width / 2)
        z_norm = z / (depth / 2)

        # Parabolic profile (simplified)
        return self.max_velocity * (1 - y_norm**2) * (1 - z_norm**2)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "channel_id": self.channel_id,
            "mean_velocity_m_s": self.mean_velocity,
            "max_velocity_m_s": self.max_velocity,
            "flow_rate_uL_min": self.flow_rate,
            "reynolds_number": self.reynolds_number,
            "flow_regime": self.flow_regime.value,
            "pressure_drop_Pa": self.pressure_drop,
        }


@dataclass
class SimulationResult:
    """Results from flow simulation."""

    duration_seconds: float
    time_steps: np.ndarray
    flow_rates: dict[str, np.ndarray]
    pressures: dict[str, np.ndarray]
    concentrations: Optional[dict[str, np.ndarray]] = None
    temperature: Optional[np.ndarray] = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def num_time_steps(self) -> int:
        """Number of time steps."""
        return len(self.time_steps)

    def get_average_flow_rate(self, channel_id: str) -> float:
        """Get average flow rate for channel."""
        if channel_id in self.flow_rates:
            return float(np.mean(self.flow_rates[channel_id]))
        raise KeyError(f"Channel {channel_id} not found")


class FlowSimulator:
    """
    Simulator for microfluidic flow.

    Implements simplified Navier-Stokes for incompressible flow
    in microchannels with laminar flow assumption.
    """

    def __init__(
        self,
        network: ChannelNetwork,
        pumps: Optional[list] = None,
        valves: Optional[list] = None,
        fluid_properties: Optional[FluidProperties] = None,
    ) -> None:
        """
        Initialize flow simulator.

        Args:
            network: Channel network to simulate
            pumps: List of pumps driving flow
            valves: List of valves controlling flow
            fluid_properties: Fluid properties
        """
        self.network = network
        self.pumps = pumps or []
        self.valves = valves or []
        self.fluid = fluid_properties or FluidProperties()

    def calculate_flow_profile(self, channel: Channel, flow_rate: float) -> FlowProfile:
        """
        Calculate flow profile for a channel.

        Args:
            channel: Channel to analyze
            flow_rate: Flow rate in µL/min

        Returns:
            Flow profile
        """
        # Convert flow rate to m³/s
        Q = flow_rate * 1e-9 / 60

        # Cross-sectional area in m²
        A = channel.cross_sectional_area * 1e-12

        # Mean velocity
        v_mean = Q / A

        # Max velocity (for parabolic profile, v_max ≈ 2 * v_mean for circular)
        # For rectangular channels, depends on aspect ratio
        aspect = channel.aspect_ratio
        if aspect > 1:
            v_max = v_mean * 2 * (1 + aspect) / aspect
        else:
            v_max = v_mean * 2 * (1 + 1/aspect)

        # Reynolds number
        Re = channel.calculate_reynolds_number(
            flow_rate,
            self.fluid.density,
            self.fluid.viscosity,
        )

        # Flow regime
        if Re < 2300:
            regime = FlowRegime.LAMINAR
        elif Re < 4000:
            regime = FlowRegime.TRANSITIONAL
        else:
            regime = FlowRegime.TURBULENT

        # Pressure drop (Hagen-Poiseuille for rectangular)
        R = channel.calculate_resistance(self.fluid.viscosity)
        delta_P = R * Q

        return FlowProfile(
            channel_id=channel.channel_id,
            mean_velocity=v_mean,
            max_velocity=v_max,
            flow_rate=flow_rate,
            reynolds_number=Re,
            flow_regime=regime,
            pressure_drop=delta_P,
        )

    def run(
        self,
        duration: float,
        time_step: float = 0.1,
        include_mixing: bool = False,
    ) -> SimulationResult:
        """
        Run flow simulation.

        Args:
            duration: Simulation duration in seconds
            time_step: Time step in seconds
            include_mixing: Whether to simulate mixing/diffusion

        Returns:
            Simulation results
        """
        num_steps = int(duration / time_step)
        time_steps = np.linspace(0, duration, num_steps)

        # Initialize result arrays
        flow_rates: dict[str, np.ndarray] = {}
        pressures: dict[str, np.ndarray] = {}
        concentrations: Optional[dict[str, np.ndarray]] = None

        if include_mixing:
            concentrations = {}

        # Get total pump flow rate
        total_flow = sum(p.flow_rate for p in self.pumps if hasattr(p, 'flow_rate'))
        if total_flow == 0:
            total_flow = 10.0  # Default flow rate for simulation

        # Simulate each channel
        for channel in self.network._channels.values():
            # Calculate flow distribution (simplified - equal distribution)
            channel_flow = total_flow / len(self.network._channels)

            # Apply valve effects
            valve_factor = 1.0
            for valve in self.valves:
                if hasattr(valve, 'calculate_flow_coefficient'):
                    valve_factor *= valve.calculate_flow_coefficient()

            effective_flow = channel_flow * valve_factor

            # Generate time series with some dynamics
            # Simulate flow startup transient
            tau = 0.5  # Time constant for flow development
            transient = 1 - np.exp(-time_steps / tau)

            # Add small fluctuations
            noise = np.random.normal(0, 0.01, num_steps)

            flow_rates[channel.channel_id] = effective_flow * transient * (1 + noise)

            # Calculate pressure at each time step
            R = channel.calculate_resistance(self.fluid.viscosity)
            Q_m3_s = flow_rates[channel.channel_id] * 1e-9 / 60
            pressures[channel.channel_id] = R * Q_m3_s

            if include_mixing and concentrations is not None:
                # Simple diffusion model
                L = channel.length * 1e-6  # Convert to meters
                D = self.fluid.diffusion_coefficient

                # Peclet number
                v = effective_flow * 1e-9 / 60 / (channel.cross_sectional_area * 1e-12)
                Pe = v * L / D

                # Concentration profile (simplified 1D model)
                # Starts at 1, mixes toward 0.5
                mixing_rate = D / (L**2) if Pe < 100 else v / L
                concentrations[channel.channel_id] = 0.5 + 0.5 * np.exp(-mixing_rate * time_steps)

        return SimulationResult(
            duration_seconds=duration,
            time_steps=time_steps,
            flow_rates=flow_rates,
            pressures=pressures,
            concentrations=concentrations,
            metadata={
                "num_channels": len(self.network._channels),
                "fluid_viscosity": self.fluid.viscosity,
                "fluid_density": self.fluid.density,
                "total_pump_flow": total_flow,
            },
        )

    def calculate_residence_time(self, channel: Channel, flow_rate: float) -> float:
        """
        Calculate fluid residence time in channel.

        Args:
            channel: Channel
            flow_rate: Flow rate in µL/min

        Returns:
            Residence time in seconds
        """
        volume = channel.volume  # µL
        return (volume / flow_rate) * 60  # seconds

    def calculate_mixing_length(
        self,
        channel: Channel,
        flow_rate: float,
    ) -> float:
        """
        Estimate length required for complete mixing.

        For diffusion-based mixing in laminar flow.

        Args:
            channel: Channel
            flow_rate: Flow rate in µL/min

        Returns:
            Mixing length in micrometers
        """
        # Characteristic diffusion length (channel depth)
        h = channel.depth * 1e-6  # meters

        # Mean velocity
        Q = flow_rate * 1e-9 / 60
        A = channel.cross_sectional_area * 1e-12
        v = Q / A

        # Mixing length ≈ Pe * h, where Pe = v*h/D
        D = self.fluid.diffusion_coefficient
        Pe = v * h / D

        mixing_length_m = Pe * h
        return mixing_length_m * 1e6  # Convert to micrometers

    def calculate_pressure_driven_flow(
        self,
        pressure_inlet: float,
        pressure_outlet: float,
    ) -> dict[str, float]:
        """
        Calculate flow rates from pressure boundary conditions.

        Args:
            pressure_inlet: Inlet pressure in kPa
            pressure_outlet: Outlet pressure in kPa

        Returns:
            Dictionary of channel_id -> flow_rate (µL/min)
        """
        delta_P = (pressure_inlet - pressure_outlet) * 1000  # Convert to Pa

        flow_rates = {}
        for channel_id, channel in self.network._channels.items():
            R = channel.calculate_resistance(self.fluid.viscosity)
            Q = delta_P / R  # m³/s
            flow_rates[channel_id] = Q * 60 * 1e9  # Convert to µL/min

        return flow_rates


class DropletFlowSimulator:
    """
    Simulator for droplet-based microfluidics.

    Models two-phase flow for droplet generation and manipulation.
    """

    def __init__(
        self,
        continuous_phase: FluidProperties,
        dispersed_phase: FluidProperties,
    ) -> None:
        """
        Initialize droplet flow simulator.

        Args:
            continuous_phase: Properties of continuous phase (e.g., oil)
            dispersed_phase: Properties of dispersed phase (e.g., water)
        """
        self.continuous = continuous_phase
        self.dispersed = dispersed_phase

    @property
    def viscosity_ratio(self) -> float:
        """Ratio of dispersed to continuous phase viscosity."""
        return self.dispersed.viscosity / self.continuous.viscosity

    @property
    def interfacial_tension(self) -> float:
        """Estimate interfacial tension between phases."""
        # Simplified estimate
        return abs(self.continuous.surface_tension - self.dispersed.surface_tension)

    def calculate_capillary_number(
        self,
        velocity: float,
    ) -> float:
        """
        Calculate Capillary number.

        Ca = µ*v/γ, where γ is interfacial tension.

        Args:
            velocity: Flow velocity in m/s

        Returns:
            Capillary number
        """
        mu = self.continuous.viscosity * 1e-3  # Pa·s
        gamma = self.interfacial_tension
        return mu * velocity / gamma if gamma > 0 else 0

    def estimate_droplet_size(
        self,
        channel_width: float,
        flow_rate_ratio: float,
    ) -> float:
        """
        Estimate droplet diameter for T-junction generation.

        Args:
            channel_width: Channel width in micrometers
            flow_rate_ratio: Ratio of dispersed to continuous flow rate

        Returns:
            Estimated droplet diameter in micrometers
        """
        # Empirical correlation for T-junction
        # d/w ≈ 1 + α * Q_d/Q_c, where α depends on geometry
        alpha = 0.5  # Typical value
        d_over_w = 1 + alpha * flow_rate_ratio
        return channel_width * d_over_w

    def calculate_droplet_velocity(
        self,
        mean_velocity: float,
        channel_width: float,
        droplet_size: float,
    ) -> float:
        """
        Calculate droplet velocity relative to mean flow.

        Droplets move faster than mean flow due to lubrication film.

        Args:
            mean_velocity: Mean flow velocity in m/s
            channel_width: Channel width in micrometers
            droplet_size: Droplet diameter in micrometers

        Returns:
            Droplet velocity in m/s
        """
        # Size ratio
        lambda_d = droplet_size / channel_width

        # Bretherton-type correction
        velocity_factor = 1 + 0.5 * lambda_d**2

        return mean_velocity * velocity_factor
