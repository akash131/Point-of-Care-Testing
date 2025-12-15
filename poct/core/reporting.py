"""
Result Reporting

Provides report generation for POCT results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

import json


class ReportFormat(Enum):
    """Available report formats."""

    TEXT = "text"
    JSON = "json"
    HTML = "html"
    HL7 = "hl7"


@dataclass
class ResultReport:
    """
    A formatted result report.

    Contains all information needed for result communication.
    """

    report_id: str = field(default_factory=lambda: str(uuid4()))
    format: ReportFormat = ReportFormat.TEXT
    content: str = ""
    generated_at: datetime = field(default_factory=datetime.now)

    # Metadata
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    device_id: Optional[str] = None
    result_id: Optional[str] = None

    # Flags
    has_critical_values: bool = False
    is_preliminary: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "report_id": self.report_id,
            "format": self.format.value,
            "content": self.content,
            "generated_at": self.generated_at.isoformat(),
            "patient_id": self.patient_id,
            "device_id": self.device_id,
            "has_critical_values": self.has_critical_values,
            "is_preliminary": self.is_preliminary,
        }


class ReportGenerator:
    """
    Generator for POCT result reports.

    Creates formatted reports from test results in various formats.
    """

    def __init__(
        self,
        facility_name: str = "Point-of-Care Testing",
        include_reference_ranges: bool = True,
    ) -> None:
        """
        Initialize report generator.

        Args:
            facility_name: Name of the testing facility
            include_reference_ranges: Include reference ranges in report
        """
        self.facility_name = facility_name
        self.include_reference_ranges = include_reference_ranges

    def generate(
        self,
        result: Any,
        format: ReportFormat = ReportFormat.TEXT,
        patient_name: Optional[str] = None,
    ) -> ResultReport:
        """
        Generate a report from a test result.

        Args:
            result: Test result object
            format: Output format
            patient_name: Patient name to include

        Returns:
            Generated report
        """
        if format == ReportFormat.TEXT:
            content = self._generate_text(result)
        elif format == ReportFormat.JSON:
            content = self._generate_json(result)
        elif format == ReportFormat.HTML:
            content = self._generate_html(result)
        elif format == ReportFormat.HL7:
            content = self._generate_hl7(result)
        else:
            content = str(result)

        has_critical = getattr(result, "has_critical_values", False)

        return ResultReport(
            format=format,
            content=content,
            patient_id=getattr(result, "patient_id", None),
            patient_name=patient_name,
            device_id=getattr(result, "device_id", None),
            result_id=getattr(result, "result_id", None),
            has_critical_values=has_critical,
        )

    def _generate_text(self, result: Any) -> str:
        """Generate text format report."""
        lines = []
        lines.append("=" * 60)
        lines.append(f"  {self.facility_name}")
        lines.append("  POINT-OF-CARE TEST RESULT")
        lines.append("=" * 60)
        lines.append("")

        # Header information
        if hasattr(result, "patient_id") and result.patient_id:
            lines.append(f"Patient ID: {result.patient_id}")

        if hasattr(result, "timestamp"):
            lines.append(f"Test Date/Time: {result.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")

        if hasattr(result, "panel"):
            lines.append(f"Test Panel: {result.panel.value.upper()}")

        if hasattr(result, "device_id"):
            lines.append(f"Device ID: {result.device_id}")

        lines.append("")
        lines.append("-" * 60)
        lines.append("RESULTS")
        lines.append("-" * 60)
        lines.append("")

        # Results table
        if hasattr(result, "parameters"):
            lines.append(f"{'Test':<20} {'Result':<15} {'Unit':<12} {'Flag':<10}")
            lines.append("-" * 60)

            for param in result.parameters:
                flag_str = ""
                if hasattr(param, "flag") and param.flag.value != "normal":
                    flag_str = f"** {param.flag.value.upper()} **"

                value_str = f"{param.value}"
                if self.include_reference_ranges and hasattr(param, "reference_range"):
                    ref = param.reference_range
                    value_str += f" ({ref.low}-{ref.high})"

                lines.append(
                    f"{param.abbreviation:<20} {value_str:<15} {param.unit:<12} {flag_str}"
                )

        lines.append("")
        lines.append("-" * 60)

        # Critical value warning
        if hasattr(result, "has_critical_values") and result.has_critical_values:
            lines.append("")
            lines.append("*** CRITICAL VALUE - IMMEDIATE NOTIFICATION REQUIRED ***")
            lines.append("")

        # Footer
        lines.append("")
        lines.append(f"Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)

        return "\n".join(lines)

    def _generate_json(self, result: Any) -> str:
        """Generate JSON format report."""
        if hasattr(result, "to_dict"):
            data = result.to_dict()
        else:
            data = {"result": str(result)}

        data["report_metadata"] = {
            "facility": self.facility_name,
            "generated_at": datetime.now().isoformat(),
            "format_version": "1.0",
        }

        return json.dumps(data, indent=2)

    def _generate_html(self, result: Any) -> str:
        """Generate HTML format report."""
        html = []
        html.append("<!DOCTYPE html>")
        html.append("<html>")
        html.append("<head>")
        html.append("<title>POCT Result Report</title>")
        html.append("<style>")
        html.append("body { font-family: Arial, sans-serif; margin: 20px; }")
        html.append("table { border-collapse: collapse; width: 100%; }")
        html.append("th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }")
        html.append("th { background-color: #4CAF50; color: white; }")
        html.append(".critical { background-color: #ff9800; font-weight: bold; }")
        html.append(".abnormal { background-color: #ffeb3b; }")
        html.append("h1 { color: #333; }")
        html.append("</style>")
        html.append("</head>")
        html.append("<body>")

        html.append(f"<h1>{self.facility_name}</h1>")
        html.append("<h2>Point-of-Care Test Result</h2>")

        # Patient info
        html.append("<div class='info'>")
        if hasattr(result, "patient_id") and result.patient_id:
            html.append(f"<p><strong>Patient ID:</strong> {result.patient_id}</p>")
        if hasattr(result, "timestamp"):
            html.append(f"<p><strong>Test Date:</strong> {result.timestamp.strftime('%Y-%m-%d %H:%M:%S')}</p>")
        if hasattr(result, "panel"):
            html.append(f"<p><strong>Test Panel:</strong> {result.panel.value.upper()}</p>")
        html.append("</div>")

        # Results table
        if hasattr(result, "parameters"):
            html.append("<table>")
            html.append("<tr><th>Test</th><th>Result</th><th>Unit</th><th>Reference Range</th><th>Flag</th></tr>")

            for param in result.parameters:
                row_class = ""
                if hasattr(param, "is_critical") and param.is_critical:
                    row_class = "critical"
                elif hasattr(param, "is_abnormal") and param.is_abnormal:
                    row_class = "abnormal"

                ref_str = ""
                if self.include_reference_ranges and hasattr(param, "reference_range"):
                    ref = param.reference_range
                    ref_str = f"{ref.low} - {ref.high}"

                flag_str = ""
                if hasattr(param, "flag") and param.flag.value != "normal":
                    flag_str = param.flag.value.upper()

                html.append(f"<tr class='{row_class}'>")
                html.append(f"<td>{param.name}</td>")
                html.append(f"<td>{param.value}</td>")
                html.append(f"<td>{param.unit}</td>")
                html.append(f"<td>{ref_str}</td>")
                html.append(f"<td>{flag_str}</td>")
                html.append("</tr>")

            html.append("</table>")

        # Critical value alert
        if hasattr(result, "has_critical_values") and result.has_critical_values:
            html.append("<div class='critical'>")
            html.append("<h3>⚠️ CRITICAL VALUE - IMMEDIATE NOTIFICATION REQUIRED</h3>")
            html.append("</div>")

        # Footer
        html.append(f"<p><em>Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</em></p>")
        html.append("</body>")
        html.append("</html>")

        return "\n".join(html)

    def _generate_hl7(self, result: Any) -> str:
        """Generate HL7 v2.x format message (simplified)."""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        msg_id = str(uuid4())[:8]

        segments = []

        # MSH - Message Header
        segments.append(
            f"MSH|^~\\&|POCT|{self.facility_name}||{timestamp}||ORU^R01|{msg_id}|P|2.5"
        )

        # PID - Patient Identification
        patient_id = getattr(result, "patient_id", "") or ""
        segments.append(f"PID|1||{patient_id}||")

        # OBR - Observation Request
        panel = getattr(result, "panel", None)
        panel_code = panel.value if panel else "UNKNOWN"
        segments.append(f"OBR|1||{msg_id}|{panel_code}|||{timestamp}")

        # OBX - Observation Results
        if hasattr(result, "parameters"):
            for i, param in enumerate(result.parameters, 1):
                abnormal = "A" if param.is_abnormal else "N"
                ref_str = ""
                if hasattr(param, "reference_range"):
                    ref = param.reference_range
                    ref_str = f"{ref.low}-{ref.high}"

                segments.append(
                    f"OBX|{i}|NM|{param.abbreviation}||{param.value}|{param.unit}|{ref_str}|{abnormal}|||F"
                )

        return "\r".join(segments)

    def generate_batch_report(
        self,
        results: list[Any],
        format: ReportFormat = ReportFormat.TEXT,
    ) -> ResultReport:
        """
        Generate a batch report for multiple results.

        Args:
            results: List of test results
            format: Output format

        Returns:
            Combined report
        """
        if format == ReportFormat.JSON:
            data = {
                "batch_report": True,
                "count": len(results),
                "generated_at": datetime.now().isoformat(),
                "results": [
                    r.to_dict() if hasattr(r, "to_dict") else str(r)
                    for r in results
                ],
            }
            content = json.dumps(data, indent=2)
        else:
            # Generate individual reports and combine
            individual_reports = [
                self.generate(r, format).content
                for r in results
            ]
            content = "\n\n".join(individual_reports)

        return ResultReport(
            format=format,
            content=content,
            has_critical_values=any(
                getattr(r, "has_critical_values", False)
                for r in results
            ),
        )
