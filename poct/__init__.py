"""
Point-of-Care Testing (POCT) Platform

A comprehensive software platform for point-of-care medical testing devices.
"""

__version__ = "1.0.0"
__author__ = "POCT Development Team"

from poct.microfluidics import MicrofluidicChip, Channel, Pump, Valve
from poct.lateral_flow import LateralFlowReader, AssayType, TestResult
from poct.blood_analyzer import PortableAnalyzer, TestPanel

__all__ = [
    "MicrofluidicChip",
    "Channel",
    "Pump",
    "Valve",
    "LateralFlowReader",
    "AssayType",
    "TestResult",
    "PortableAnalyzer",
    "TestPanel",
]
