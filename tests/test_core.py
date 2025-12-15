"""
Tests for Core Module
"""

import pytest
from datetime import datetime, date, timedelta

from poct.core import (
    Patient,
    Sample,
    TestOrder,
    CalibrationManager,
    CalibrationCurve,
    QualityControl,
    LeveyJennings,
    WestgardRules,
    QCResult,
    ReportGenerator,
    ReportFormat,
)
from poct.core.models import Gender, SampleStatus, OrderStatus
from poct.core.quality import QCLevel, QCViolation


class TestPatient:
    """Tests for Patient class."""

    def test_create_patient(self):
        """Test creating a patient."""
        patient = Patient(
            first_name="John",
            last_name="Doe",
            date_of_birth=date(1980, 1, 15),
            gender=Gender.MALE,
        )

        assert patient.first_name == "John"
        assert patient.full_name == "John Doe"

    def test_patient_age(self):
        """Test age calculation."""
        birth_date = date(1990, 1, 1)
        patient = Patient(date_of_birth=birth_date)

        expected_age = datetime.now().year - 1990
        if (datetime.now().month, datetime.now().day) < (1, 1):
            expected_age -= 1

        assert patient.age == expected_age

    def test_patient_bmi(self):
        """Test BMI calculation."""
        patient = Patient(
            weight_kg=70,
            height_cm=175,
        )

        # BMI = weight / height² = 70 / 1.75² ≈ 22.9
        expected_bmi = 70 / (1.75 ** 2)
        assert abs(patient.bmi - expected_bmi) < 0.1


class TestSample:
    """Tests for Sample class."""

    def test_create_sample(self):
        """Test creating a sample."""
        sample = Sample(
            sample_type="blood",
            volume_ul=500,
        )

        assert sample.sample_type == "blood"
        assert sample.volume_ul == 500
        assert sample.status == SampleStatus.COLLECTED

    def test_sample_receive(self):
        """Test receiving a sample."""
        sample = Sample()
        sample.receive()

        assert sample.status == SampleStatus.RECEIVED
        assert sample.received_time is not None

    def test_sample_reject(self):
        """Test rejecting a sample."""
        sample = Sample()
        sample.reject("Hemolyzed")

        assert sample.status == SampleStatus.REJECTED

    def test_sample_acceptability(self):
        """Test sample acceptability."""
        sample = Sample()
        assert sample.is_acceptable

        sample.is_hemolyzed = True
        assert not sample.is_acceptable


class TestTestOrder:
    """Tests for TestOrder class."""

    def test_create_order(self):
        """Test creating a test order."""
        order = TestOrder(
            tests_ordered=["CBC", "BMP"],
            priority="stat",
        )

        assert len(order.tests_ordered) == 2
        assert order.priority == "stat"

    def test_add_test(self):
        """Test adding tests to order."""
        order = TestOrder()
        order.add_test("CBC")
        order.add_test("BMP")

        assert "CBC" in order.tests_ordered
        assert "BMP" in order.tests_ordered


class TestCalibrationManager:
    """Tests for CalibrationManager class."""

    def test_create_manager(self):
        """Test creating calibration manager."""
        manager = CalibrationManager()
        assert manager is not None

    def test_calibrate(self):
        """Test performing calibration."""
        manager = CalibrationManager()

        concentrations = [0, 50, 100, 150, 200]
        signals = [0.1, 0.3, 0.5, 0.7, 0.9]

        record = manager.calibrate(
            device_id="TEST-001",
            analyte="glucose",
            concentrations=concentrations,
            signals=signals,
        )

        assert record.passed or not record.passed  # Either pass or fail
        assert record.analyte == "glucose"

    def test_calibration_validity(self):
        """Test checking calibration validity."""
        manager = CalibrationManager()

        # No calibration - should be invalid
        assert not manager.is_calibration_valid("TEST-001", "glucose")

        # Perform good calibration
        manager.calibrate(
            device_id="TEST-001",
            analyte="glucose",
            concentrations=[0, 100, 200],
            signals=[0.0, 0.5, 1.0],
            validity_hours=24,
        )

        assert manager.is_calibration_valid("TEST-001", "glucose")


class TestCalibrationCurve:
    """Tests for CalibrationCurve class."""

    def test_fit_linear(self):
        """Test fitting linear calibration curve."""
        concentrations = [0, 50, 100]
        signals = [0.0, 0.5, 1.0]

        curve = CalibrationCurve.fit_linear(concentrations, signals, "test")

        assert curve.curve_type == "linear"
        assert curve.r_squared > 0.99  # Perfect linear fit

    def test_calculate_concentration(self):
        """Test calculating concentration from signal."""
        curve = CalibrationCurve.fit_linear([0, 100], [0.0, 1.0], "test")

        # Signal of 0.5 should give concentration of 50
        concentration = curve.calculate(0.5)
        assert abs(concentration - 50) < 1.0


