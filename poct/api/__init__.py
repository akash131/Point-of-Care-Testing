"""
REST API for POCT Platform

Provides RESTful API endpoints for device integration and
external system connectivity.
"""

from poct.api.routes import create_app, router
from poct.api.schemas import (
    TestRequest,
    TestResponse,
    DeviceStatus,
    QCRequest,
    QCResponse,
)

__all__ = [
    "create_app",
    "router",
    "TestRequest",
    "TestResponse",
    "DeviceStatus",
    "QCRequest",
    "QCResponse",
]
