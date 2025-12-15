"""
API Routes

FastAPI routes for the POCT platform API.
"""

from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from poct.api.schemas import (
    TestRequest,
    TestResponse,
    QCRequest,
    QCResponse,
    CalibrationRequest,
    CalibrationResponse,
    DeviceStatus,
    HealthResponse,
    ErrorResponse,
    ParameterResult,
    TestPanelEnum,
)
from poct.blood_analyzer import PortableAnalyzer, TestPanel
from poct.core.quality import QualityControl, QCLevel
from poct.core.calibration import CalibrationManager


# Initialize components
_analyzers: dict[str, PortableAnalyzer] = {}
_qc_manager = QualityControl()
_calibration_manager = CalibrationManager()


def get_or_create_analyzer(device_id: str) -> PortableAnalyzer:
    """Get or create an analyzer instance."""
    if device_id not in _analyzers:
        _analyzers[device_id] = PortableAnalyzer(device_id=device_id)
    return _analyzers[device_id]


# Create FastAPI router
router = FastAPI(
    title="POCT API",
    description="Point-of-Care Testing Platform API",
    version="1.0.0",
)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="POCT API",
        description="Point-of-Care Testing Platform API",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include router
    app.include_router(router)

    return app


# Health check endpoint
@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Check API health status."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        timestamp=datetime.now(),
        devices={did: a.status.value for did, a in _analyzers.items()},
    )


# Device endpoints
@router.get("/devices", tags=["Devices"])
async def list_devices():
    """List all registered devices."""
    return {
        "devices": [
            {"device_id": did, "status": a.status.value}
            for did, a in _analyzers.items()
        ]
    }


@router.get("/devices/{device_id}", response_model=DeviceStatus, tags=["Devices"])
async def get_device_status(device_id: str):
    """Get status of a specific device."""
    analyzer = get_or_create_analyzer(device_id)
    status = analyzer.get_status()

    return DeviceStatus(
        device_id=status["device_id"],
        name=status["name"],
        status=status["status"],
        is_calibrated=status["is_calibrated"],
        test_count=status["test_count"],
        last_test=datetime.fromisoformat(status["last_test"]) if status["last_test"] else None,
        last_qc=datetime.fromisoformat(status["last_qc"]) if status["last_qc"] else None,
        reagent_warnings=status["reagent_warnings"],
    )


