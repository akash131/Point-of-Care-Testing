# Point-of-Care Testing (POCT) Platform

A comprehensive software platform for point-of-care medical testing devices, supporting microfluidic lab-on-chip devices, lateral flow assays, and portable blood analyzers.

## Overview

Point-of-care testing enables rapid diagnostic testing at or near the site of patient care. This platform provides:

- **Microfluidic Lab-on-Chip**: Control and simulation of microfluidic devices for sample processing
- **Lateral Flow Assays**: Image analysis and result interpretation for rapid diagnostic tests (e.g., COVID-19, pregnancy tests)
- **Portable Blood Analyzers**: Integration with portable hematology and chemistry analyzers

## Project Structure

```
poct/
├── microfluidics/       # Microfluidic lab-on-chip module
│   ├── chip.py          # Chip design and simulation
│   ├── flow.py          # Fluid dynamics modeling
│   ├── pumps.py         # Pump control interfaces
│   └── sensors.py       # Sensor integration
├── lateral_flow/        # Lateral flow assay module
│   ├── assay.py         # Assay configuration and types
│   ├── reader.py        # Test strip reader/analyzer
│   ├── image_analysis.py # Image processing for results
│   └── interpretation.py # Result interpretation engine
├── blood_analyzer/      # Portable blood analyzer module
│   ├── analyzer.py      # Analyzer device interface
│   ├── hematology.py    # Complete blood count analysis
│   ├── chemistry.py     # Blood chemistry panels
│   └── coagulation.py   # Coagulation testing
├── core/                # Shared core components
│   ├── models.py        # Data models
│   ├── calibration.py   # Device calibration
│   ├── quality.py       # Quality control
│   └── reporting.py     # Result reporting
├── api/                 # REST API for device integration
│   ├── routes.py        # API endpoints
│   └── schemas.py       # Request/response schemas
└── utils/               # Utility functions
    ├── units.py         # Unit conversions
    ├── validation.py    # Data validation
    └── logging.py       # Logging configuration
```

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

### Microfluidic Lab-on-Chip

```python
from poct.microfluidics import MicrofluidicChip, Channel, Pump

# Create a simple microfluidic chip
chip = MicrofluidicChip(name="sample_processor")
chip.add_channel(Channel(width=100, depth=50, length=1000))  # micrometers
chip.add_pump(Pump(flow_rate=10))  # µL/min

# Simulate flow
simulation = chip.simulate(duration=60)  # seconds
```

### Lateral Flow Assay

```python
from poct.lateral_flow import LateralFlowReader, AssayType

# Initialize reader for COVID-19 rapid test
reader = LateralFlowReader(assay_type=AssayType.COVID_ANTIGEN)

# Analyze test strip image
result = reader.analyze("test_strip_image.jpg")
print(f"Result: {result.interpretation}")  # Positive/Negative/Invalid
print(f"Confidence: {result.confidence:.2%}")
```

### Portable Blood Analyzer

```python
from poct.blood_analyzer import PortableAnalyzer, TestPanel

# Initialize analyzer
analyzer = PortableAnalyzer(device_id="PA-001")

# Run complete blood count
cbc_result = analyzer.run_test(TestPanel.CBC)
print(f"WBC: {cbc_result.wbc} x10^9/L")
print(f"RBC: {cbc_result.rbc} x10^12/L")
print(f"Hemoglobin: {cbc_result.hemoglobin} g/dL")
```

## Features

### Microfluidic Lab-on-Chip
- Chip design and layout tools
- Fluid dynamics simulation (laminar flow, mixing)
- Pump and valve control
- Real-time sensor monitoring
- Droplet generation and manipulation

### Lateral Flow Assays
- Multi-format test strip support
- Automated image capture and analysis
- Quantitative and qualitative interpretation
- Support for various assay types:
  - Infectious disease (COVID-19, Influenza, Strep)
  - Pregnancy and fertility
  - Cardiac markers
  - Drug screening

### Portable Blood Analyzers
- Complete Blood Count (CBC)
- Basic/Comprehensive Metabolic Panel
- Lipid Panel
- Coagulation studies (PT/INR, aPTT)
- Cardiac enzymes
- HbA1c

## Quality Control

The platform includes comprehensive QC features:
- Levey-Jennings charts
- Westgard rules implementation
- Calibration tracking
- Reagent lot management

## API Integration

RESTful API for integration with:
- Laboratory Information Systems (LIS)
- Electronic Health Records (EHR)
- Mobile applications
- Cloud platforms

## License

MIT License

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting pull requests.
