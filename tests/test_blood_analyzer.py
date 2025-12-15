"""
Tests for Portable Blood Analyzer Module
"""

import pytest

from poct.blood_analyzer import (
    PortableAnalyzer,
    AnalyzerStatus,
    AnalyzerCapabilities,
    TestPanel,
    PanelResult,
    HematologyAnalyzer,
    CBCResult,
    RBCIndices,
    DifferentialResult,
    ChemistryAnalyzer,
    BMPResult,
    CMPResult,
    LipidPanelResult,
    CoagulationAnalyzer,
    PTINRResult,
    APTTResult,
)
from poct.blood_analyzer.panels import TestParameter, ReferenceRange, FlagStatus


class TestPortableAnalyzer:
    """Tests for PortableAnalyzer class."""

    def test_create_analyzer(self):
        """Test creating a portable analyzer."""
        analyzer = PortableAnalyzer(device_id="TEST-001")

        assert analyzer.device_id == "TEST-001"
        assert analyzer.is_ready
        assert analyzer.status == AnalyzerStatus.READY

    def test_analyzer_capabilities(self):
        """Test analyzer capabilities."""
        caps = AnalyzerCapabilities()

        assert caps.supports_cbc
        assert caps.supports_bmp
        assert caps.supports_coagulation

    def test_run_cbc(self):
        """Test running CBC."""
        analyzer = PortableAnalyzer()
        result = analyzer.run_test(TestPanel.CBC)

        assert isinstance(result, CBCResult)
        assert result.wbc is not None
        assert result.rbc is not None
        assert result.hemoglobin is not None

    def test_run_bmp(self):
        """Test running BMP."""
        analyzer = PortableAnalyzer()
        result = analyzer.run_test(TestPanel.BMP)

        assert isinstance(result, BMPResult)
        assert result.glucose is not None
        assert result.sodium is not None

    def test_run_pt_inr(self):
        """Test running PT/INR."""
        analyzer = PortableAnalyzer()
        result = analyzer.run_test(TestPanel.PT_INR)

        assert isinstance(result, PTINRResult)
        assert result.pt is not None
        assert result.inr is not None

    def test_test_count_tracking(self):
        """Test that test count is tracked."""
        analyzer = PortableAnalyzer()

        assert analyzer.test_count == 0

        analyzer.run_test(TestPanel.CBC)
        assert analyzer.test_count == 1

        analyzer.run_test(TestPanel.BMP)
        assert analyzer.test_count == 2

    def test_calibrate(self):
        """Test analyzer calibration."""
        analyzer = PortableAnalyzer()
        result = analyzer.calibrate()

        assert result["success"]
        assert analyzer._is_calibrated

    def test_run_qc(self):
        """Test running QC."""
        analyzer = PortableAnalyzer()
        results = analyzer.run_qc(qc_level="normal")

        assert len(results) > 0
        assert all(hasattr(r, "passed") for r in results)


class TestHematologyAnalyzer:
    """Tests for HematologyAnalyzer class."""

    def test_create_analyzer(self):
        """Test creating hematology analyzer."""
        analyzer = HematologyAnalyzer()
        assert analyzer is not None

    def test_run_cbc(self):
        """Test running CBC."""
        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc()

        assert result.panel == TestPanel.CBC
        assert len(result.parameters) >= 8  # WBC, RBC, HGB, HCT, MCV, MCH, MCHC, PLT

    def test_run_cbc_with_diff(self):
        """Test running CBC with differential."""
        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc(include_differential=True)

        assert result.panel == TestPanel.CBC_DIFF
        assert result.differential is not None
        assert len(result.parameters) >= 18  # CBC + differential

    def test_cbc_result_values(self):
        """Test that CBC values are in expected ranges."""
        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc()

        # WBC should be reasonable (1-30 x10^9/L)
        assert 1.0 < result.wbc < 30.0

        # RBC should be reasonable (2-7 x10^12/L)
        assert 2.0 < result.rbc < 7.0

        # Hemoglobin should be reasonable (5-20 g/dL)
        assert 5.0 < result.hemoglobin < 20.0

    def test_rbc_indices_calculation(self):
        """Test RBC indices calculation."""
        indices = RBCIndices.calculate(rbc=5.0, hgb=15.0, hct=45.0)

        # MCV = HCT / RBC * 10
        expected_mcv = 45.0 / 5.0 * 10
        assert abs(indices.mcv - expected_mcv) < 1.0

    def test_anemia_detection(self):
        """Test anemia detection in CBC result."""
        analyzer = HematologyAnalyzer()
        result = analyzer.run_cbc()

        # has_anemia property should work
        assert isinstance(result.has_anemia, bool)