# Test endpoints
@router.post(
    "/devices/{device_id}/tests",
    response_model=TestResponse,
    tags=["Tests"],
)
async def run_test(device_id: str, request: TestRequest):
    """Run a test on a device."""
    analyzer = get_or_create_analyzer(device_id)

    # Convert panel enum
    panel_map = {
        "cbc": TestPanel.CBC,
        "cbc_diff": TestPanel.CBC_DIFF,
        "bmp": TestPanel.BMP,
        "cmp": TestPanel.CMP,
        "lipid": TestPanel.LIPID,
        "pt_inr": TestPanel.PT_INR,
        "aptt": TestPanel.APTT,
    }

    panel = panel_map.get(request.panel)
    if panel is None:
        raise HTTPException(status_code=400, detail=f"Unknown panel: {request.panel}")

    try:
        result = analyzer.run_test(
            panel=panel,
            patient_id=request.patient_id,
            sample_id=request.sample_id,
        )

        # Convert parameters
        parameters = []
        for param in result.parameters:
            parameters.append(ParameterResult(
                name=param.name,
                abbreviation=param.abbreviation,
                value=param.value,
                unit=param.unit,
                reference_low=param.reference_range.low,
                reference_high=param.reference_range.high,
                flag=param.flag.value,
                is_critical=param.is_critical,
            ))

        return TestResponse(
            result_id=result.result_id,
            panel=result.panel.value,
            timestamp=result.timestamp,
            parameters=parameters,
            is_valid=result.is_valid,
            has_critical_values=result.has_critical_values,
            device_id=result.device_id,
            patient_id=result.patient_id,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/devices/{device_id}/tests", tags=["Tests"])
async def get_test_history(
    device_id: str,
    limit: int = Query(default=100, le=1000),
    panel: Optional[TestPanelEnum] = None,
):
    """Get test history for a device."""
    analyzer = get_or_create_analyzer(device_id)

    panel_filter = None
    if panel:
        panel_map = {
            "cbc": TestPanel.CBC,
            "cbc_diff": TestPanel.CBC_DIFF,
            "bmp": TestPanel.BMP,
            "cmp": TestPanel.CMP,
            "lipid": TestPanel.LIPID,
            "pt_inr": TestPanel.PT_INR,
            "aptt": TestPanel.APTT,
        }
        panel_filter = panel_map.get(panel.value)

    history = analyzer.get_test_history(limit=limit, panel=panel_filter)

    return {
        "device_id": device_id,
        "count": len(history),
        "results": [r.to_dict() for r in history],
    }


# QC endpoints
@router.post(
    "/devices/{device_id}/qc",
    response_model=QCResponse,
    tags=["Quality Control"],
)
async def run_qc(device_id: str, request: QCRequest):
    """Record a QC measurement."""
    qc_level_map = {
        "low": QCLevel.LOW,
        "normal": QCLevel.NORMAL,
        "high": QCLevel.HIGH,
    }

    qc_level = qc_level_map.get(request.qc_level, QCLevel.NORMAL)

    result = _qc_manager.record_qc(
        device_id=device_id,
        analyte=request.analyte,
        measured_value=request.measured_value,
        lot_number=request.lot_number,
        qc_level=qc_level,
        performed_by=request.operator_id,
    )

    return QCResponse(
        result_id=result.result_id,
        analyte=result.analyte,
        qc_level=result.qc_level.value,
        target_value=result.target_value,
        measured_value=result.measured_value,
        z_score=result.z_score,
        passed=result.passed,
        violation=result.violation.value if result.violation.value != "none" else None,
        timestamp=result.timestamp,
    )


@router.get("/devices/{device_id}/qc", tags=["Quality Control"])
async def get_qc_history(
    device_id: str,
    analyte: Optional[str] = None,
    limit: int = Query(default=100, le=1000),
):
    """Get QC history for a device."""
    history = _qc_manager.get_qc_history(device_id, analyte=analyte, limit=limit)

    return {
        "device_id": device_id,
        "count": len(history),
        "results": [r.to_dict() for r in history],
    }


@router.get("/devices/{device_id}/qc/status", tags=["Quality Control"])
async def get_qc_status(device_id: str):
    """Get QC status for a device."""
    return _qc_manager.get_status(device_id)


# Calibration endpoints
@router.post(
    "/devices/{device_id}/calibration",
    response_model=CalibrationResponse,
    tags=["Calibration"],
)
async def run_calibration(device_id: str, request: CalibrationRequest):
    """Perform device calibration."""
    if len(request.concentrations) != len(request.signals):
        raise HTTPException(
            status_code=400,
            detail="Concentrations and signals must have same length",
        )

    record = _calibration_manager.calibrate(
        device_id=device_id,
        analyte=request.analyte,
        concentrations=request.concentrations,
        signals=request.signals,
        performed_by=request.operator_id,
    )

    return CalibrationResponse(
        record_id=record.record_id,
        analyte=record.analyte,
        passed=record.passed,
        r_squared=record.curve.r_squared if record.curve else 0.0,
        valid_until=record.valid_until,
        failure_reason=record.failure_reason,
    )


@router.get("/devices/{device_id}/calibration", tags=["Calibration"])
async def get_calibration_history(
    device_id: str,
    analyte: Optional[str] = None,
    limit: int = Query(default=100, le=1000),
):
    """Get calibration history for a device."""
    history = _calibration_manager.get_calibration_history(
        device_id, analyte=analyte, limit=limit
    )

    return {
        "device_id": device_id,
        "count": len(history),
        "records": [r.to_dict() for r in history],
    }


@router.get("/devices/{device_id}/calibration/status", tags=["Calibration"])
async def get_calibration_status(device_id: str):
    """Get calibration status for a device."""
    return _calibration_manager.get_status(device_id)


# Lateral flow endpoints
@router.post("/lateral-flow/analyze", tags=["Lateral Flow"])
async def analyze_lateral_flow(
    assay_type: str,
    image_path: Optional[str] = None,
):
    """Analyze a lateral flow test strip."""
    from poct.lateral_flow import LateralFlowReader, AssayType

    # Map assay type
    assay_map = {
        "covid_antigen": AssayType.COVID_ANTIGEN,
        "pregnancy": AssayType.PREGNANCY_HCG,
        "influenza": AssayType.INFLUENZA_AB,
        "troponin": AssayType.TROPONIN,
    }

    assay = assay_map.get(assay_type.lower())
    if assay is None:
        raise HTTPException(status_code=400, detail=f"Unknown assay type: {assay_type}")

    reader = LateralFlowReader(assay_type=assay)

    # Generate simulated image if no path provided
    if image_path:
        result = reader.analyze(image_path)
    else:
        # Use generated test image
        image = reader._generate_test_image(positive=False)
        result = reader.analyze(image)

    return result.to_dict()


# Microfluidics endpoints
@router.post("/microfluidics/simulate", tags=["Microfluidics"])
async def simulate_microfluidic_flow(
    duration_seconds: float = 60.0,
    flow_rate: float = 10.0,
):
    """Simulate microfluidic flow."""
    from poct.microfluidics import MicrofluidicChip, Channel, Pump

    chip = MicrofluidicChip(name="simulation_chip")
    chip.add_channel(Channel(width=100, depth=50, length=1000))
    chip.add_pump(Pump(flow_rate=flow_rate))

    result = chip.simulate(duration=duration_seconds)

    return {
        "duration_seconds": result.duration_seconds,
        "num_time_steps": result.num_time_steps,
        "channels": list(result.flow_rates.keys()),
        "metadata": result.metadata,
    }
