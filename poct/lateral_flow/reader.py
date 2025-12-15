"""
Lateral Flow Assay Reader

Provides interfaces for reading and capturing images from lateral flow test strips.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional, Union
from uuid import uuid4

import numpy as np

from poct.lateral_flow.assay import AssayType, AssayConfiguration, LateralFlowAssay, ASSAY_CONFIGS
from poct.lateral_flow.image_analysis import ImageAnalyzer
from poct.lateral_flow.interpretation import TestResult, ResultInterpreter


class ReaderType(Enum):
    """Types of lateral flow readers."""

    SMARTPHONE = "smartphone"  # Smartphone camera
    DEDICATED = "dedicated"  # Dedicated reader device
    FLATBED = "flatbed"  # Flatbed scanner
    REFLECTANCE = "reflectance"  # Reflectance reader


class IlluminationType(Enum):
    """Illumination types for reading."""

    AMBIENT = "ambient"
    LED_WHITE = "led_white"
    LED_UV = "led_uv"
    FLUORESCENT = "fluorescent"


@dataclass
class CaptureSettings:
    """Settings for image capture."""

    exposure_ms: float = 50.0  # Exposure time in milliseconds
    gain: float = 1.0  # Sensor gain
    white_balance: tuple[float, float, float] = (1.0, 1.0, 1.0)  # RGB balance
    resolution_dpi: int = 300  # Resolution
    illumination: IlluminationType = IlluminationType.LED_WHITE
    auto_exposure: bool = True
    auto_focus: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "exposure_ms": self.exposure_ms,
            "gain": self.gain,
            "white_balance": self.white_balance,
            "resolution_dpi": self.resolution_dpi,
            "illumination": self.illumination.value,
            "auto_exposure": self.auto_exposure,
            "auto_focus": self.auto_focus,
        }


@dataclass
class ReaderDevice:
    """
    Configuration for a lateral flow reader device.

    Attributes:
        reader_type: Type of reader
        device_id: Unique device identifier
        name: Human-readable name
        serial_number: Device serial number
    """

    reader_type: ReaderType = ReaderType.SMARTPHONE
    device_id: str = field(default_factory=lambda: str(uuid4()))
    name: Optional[str] = None
    serial_number: Optional[str] = None

    # Capabilities
    supports_fluorescence: bool = False
    max_resolution_dpi: int = 600
    min_exposure_ms: float = 1.0
    max_exposure_ms: float = 1000.0

    # Calibration
    is_calibrated: bool = False
    last_calibration: Optional[datetime] = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "device_id": self.device_id,
            "reader_type": self.reader_type.value,
            "name": self.name,
            "serial_number": self.serial_number,
            "capabilities": {
                "supports_fluorescence": self.supports_fluorescence,
                "max_resolution_dpi": self.max_resolution_dpi,
            },
            "is_calibrated": self.is_calibrated,
        }


class LateralFlowReader:
    """
    Reader for lateral flow assay test strips.

    Provides image capture, analysis, and result interpretation
    for lateral flow immunoassays.

    Example:
        >>> reader = LateralFlowReader(assay_type=AssayType.COVID_ANTIGEN)
        >>> result = reader.analyze("test_strip_image.jpg")
        >>> print(f"Result: {result.interpretation}")
    """

    def __init__(
        self,
        assay_type: Optional[AssayType] = None,
        config: Optional[AssayConfiguration] = None,
        device: Optional[ReaderDevice] = None,
    ) -> None:
        """
        Initialize lateral flow reader.

        Args:
            assay_type: Type of assay to read
            config: Custom assay configuration (overrides assay_type)
            device: Reader device configuration
        """
        if config:
            self.config = config
        elif assay_type and assay_type in ASSAY_CONFIGS:
            self.config = ASSAY_CONFIGS[assay_type]
        elif assay_type:
            self.config = AssayConfiguration(
                assay_type=assay_type,
                name=assay_type.value,
                sample_type=config.sample_type if config else None,
            )
        else:
            raise ValueError("Must provide assay_type or config")

        self.device = device or ReaderDevice()
        self.capture_settings = CaptureSettings()

        self._analyzer = ImageAnalyzer(self.config)
        self._interpreter = ResultInterpreter(self.config)

        self._read_count = 0
        self._last_result: Optional[TestResult] = None

    @property
    def assay_type(self) -> AssayType:
        """Get the assay type."""
        return self.config.assay_type

    def set_capture_settings(self, settings: CaptureSettings) -> None:
        """
        Set capture settings.

        Args:
            settings: New capture settings
        """
        self.capture_settings = settings

    def capture_image(self) -> np.ndarray:
        """
        Capture an image of the test strip.

        In a real implementation, this would interface with the camera/scanner.
        Here we simulate by generating a test image.

        Returns:
            Captured image as numpy array (RGB)
        """
        # Simulate image capture (300 DPI, strip is 60mm x 5mm)
        width_pixels = int(self.config.strip_length_mm * self.capture_settings.resolution_dpi / 25.4)
        height_pixels = int(self.config.strip_width_mm * self.capture_settings.resolution_dpi / 25.4)

        # Create white background (test strip nitrocellulose)
        image = np.ones((height_pixels, width_pixels, 3), dtype=np.uint8) * 245

        return image

    def analyze(
        self,
        image: Union[str, Path, np.ndarray],
        return_details: bool = False,
    ) -> TestResult:
        """
        Analyze a test strip image and interpret the result.

        Args:
            image: Image path or numpy array
            return_details: Whether to include detailed analysis data

        Returns:
            Test result with interpretation
        """
        # Load image if path provided
        if isinstance(image, (str, Path)):
            image_array = self._load_image(image)
        else:
            image_array = image

        # Analyze image
        analysis = self._analyzer.analyze(image_array)

        # Interpret results
        result = self._interpreter.interpret(analysis)

        self._read_count += 1
        self._last_result = result

        if return_details:
            result.analysis_details = analysis

        return result

    def _load_image(self, path: Union[str, Path]) -> np.ndarray:
        """
        Load image from file.

        Args:
            path: Path to image file

        Returns:
            Image as numpy array
        """
        # In real implementation, use OpenCV or PIL
        # Here we simulate
        path = Path(path)

        if not path.exists():
            # Return simulated test image for demo
            return self._generate_test_image()

        # Placeholder for actual image loading
        try:
            from PIL import Image
            img = Image.open(path)
            return np.array(img)
        except ImportError:
            return self._generate_test_image()

    def _generate_test_image(self, positive: bool = False) -> np.ndarray:
        """
        Generate a simulated test strip image.

        Args:
            positive: Whether to generate a positive result

        Returns:
            Simulated image
        """
        width = int(self.config.strip_length_mm * 12)  # ~300 DPI
        height = int(self.config.strip_width_mm * 12)

        # White background
        image = np.ones((height, width, 3), dtype=np.uint8) * 245

        # Add control line (always present for valid test)
        control_pos = int(self.config.test_lines[-1].position_mm * 12)
        if control_pos < width:
            image[:, control_pos-3:control_pos+3, :] = [150, 50, 50]  # Red line

        # Add test line if positive
        if positive:
            test_pos = int(self.config.test_lines[0].position_mm * 12)
            if test_pos < width:
                image[:, test_pos-3:test_pos+3, :] = [150, 50, 50]

        return image

    def batch_analyze(
        self,
        images: list[Union[str, Path, np.ndarray]],
    ) -> list[TestResult]:
        """
        Analyze multiple test strips.

        Args:
            images: List of images to analyze

        Returns:
            List of test results
        """
        return [self.analyze(img) for img in images]

    def calibrate(
        self,
        reference_image: Optional[np.ndarray] = None,
    ) -> dict[str, Any]:
        """
        Calibrate the reader using a reference strip.

        Args:
            reference_image: Reference calibration strip image

        Returns:
            Calibration results
        """
        if reference_image is None:
            reference_image = self._generate_calibration_image()

        # Perform calibration analysis
        calibration = self._analyzer.calibrate(reference_image)

        self.device.is_calibrated = True
        self.device.last_calibration = datetime.now()

        return calibration

    def _generate_calibration_image(self) -> np.ndarray:
        """Generate a reference calibration image."""
        width = int(self.config.strip_length_mm * 12)
        height = int(self.config.strip_width_mm * 12)

        # Create grayscale gradient
        image = np.zeros((height, width, 3), dtype=np.uint8)
        for i in range(width):
            value = int(255 * i / width)
            image[:, i, :] = value

        return image

    def get_status(self) -> dict[str, Any]:
        """Get reader status."""
        return {
            "assay_type": self.config.assay_type.value,
            "device": self.device.to_dict(),
            "capture_settings": self.capture_settings.to_dict(),
            "read_count": self._read_count,
            "last_result": self._last_result.to_dict() if self._last_result else None,
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize reader to dictionary."""
        return {
            "config": self.config.to_dict(),
            "device": self.device.to_dict(),
            "capture_settings": self.capture_settings.to_dict(),
        }

    def __repr__(self) -> str:
        return (
            f"LateralFlowReader(assay={self.config.assay_type.value}, "
            f"device={self.device.reader_type.value})"
        )