class TestDifferentialResult:
    """Tests for DifferentialResult class."""

    def test_generate_differential(self):
        """Test generating differential results."""
        diff = DifferentialResult.generate(wbc=7.0)

        # Percentages should sum to ~100
        total_pct = (
            diff.neutrophils_pct +
            diff.lymphocytes_pct +
            diff.monocytes_pct +
            diff.eosinophils_pct +
            diff.basophils_pct
        )
        assert abs(total_pct - 100) < 1.0

    def test_absolute_counts(self):
        """Test that absolute counts relate to WBC correctly."""
        wbc = 10.0
        diff = DifferentialResult.generate(wbc=wbc)

        total_abs = (
            diff.neutrophils_abs +
            diff.lymphocytes_abs +
            diff.monocytes_abs +
            diff.eosinophils_abs +
            diff.basophils_abs
        )

        # Total should approximately equal WBC
        assert abs(total_abs - wbc) < 0.5


class TestChemistryAnalyzer:
    """Tests for ChemistryAnalyzer class."""

    def test_create_analyzer(self):
        """Test creating chemistry analyzer."""
        analyzer = ChemistryAnalyzer()
        assert analyzer is not None

    def test_run_bmp(self):
        """Test running BMP."""
        analyzer = ChemistryAnalyzer()
        result = analyzer.run_bmp()

        assert isinstance(result, BMPResult)
        assert result.panel == TestPanel.BMP
        assert len(result.parameters) == 8

    def test_run_cmp(self):
        """Test running CMP."""
        analyzer = ChemistryAnalyzer()
        result = analyzer.run_cmp()

        assert isinstance(result, CMPResult)
        assert result.panel == TestPanel.CMP
        assert len(result.parameters) == 14

    def test_run_lipid_panel(self):
        """Test running lipid panel."""
        analyzer = ChemistryAnalyzer()
        result = analyzer.run_lipid_panel()

        assert isinstance(result, LipidPanelResult)
        assert result.total_cholesterol is not None
        assert result.hdl is not None
        assert result.ldl is not None

    def test_bmp_calculated_values(self):
        """Test BMP calculated values."""
        analyzer = ChemistryAnalyzer()
        result = analyzer.run_bmp()

        # Anion gap should be calculated
        assert result.anion_gap is not None

        # BUN/Creatinine ratio should be calculated
        assert result.bun_creatinine_ratio is not None

    def test_lipid_ratios(self):
        """Test lipid panel ratios."""
        analyzer = ChemistryAnalyzer()
        result = analyzer.run_lipid_panel()

        assert result.non_hdl_cholesterol is not None
        assert result.cholesterol_hdl_ratio is not None
        assert result.cardiovascular_risk in ["low", "moderate", "high", "unknown"]

    def test_gfr_estimation(self):
        """Test GFR estimation."""
        analyzer = ChemistryAnalyzer()
        gfr = analyzer.estimate_gfr(creatinine=1.0, age=50)

        # GFR should be reasonable (30-150 mL/min/1.73m²)
        assert 30 < gfr < 150


