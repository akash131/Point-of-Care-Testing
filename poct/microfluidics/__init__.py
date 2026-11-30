"""
Microfluidic Lab-on-Chip Module

Provides tools for designing, simulating, and controlling microfluidic devices.
"""

from poct.microfluidics.chip import MicrofluidicChip, ChipDesign
from poct.microfluidics.channels import Channel, ChannelNetwork, Junction
from poct.microfluidics.pumps import Pump, PumpType, PumpController
from poct.microfluidics.valves import Valve, ValveType, ValveController
from poct.microfluidics.sensors import Sensor, SensorType, SensorReading
from poct.microfluidics.flow import FlowSimulator, FlowProfile, FluidProperties
from poct.microfluidics.droplets import DropletGenerator, Droplet

__all__ = [
    "MicrofluidicChip",
    "ChipDesign",
    "Channel",
    "ChannelNetwork",
    "Junction",
    "Pump",
    "PumpType",
    "PumpController",
    "Valve",
    "ValveType",
    "ValveController",
    "Sensor",
    "SensorType",
    "SensorReading",
    "FlowSimulator",
    "FlowProfile",
    "FluidProperties",
    "DropletGenerator",
    "Droplet",
]

# Aether integration (2026-11-29): also export the names the package's own tests import.
from poct.microfluidics.channels import ChannelGeometry, ChannelType
from poct.microfluidics.valves import ValveMode
from poct.microfluidics.droplets import DropletGeneratorConfig
__all__ += ["ChannelGeometry", "ChannelType", "ValveMode", "DropletGeneratorConfig"]