class MultiplexReader(LateralFlowReader):
    """
    Reader supporting multiple assay types.

    Can automatically detect and switch between different assay configurations.
    """

    def __init__(
        self,
        supported_assays: Optional[list[AssayType]] = None,
        device: Optional[ReaderDevice] = None,
    ) -> None:
        """
        Initialize multiplex reader.

        Args:
            supported_assays: List of supported assay types
            device: Reader device configuration
        """
        # Initialize with first supported assay
        self.supported_assays = supported_assays or [
            AssayType.COVID_ANTIGEN,
            AssayType.PREGNANCY_HCG,
            AssayType.INFLUENZA_AB,
        ]

        super().__init__(
            assay_type=self.supported_assays[0],
            device=device,
        )

        # Cache configurations
        self._configs: dict[AssayType, AssayConfiguration] = {
            at: ASSAY_CONFIGS.get(at, AssayConfiguration(
                assay_type=at,
                name=at.value,
                sample_type=ASSAY_CONFIGS[AssayType.COVID_ANTIGEN].sample_type,
            ))
            for at in self.supported_assays
        }

    def set_assay_type(self, assay_type: AssayType) -> None:
        """
        Switch to a different assay type.

        Args:
            assay_type: New assay type
        """
        if assay_type not in self.supported_assays:
            raise ValueError(f"Assay type {assay_type} not supported")

        self.config = self._configs[assay_type]
        self._analyzer = ImageAnalyzer(self.config)
        self._interpreter = ResultInterpreter(self.config)

    def detect_assay_type(self, image: np.ndarray) -> AssayType:
        """
        Attempt to detect the assay type from image.

        Args:
            image: Test strip image

        Returns:
            Detected assay type
        """
        # In real implementation, would use barcode/QR code or
        # visual features to identify the test type
        return self.supported_assays[0]