class TestCoagulationAnalyzer:
    """Tests for CoagulationAnalyzer class."""

    def test_create_analyzer(self):
        """Test creating coagulation analyzer."""
        analyzer = CoagulationAnalyzer()
        assert analyzer is not None

    def test_run_pt_inr(self):
        """Test running PT/INR."""
        analyzer = CoagulationAnalyzer()
        result = analyzer.run_pt_inr()

        assert isinstance(result, PTINRResult)
        assert result.pt is not None
        assert result.inr is not None

    def test_run_aptt(self):
        """Test running aPTT."""
        analyzer = CoagulationAnalyzer()
        result = analyzer.run_aptt()

        assert isinstance(result, APTTResult)
        assert result.aptt is not None

    def test_inr_calculation(self):
        """Test INR is calculated from PT."""
        analyzer = CoagulationAnalyzer(isi=1.0)
        result = analyzer.run_pt_inr()

        # INR = (PT_patient / PT_normal)^ISI
        # With ISI=1, INR ≈ PT / 12
        expected_inr = result.pt / 12.0
        assert abs(result.inr - expected_inr) < 0.2

    def test_therapeutic_assessment(self):
        """Test therapeutic range assessment."""
        analyzer = CoagulationAnalyzer()
        result = analyzer.run_pt_inr()

        # These properties should exist
        assert isinstance(result.is_therapeutic, bool)
        assert result.bleeding_risk in ["low", "moderate", "elevated", "high", "unknown"]

    def test_heparin_dose_adjustment(self):
        """Test heparin dose adjustment calculation."""
        analyzer = CoagulationAnalyzer()
        recommendation = analyzer.calculate_heparin_dose_adjustment(
            current_aptt=50.0,
            target_aptt_low=46.0,
            target_aptt_high=70.0,
        )

        assert "adjustment" in recommendation
        assert "new_rate" in recommendation

    def test_warfarin_dose_adjustment(self):
        """Test warfarin dose adjustment calculation."""
        analyzer = CoagulationAnalyzer()
        recommendation = analyzer.calculate_warfarin_dose_adjustment(
            current_inr=2.5,
            target_inr_low=2.0,
            target_inr_high=3.0,
        )

        assert "adjustment" in recommendation
        assert "new_weekly_dose_mg" in recommendation


class TestTestParameter:
    """Tests for TestParameter class."""

    def test_create_parameter(self):
        """Test creating a test parameter."""
        ref_range = ReferenceRange(low=4.5, high=11.0, unit="×10^9/L")
        param = TestParameter(
            name="White Blood Cell Count",
            abbreviation="WBC",
            value=7.5,
            unit="×10^9/L",
            reference_range=ref_range,
        )

        assert param.value == 7.5
        assert param.flag == FlagStatus.NORMAL
        assert not param.is_abnormal

    def test_flag_low(self):
        """Test low flag."""
        ref_range = ReferenceRange(low=4.5, high=11.0, unit="×10^9/L")
        param = TestParameter(
            name="WBC",
            abbreviation="WBC",
            value=3.0,
            unit="×10^9/L",
            reference_range=ref_range,
        )

        assert param.flag == FlagStatus.LOW
        assert param.is_abnormal

    def test_flag_high(self):
        """Test high flag."""
        ref_range = ReferenceRange(low=4.5, high=11.0, unit="×10^9/L")
        param = TestParameter(
            name="WBC",
            abbreviation="WBC",
            value=15.0,
            unit="×10^9/L",
            reference_range=ref_range,
        )

        assert param.flag == FlagStatus.HIGH
        assert param.is_abnormal

    def test_critical_flag(self):
        """Test critical flag."""
        ref_range = ReferenceRange(
            low=4.5, high=11.0, unit="×10^9/L",
            critical_low=2.0, critical_high=30.0,
        )
        param = TestParameter(
            name="WBC",
            abbreviation="WBC",
            value=1.5,
            unit="×10^9/L",
            reference_range=ref_range,
        )

        assert param.flag == FlagStatus.CRITICAL_LOW
        assert param.is_critical


class TestPanelResult:
    """Tests for PanelResult class."""

    def test_create_result(self):
        """Test creating a panel result."""
        result = PanelResult(panel=TestPanel.CBC)

        assert result.panel == TestPanel.CBC
        assert result.is_valid
        assert len(result.parameters) == 0

    def test_abnormal_detection(self):
        """Test detecting abnormal values."""
        ref_range = ReferenceRange(low=4.5, high=11.0, unit="×10^9/L")
        param = TestParameter(
            name="WBC",
            abbreviation="WBC",
            value=15.0,
            unit="×10^9/L",
            reference_range=ref_range,
        )

        result = PanelResult(panel=TestPanel.CBC, parameters=[param])

        assert result.has_abnormal_values
        assert len(result.abnormal_parameters) == 1

    def test_get_parameter(self):
        """Test getting parameter by abbreviation."""
        ref_range = ReferenceRange(low=4.5, high=11.0, unit="×10^9/L")
        param = TestParameter(
            name="WBC",
            abbreviation="WBC",
            value=7.5,
            unit="×10^9/L",
            reference_range=ref_range,
        )

        result = PanelResult(panel=TestPanel.CBC, parameters=[param])

        assert result.get_parameter("WBC") == param
        assert result.get_value("WBC") == 7.5
        assert result.get_parameter("UNKNOWN") is None
