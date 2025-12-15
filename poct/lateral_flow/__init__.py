"""
Lateral Flow Assay Module

Provides tools for reading, analyzing, and interpreting lateral flow
immunoassays (rapid diagnostic tests).
"""

from poct.lateral_flow.assay import (
    AssayType,
    AssayConfiguration,
    TestLineConfig,
    LateralFlowAssay,
)
from poct.lateral_flow.reader import (
    LateralFlowReader,
    ReaderDevice,
    CaptureSettings,
)
from poct.lateral_flow.image_analysis import (
    ImageAnalyzer,
    LineDetector,
    IntensityProfile,
)
from poct.lateral_flow.interpretation import (
    TestResult,
    ResultInterpreter,
    QualitativeResult,
    QuantitativeResult,
)

__all__ = [
    "AssayType",
    "AssayConfiguration",
    "TestLineConfig",
    "LateralFlowAssay",
    "LateralFlowReader",
    "ReaderDevice",
    "CaptureSettings",
    "ImageAnalyzer",
    "LineDetector",
    "IntensityProfile",
    "TestResult",
    "ResultInterpreter",
    "QualitativeResult",
    "QuantitativeResult",
]
