"""
Lateral Flow Image Analysis

Provides image processing and analysis for lateral flow test strips,
including line detection, intensity measurement, and quality assessment.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

import numpy as np

from poct.lateral_flow.assay import AssayConfiguration, TestLineConfig


class ColorChannel(Enum):
    """Color channels for analysis."""

    RED = "red"
    GREEN = "green"
    BLUE = "blue"
    GRAYSCALE = "grayscale"
    HUE = "hue"
    SATURATION = "saturation"
    VALUE = "value"


@dataclass
class IntensityProfile:
    """
    Intensity profile along the test strip.

    Represents the signal intensity as a function of position
    along the strip's flow direction.
    """

    positions_mm: np.ndarray
    intensities: np.ndarray
    channel: ColorChannel = ColorChannel.RED
    background_level: float = 0.0
    noise_level: float = 0.0

    @property
    def peak_intensity(self) -> float:
        """Get maximum intensity."""
        return float(np.max(self.intensities))

    @property
    def mean_intensity(self) -> float:
        """Get mean intensity."""
        return float(np.mean(self.intensities))

    def get_intensity_at(self, position_mm: float) -> float:
        """
        Get intensity at a specific position.

        Args:
            position_mm: Position in millimeters

        Returns:
            Interpolated intensity
        """
        return float(np.interp(position_mm, self.positions_mm, self.intensities))

    def find_peaks(
        self,
        min_height: float = 0.1,
        min_distance_mm: float = 3.0,
    ) -> list[tuple[float, float]]:
        """
        Find peaks in the intensity profile.

        Args:
            min_height: Minimum peak height
            min_distance_mm: Minimum distance between peaks

        Returns:
            List of (position, intensity) tuples
        """
        peaks = []
        positions = self.positions_mm
        intensities = self.intensities

        # Simple peak finding
        min_distance_idx = max(1, int(min_distance_mm / (positions[1] - positions[0])))

        for i in range(min_distance_idx, len(intensities) - min_distance_idx):
            if intensities[i] > min_height:
                # Check if local maximum
                if (intensities[i] > intensities[i - 1] and
                    intensities[i] > intensities[i + 1]):
                    # Check minimum distance from other peaks
                    if not peaks or (positions[i] - peaks[-1][0]) >= min_distance_mm:
                        peaks.append((positions[i], intensities[i]))

        return peaks

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "channel": self.channel.value,
            "peak_intensity": self.peak_intensity,
            "mean_intensity": self.mean_intensity,
            "background_level": self.background_level,
            "noise_level": self.noise_level,
            "num_points": len(self.positions_mm),
        }


@dataclass
class LineDetection:
    """Detection result for a single line on the test strip."""

    line_config: TestLineConfig
    detected: bool
    position_mm: float
    intensity: float
    width_mm: float
    peak_to_background: float
    confidence: float

    @property
    def is_valid(self) -> bool:
        """Check if detection is valid (above cutoff)."""
        return self.intensity >= self.line_config.cutoff_intensity

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "name": self.line_config.name,
            "detected": self.detected,
            "position_mm": self.position_mm,
            "intensity": self.intensity,
            "width_mm": self.width_mm,
            "peak_to_background": self.peak_to_background,
            "confidence": self.confidence,
            "is_control": self.line_config.is_control,
        }


@dataclass
class ImageQuality:
    """Assessment of image quality."""

    is_acceptable: bool
    score: float  # 0-1
    issues: list[str] = field(default_factory=list)

    # Quality metrics
    brightness: float = 0.0
    contrast: float = 0.0
    sharpness: float = 0.0
    uniformity: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "is_acceptable": self.is_acceptable,
            "score": self.score,
            "issues": self.issues,
            "metrics": {
                "brightness": self.brightness,
                "contrast": self.contrast,
                "sharpness": self.sharpness,
                "uniformity": self.uniformity,
            },
        }


@dataclass
class AnalysisResult:
    """Complete analysis result for a test strip."""

    intensity_profile: IntensityProfile
    line_detections: list[LineDetection]
    image_quality: ImageQuality
    background_intensity: float
    test_zone_valid: bool

    @property
    def control_line_detected(self) -> bool:
        """Check if control line was detected."""
        for detection in self.line_detections:
            if detection.line_config.is_control and detection.detected:
                return True
        return False

    @property
    def test_lines_detected(self) -> list[LineDetection]:
        """Get detected test lines (non-control)."""
        return [
            d for d in self.line_detections
            if not d.line_config.is_control and d.detected
        ]

    def get_line_intensity(self, line_name: str) -> Optional[float]:
        """Get intensity for a specific line."""
        for detection in self.line_detections:
            if detection.line_config.name == line_name:
                return detection.intensity
        return None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "intensity_profile": self.intensity_profile.to_dict(),
            "line_detections": [d.to_dict() for d in self.line_detections],
            "image_quality": self.image_quality.to_dict(),
            "background_intensity": self.background_intensity,
            "test_zone_valid": self.test_zone_valid,
            "control_line_detected": self.control_line_detected,
        }


class LineDetector:
    """
    Detector for test lines on lateral flow strips.

    Uses image processing to locate and measure test and control lines.
    """

    def __init__(
        self,
        config: AssayConfiguration,
        search_width_mm: float = 5.0,
    ) -> None:
        """
        Initialize line detector.

        Args:
            config: Assay configuration
            search_width_mm: Width of search region around expected position
        """
        self.config = config
        self.search_width_mm = search_width_mm

    def detect_lines(
        self,
        intensity_profile: IntensityProfile,
    ) -> list[LineDetection]:
        """
        Detect all configured lines in the intensity profile.

        Args:
            intensity_profile: Intensity profile from image analysis

        Returns:
            List of line detections
        """
        detections = []

        for line_config in self.config.test_lines:
            detection = self._detect_single_line(intensity_profile, line_config)
            detections.append(detection)

        return detections

    def _detect_single_line(
        self,
        profile: IntensityProfile,
        line_config: TestLineConfig,
    ) -> LineDetection:
        """
        Detect a single line.

        Args:
            profile: Intensity profile
            line_config: Expected line configuration

        Returns:
            Line detection result
        """
        expected_pos = line_config.position_mm
        search_start = expected_pos - self.search_width_mm / 2
        search_end = expected_pos + self.search_width_mm / 2

        # Find region of interest
        mask = (profile.positions_mm >= search_start) & (profile.positions_mm <= search_end)

        if not np.any(mask):
            return LineDetection(
                line_config=line_config,
                detected=False,
                position_mm=expected_pos,
                intensity=0.0,
                width_mm=0.0,
                peak_to_background=0.0,
                confidence=0.0,
            )

        roi_positions = profile.positions_mm[mask]
        roi_intensities = profile.intensities[mask]

        # Find peak in region
        peak_idx = np.argmax(roi_intensities)
        peak_intensity = roi_intensities[peak_idx]
        peak_position = roi_positions[peak_idx]

        # Calculate background (edges of search region)
        background = (roi_intensities[0] + roi_intensities[-1]) / 2

        # Peak to background ratio
        peak_to_bg = (peak_intensity - background) / max(background, 0.01)

        # Estimate line width (FWHM)
        half_max = (peak_intensity + background) / 2
        above_half = roi_intensities >= half_max
        width_mm = np.sum(above_half) * (roi_positions[1] - roi_positions[0]) if len(roi_positions) > 1 else 0

        # Determine if detected
        detected = peak_intensity >= line_config.cutoff_intensity and peak_to_bg > 0.5

        # Calculate confidence
        position_error = abs(peak_position - expected_pos) / self.search_width_mm
        intensity_confidence = min(1.0, peak_intensity / line_config.cutoff_intensity)
        confidence = intensity_confidence * (1 - position_error) if detected else 0.0

        return LineDetection(
            line_config=line_config,
            detected=detected,
            position_mm=peak_position,
            intensity=peak_intensity,
            width_mm=width_mm,
            peak_to_background=peak_to_bg,
            confidence=confidence,
        )


class ImageAnalyzer:
    """
    Analyzer for lateral flow test strip images.

    Performs image processing, quality assessment, and line detection.
    """

    def __init__(
        self,
        config: AssayConfiguration,
        channel: ColorChannel = ColorChannel.RED,
    ) -> None:
        """
        Initialize image analyzer.

        Args:
            config: Assay configuration
            channel: Color channel to analyze
        """
        self.config = config
        self.channel = channel
        self._line_detector = LineDetector(config)

        # Calibration parameters
        self._background_correction: Optional[np.ndarray] = None
        self._intensity_scale: float = 1.0

    def analyze(self, image: np.ndarray) -> AnalysisResult:
        """
        Perform complete analysis of a test strip image.

        Args:
            image: RGB image array

        Returns:
            Analysis results
        """
        # Assess image quality
        quality = self._assess_quality(image)

        # Extract intensity profile
        profile = self._extract_profile(image)

        # Detect lines
        detections = self._line_detector.detect_lines(profile)

        # Calculate background
        background = self._calculate_background(profile)

        # Determine if test zone is valid
        test_zone_valid = self._validate_test_zone(image, profile)

        return AnalysisResult(
            intensity_profile=profile,
            line_detections=detections,
            image_quality=quality,
            background_intensity=background,
            test_zone_valid=test_zone_valid,
        )

    def _assess_quality(self, image: np.ndarray) -> ImageQuality:
        """
        Assess image quality.

        Args:
            image: Image to assess

        Returns:
            Quality assessment
        """
        issues = []

        # Calculate metrics
        if len(image.shape) == 3:
            gray = np.mean(image, axis=2)
        else:
            gray = image

        brightness = np.mean(gray) / 255.0
        contrast = np.std(gray) / 255.0

        # Simple sharpness estimate (variance of Laplacian)
        # Simplified without OpenCV
        dx = np.diff(gray, axis=1)
        dy = np.diff(gray, axis=0)
        sharpness = (np.var(dx) + np.var(dy)) / 2 / 255.0**2

        # Uniformity (inverse of variation across strip)
        row_means = np.mean(gray, axis=1)
        uniformity = 1.0 - np.std(row_means) / max(np.mean(row_means), 1)

        # Check for issues
        if brightness < 0.2:
            issues.append("Image too dark")
        elif brightness > 0.9:
            issues.append("Image too bright / overexposed")

        if contrast < 0.05:
            issues.append("Low contrast")

        if sharpness < 0.001:
            issues.append("Image may be blurry")

        if uniformity < 0.7:
            issues.append("Uneven illumination")

        # Overall score
        score = (
            min(1.0, brightness / 0.5) * 0.25 +
            min(1.0, contrast / 0.1) * 0.25 +
            min(1.0, sharpness / 0.01) * 0.25 +
            uniformity * 0.25
        )

        is_acceptable = len(issues) == 0 and score > 0.5

        return ImageQuality(
            is_acceptable=is_acceptable,
            score=score,
            issues=issues,
            brightness=brightness,
            contrast=contrast,
            sharpness=sharpness,
            uniformity=uniformity,
        )

    def _extract_profile(self, image: np.ndarray) -> IntensityProfile:
        """
        Extract intensity profile along the strip.

        Args:
            image: Image array

        Returns:
            Intensity profile
        """
        # Get appropriate channel
        if len(image.shape) == 3:
            if self.channel == ColorChannel.RED:
                channel_data = image[:, :, 0]
            elif self.channel == ColorChannel.GREEN:
                channel_data = image[:, :, 1]
            elif self.channel == ColorChannel.BLUE:
                channel_data = image[:, :, 2]
            else:
                channel_data = np.mean(image, axis=2)
        else:
            channel_data = image

        # Average across strip width (rows)
        profile_raw = np.mean(channel_data, axis=0)

        # Normalize to 0-1
        profile_norm = profile_raw / 255.0

        # Invert (dark lines = high signal)
        profile_inverted = 1.0 - profile_norm

        # Create position array (assume 300 DPI)
        dpi = 300
        mm_per_pixel = 25.4 / dpi
        positions = np.arange(len(profile_inverted)) * mm_per_pixel

        # Calculate background and noise
        background = np.percentile(profile_inverted, 10)
        noise = np.std(profile_inverted[profile_inverted < np.percentile(profile_inverted, 25)])

        # Subtract background
        profile_corrected = profile_inverted - background

        return IntensityProfile(
            positions_mm=positions,
            intensities=profile_corrected,
            channel=self.channel,
            background_level=background,
            noise_level=noise,
        )

    def _calculate_background(self, profile: IntensityProfile) -> float:
        """Calculate background intensity level."""
        return profile.background_level

    def _validate_test_zone(
        self,
        image: np.ndarray,
        profile: IntensityProfile,
    ) -> bool:
        """
        Validate that the test zone is properly visible.

        Args:
            image: Image array
            profile: Intensity profile

        Returns:
            True if test zone is valid
        """
        # Check that we have data in the expected test zone region
        test_start = self.config.test_zone_start_mm
        test_end = self.config.test_zone_end_mm

        mask = (profile.positions_mm >= test_start) & (profile.positions_mm <= test_end)

        if not np.any(mask):
            return False

        # Check that there's sufficient signal variation in test zone
        test_zone_data = profile.intensities[mask]
        variation = np.std(test_zone_data)

        return variation > 0.01  # Minimum expected variation

    def calibrate(self, reference_image: np.ndarray) -> dict[str, Any]:
        """
        Calibrate analyzer using reference image.

        Args:
            reference_image: Reference calibration image

        Returns:
            Calibration results
        """
        # Extract profile from reference
        profile = self._extract_profile(reference_image)

        # Calculate correction factors
        self._background_correction = np.ones_like(profile.intensities) * profile.background_level
        self._intensity_scale = 1.0 / max(profile.peak_intensity, 0.1)

        return {
            "background_correction": float(profile.background_level),
            "intensity_scale": self._intensity_scale,
            "calibration_successful": True,
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize analyzer to dictionary."""
        return {
            "assay_type": self.config.assay_type.value,
            "analysis_channel": self.channel.value,
            "is_calibrated": self._background_correction is not None,
        }