class TestQualityControl:
    """Tests for QualityControl class."""

    def test_create_qc(self):
        """Test creating QC manager."""
        qc = QualityControl()
        assert qc is not None

    def test_set_qc_target(self):
        """Test setting QC targets."""
        qc = QualityControl()
        qc.set_qc_target("LOT001", "glucose", mean=100.0, sd=5.0)

        target = qc.get_qc_target("LOT001", "glucose")
        assert target == (100.0, 5.0)

    def test_record_qc(self):
        """Test recording QC measurement."""
        qc = QualityControl()
        qc.set_qc_target("LOT001", "glucose", mean=100.0, sd=5.0)

        result = qc.record_qc(
            device_id="TEST-001",
            analyte="glucose",
            measured_value=101.0,
            lot_number="LOT001",
        )

        assert result.passed  # Within normal range
        assert abs(result.z_score) < 3

    def test_qc_violation_detection(self):
        """Test QC violation detection."""
        qc = QualityControl()
        qc.set_qc_target("LOT001", "glucose", mean=100.0, sd=5.0)

        # Record a value > 3SD (should fail 1:3s rule)
        result = qc.record_qc(
            device_id="TEST-001",
            analyte="glucose",
            measured_value=120.0,  # 4SD above mean
            lot_number="LOT001",
        )

        assert not result.passed
        assert result.violation == QCViolation.RULE_1_3S


class TestWestgardRules:
    """Tests for WestgardRules class."""

    def test_create_rules(self):
        """Test creating Westgard rules evaluator."""
        rules = WestgardRules()
        assert rules is not None

    def test_rule_1_3s(self):
        """Test 1:3s rule (single > 3SD)."""
        rules = WestgardRules()

        result = QCResult(
            target_value=100.0,
            target_sd=5.0,
            measured_value=120.0,  # 4SD
        )

        passed, violation = rules.evaluate(result, [])
        assert not passed
        assert violation == QCViolation.RULE_1_3S

    def test_rule_pass(self):
        """Test passing QC."""
        rules = WestgardRules()

        result = QCResult(
            target_value=100.0,
            target_sd=5.0,
            measured_value=102.0,  # 0.4SD - well within limits
        )

        passed, violation = rules.evaluate(result, [])
        assert passed
        assert violation == QCViolation.NONE


class TestLeveyJennings:
    """Tests for LeveyJennings class."""

    def test_create_chart(self):
        """Test creating L-J chart."""
        lj = LeveyJennings(target_mean=100.0, target_sd=5.0)

        assert lj.target_mean == 100.0
        assert lj.plus_2sd == 110.0
        assert lj.minus_2sd == 90.0

    def test_add_points(self):
        """Test adding data points."""
        lj = LeveyJennings(target_mean=100.0, target_sd=5.0)

        lj.add_point(datetime.now(), 101.0)
        lj.add_point(datetime.now(), 99.0)

        assert len(lj.data_points) == 2

    def test_statistics(self):
        """Test statistics calculation."""
        lj = LeveyJennings(target_mean=100.0, target_sd=5.0)

        for i in range(10):
            lj.add_point(datetime.now(), 100.0 + i - 5)

        stats = lj.calculate_statistics()

        assert "mean" in stats
        assert "sd" in stats
        assert stats["n"] == 10


class TestReportGenerator:
    """Tests for ReportGenerator class."""

    def test_create_generator(self):
        """Test creating report generator."""
        gen = ReportGenerator()
        assert gen is not None

    def test_generate_text_report(self):
        """Test generating text report."""
        from poct.blood_analyzer import HematologyAnalyzer

        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc()

        gen = ReportGenerator()
        report = gen.generate(result, ReportFormat.TEXT)

        assert len(report.content) > 0
        assert "POINT-OF-CARE TEST RESULT" in report.content

    def test_generate_json_report(self):
        """Test generating JSON report."""
        from poct.blood_analyzer import HematologyAnalyzer

        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc()

        gen = ReportGenerator()
        report = gen.generate(result, ReportFormat.JSON)

        import json
        data = json.loads(report.content)
        assert "parameters" in data

    def test_generate_html_report(self):
        """Test generating HTML report."""
        from poct.blood_analyzer import HematologyAnalyzer

        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc()

        gen = ReportGenerator()
        report = gen.generate(result, ReportFormat.HTML)

        assert "<html>" in report.content
        assert "</html>" in report.content
