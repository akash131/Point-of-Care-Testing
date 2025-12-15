"""
Portable Blood Analyzer Interface

Main interface for portable blood analysis devices supporting
hematology, chemistry, and coagulation testing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from poct.blood_analyzer.panels import TestPanel, PanelResult


class AnalyzerStatus(Enum):
    """Operational status of the analyzer."""

    READY = "ready"
    RUNNING = "running"
    CALIBRATING = "calibrating"
    WARMING_UP = "warming_up"
    ERROR = "error"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"


class AnalyzerError(Enum):
    """Types of analyzer errors."""

    NONE = "none"
    SAMPLE_ERROR = "sample_error"
    REAGENT_ERROR = "reagent_error"
    MECHANICAL_ERROR = "mechanical_error"
    CALIBRATION_ERROR = "calibration_error"
    TEMPERATURE_ERROR = "temperature_error"
    COMMUNICATION_ERROR = "communication_error"


@dataclass
class AnalyzerCapabilities:
    """Capabilities of a blood analyzer device."""

    # Test panels supported
    supports_cbc: bool = True
    supports_differential: bool = True
    supports_bmp: bool = True
    supports_cmp: bool = False
    supports_lipid_panel: bool = False
    supports_coagulation: bool = True
    supports_hba1c: bool = False
    supports_cardiac: bool = False

    # Sample requirements
    min_sample_volume_ul: float = 20.0
    max_sample_volume_ul: float = 200.0
    supported_sample_types: list[str] = field(
        default_factory=lambda: ["whole_blood", "plasma", "serum"]
    )

    # Performance
    throughput_tests_per_hour: int = 30
    cbc_time_seconds: int = 60
    chemistry_time_seconds: int = 120

    # Storage
    onboard_sample_capacity: int = 10
    reagent_cartridge_tests: int = 100

    def supports_panel(self, panel: TestPanel) -> bool:
        """Check if analyzer supports a test panel."""
        support_map = {
            TestPanel.CBC: self.supports_cbc,
            TestPanel.CBC_DIFF: self.supports_cbc and self.supports_differential,
            TestPanel.BMP: self.supports_bmp,
            TestPanel.CMP: self.supports_cmp,
            TestPanel.LIPID: self.supports_lipid_panel,
            TestPanel.PT_INR: self.supports_coagulation,
            TestPanel.APTT: self.supports_coagulation,
            TestPanel.HBA1C: self.supports_hba1c,
            TestPanel.CARDIAC: self.supports_cardiac,
        }
        return support_map.get(panel, False)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "panels": {
                "cbc": self.supports_cbc,
                "differential": self.supports_differential,
                "bmp": self.supports_bmp,
                "cmp": self.supports_cmp,
                "lipid_panel": self.supports_lipid_panel,
                "coagulation": self.supports_coagulation,
                "hba1c": self.supports_hba1c,
                "cardiac": self.supports_cardiac,
            },
            "sample": {
                "min_volume_ul": self.min_sample_volume_ul,
                "max_volume_ul": self.max_sample_volume_ul,
                "supported_types": self.supported_sample_types,
            },
            "performance": {
                "throughput_per_hour": self.throughput_tests_per_hour,
                "cbc_time_seconds": self.cbc_time_seconds,
                "chemistry_time_seconds": self.chemistry_time_seconds,
            },
        }


@dataclass
class ReagentStatus:
    """Status of reagent cartridge/consumables."""

    cartridge_id: str
    reagent_type: str
    tests_remaining: int
    expiration_date: datetime
    lot_number: str
    is_valid: bool = True

    @property
    def is_expired(self) -> bool:
        """Check if reagent is expired."""
        return datetime.now() > self.expiration_date

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "cartridge_id": self.cartridge_id,
            "reagent_type": self.reagent_type,
            "tests_remaining": self.tests_remaining,
            "expiration_date": self.expiration_date.isoformat(),
            "lot_number": self.lot_number,
            "is_valid": self.is_valid,
            "is_expired": self.is_expired,
        }


@dataclass
class QCResult:
    """Quality control result."""

    qc_level: str  # "low", "normal", "high"
    test_name: str
    expected_value: float
    measured_value: float
    acceptable_range: tuple[float, float]
    passed: bool
    timestamp: datetime = field(default_factory=datetime.now)

    @property
    def deviation_percent(self) -> float:
        """Calculate percent deviation from expected."""
        if self.expected_value == 0:
            return 0.0
        return abs(self.measured_value - self.expected_value) / self.expected_value * 100

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "qc_level": self.qc_level,
            "test_name": self.test_name,
            "expected_value": self.expected_value,
            "measured_value": self.measured_value,
            "acceptable_range": self.acceptable_range,
            "passed": self.passed,
            "deviation_percent": self.deviation_percent,
            "timestamp": self.timestamp.isoformat(),
        }


class PortableAnalyzer:
    """
    Main interface for portable blood analyzers.

    Provides unified access to hematology, chemistry, and coagulation
    testing capabilities of point-of-care blood analyzers.

    Example:
        >>> analyzer = PortableAnalyzer(device_id="PA-001")
        >>> result = analyzer.run_test(TestPanel.CBC)
        >>> print(f"WBC: {result.wbc} x10^9/L")
    """

    def __init__(
        self,
        device_id: Optional[str] = None,
        name: Optional[str] = None,
        capabilities: Optional[AnalyzerCapabilities] = None,
    ) -> None:
        """
        Initialize portable analyzer.

        Args:
            device_id: Unique device identifier
            name: Human-readable name
            capabilities: Device capabilities
        """
        self.device_id = device_id or str(uuid4())
        self.name = name or f"Analyzer-{self.device_id[:8]}"
        self.capabilities = capabilities or AnalyzerCapabilities()

        self._status = AnalyzerStatus.READY
        self._error = AnalyzerError.NONE
        self._temperature_c = 37.0

        # Test tracking
        self._test_count = 0
        self._last_test: Optional[datetime] = None
        self._test_history: list[PanelResult] = []

        # QC tracking
        self._qc_results: list[QCResult] = []
        self._last_qc: Optional[datetime] = None

        # Reagent tracking
        self._reagents: dict[str, ReagentStatus] = {}

        # Calibration
        self._is_calibrated = False
        self._last_calibration: Optional[datetime] = None

    @property
    def status(self) -> AnalyzerStatus:
        """Get current analyzer status."""
        return self._status

    @property
    def is_ready(self) -> bool:
        """Check if analyzer is ready for testing."""
        return self._status == AnalyzerStatus.READY

    @property
    def error(self) -> AnalyzerError:
        """Get current error state."""
        return self._error

    @property
    def test_count(self) -> int:
        """Get total test count."""
        return self._test_count

    def run_test(
        self,
        panel: TestPanel,
        sample_id: Optional[str] = None,
        patient_id: Optional[str] = None,
    ) -> PanelResult:
        """
        Run a test panel.

        Args:
            panel: Test panel to run
            sample_id: Optional sample identifier
            patient_id: Optional patient identifier

        Returns:
            Panel result with test values
        """
        if not self.is_ready:
            raise RuntimeError(f"Analyzer not ready. Status: {self._status.value}")

        if not self.capabilities.supports_panel(panel):
            raise ValueError(f"Analyzer does not support {panel.value}")

        self._status = AnalyzerStatus.RUNNING

        try:
            # Simulate test execution
            if panel in [TestPanel.CBC, TestPanel.CBC_DIFF]:
                from poct.blood_analyzer.hematology import HematologyAnalyzer
                analyzer = HematologyAnalyzer()
                result = analyzer.run_cbc(include_differential=(panel == TestPanel.CBC_DIFF))

            elif panel in [TestPanel.BMP, TestPanel.CMP]:
                from poct.blood_analyzer.chemistry import ChemistryAnalyzer
                analyzer = ChemistryAnalyzer()
                if panel == TestPanel.BMP:
                    result = analyzer.run_bmp()
                else:
                    result = analyzer.run_cmp()

            elif panel == TestPanel.LIPID:
                from poct.blood_analyzer.chemistry import ChemistryAnalyzer
                analyzer = ChemistryAnalyzer()
                result = analyzer.run_lipid_panel()

            elif panel in [TestPanel.PT_INR, TestPanel.APTT]:
                from poct.blood_analyzer.coagulation import CoagulationAnalyzer
                analyzer = CoagulationAnalyzer()
                if panel == TestPanel.PT_INR:
                    result = analyzer.run_pt_inr()
                else:
                    result = analyzer.run_aptt()

            else:
                raise ValueError(f"Panel {panel.value} not implemented")

            # Update result metadata
            result.sample_id = sample_id
            result.patient_id = patient_id
            result.device_id = self.device_id

            # Track test
            self._test_count += 1
            self._last_test = datetime.now()
            self._test_history.append(result)

            self._status = AnalyzerStatus.READY
            return result

        except Exception as e:
            self._status = AnalyzerStatus.ERROR
            self._error = AnalyzerError.SAMPLE_ERROR
            raise RuntimeError(f"Test failed: {e}") from e

    def calibrate(self) -> dict[str, Any]:
        """
        Run calibration routine.

        Returns:
            Calibration results
        """
        self._status = AnalyzerStatus.CALIBRATING

        # Simulate calibration
        import time
        time.sleep(0.1)  # Brief delay

        self._is_calibrated = True
        self._last_calibration = datetime.now()
        self._status = AnalyzerStatus.READY

        return {
            "success": True,
            "calibration_date": self._last_calibration.isoformat(),
            "next_calibration_due": None,  # Would be calculated based on interval
        }

    def run_qc(self, qc_level: str = "normal") -> list[QCResult]:
        """
        Run quality control tests.

        Args:
            qc_level: QC level ("low", "normal", "high")

        Returns:
            List of QC results
        """
        self._status = AnalyzerStatus.RUNNING

        import numpy as np

        # Define QC targets (example for CBC)
        qc_targets = {
            "WBC": {"normal": (7.0, 6.5, 7.5)},  # (expected, low, high)
            "RBC": {"normal": (4.5, 4.2, 4.8)},
            "HGB": {"normal": (14.0, 13.5, 14.5)},
            "HCT": {"normal": (42.0, 40.0, 44.0)},
            "PLT": {"normal": (250.0, 230.0, 270.0)},
        }

        results = []
        for test_name, levels in qc_targets.items():
            if qc_level in levels:
                expected, low, high = levels[qc_level]
                # Simulate measurement with small random variation
                measured = expected + np.random.normal(0, (high - low) / 6)

                passed = low <= measured <= high

                result = QCResult(
                    qc_level=qc_level,
                    test_name=test_name,
                    expected_value=expected,
                    measured_value=round(measured, 2),
                    acceptable_range=(low, high),
                    passed=passed,
                )
                results.append(result)

        self._qc_results.extend(results)
        self._last_qc = datetime.now()
        self._status = AnalyzerStatus.READY

        return results

    def load_reagent(self, reagent: ReagentStatus) -> None:
        """
        Load a reagent cartridge.

        Args:
            reagent: Reagent status information
        """
        self._reagents[reagent.reagent_type] = reagent

    def get_reagent_status(self) -> dict[str, ReagentStatus]:
        """Get status of all loaded reagents."""
        return self._reagents.copy()

    def check_reagents(self) -> list[str]:
        """
        Check reagent status and return warnings.

        Returns:
            List of warning messages
        """
        warnings = []
        for reagent_type, reagent in self._reagents.items():
            if reagent.is_expired:
                warnings.append(f"{reagent_type}: Expired")
            elif reagent.tests_remaining < 10:
                warnings.append(f"{reagent_type}: Low ({reagent.tests_remaining} tests remaining)")

        return warnings

    def get_test_history(
        self,
        limit: int = 100,
        panel: Optional[TestPanel] = None,
    ) -> list[PanelResult]:
        """
        Get test history.

        Args:
            limit: Maximum number of results to return
            panel: Filter by panel type

        Returns:
            List of panel results
        """
        history = self._test_history

        if panel:
            history = [r for r in history if r.panel == panel]

        return history[-limit:]

    def get_status(self) -> dict[str, Any]:
        """Get comprehensive analyzer status."""
        return {
            "device_id": self.device_id,
            "name": self.name,
            "status": self._status.value,
            "error": self._error.value,
            "is_calibrated": self._is_calibrated,
            "last_calibration": self._last_calibration.isoformat() if self._last_calibration else None,
            "temperature_c": self._temperature_c,
            "test_count": self._test_count,
            "last_test": self._last_test.isoformat() if self._last_test else None,
            "last_qc": self._last_qc.isoformat() if self._last_qc else None,
            "reagent_warnings": self.check_reagents(),
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize analyzer to dictionary."""
        return {
            "device_id": self.device_id,
            "name": self.name,
            "capabilities": self.capabilities.to_dict(),
            "status": self.get_status(),
        }

    def __repr__(self) -> str:
        return f"PortableAnalyzer(id={self.device_id}, status={self._status.value})"
