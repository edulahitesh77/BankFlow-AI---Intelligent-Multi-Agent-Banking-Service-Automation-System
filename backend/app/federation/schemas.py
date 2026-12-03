"""
BankFlow AI - Federation Schemas (Phase 10)
Defines Pydantic v2 schemas for cross-branch requests, authorization checks,
data transfer payloads, and federation telemetry.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field


class CrossBranchRequest(BaseModel):
    """Payload submitted by a source branch to the Federation Gateway."""

    model_config = {"extra": "forbid", "strict": True}
    source_branch_id: str = Field(pattern="^[A-Z0-9]{3,10}$")
    destination_branch_id: str = Field(pattern="^[A-Z0-9]{3,10}$")
    requested_scope: str = Field(pattern="^[A-Z_]{1,64}$")
    request_id: str = Field(default="", pattern="^[a-zA-Z0-9_-]{1,50}$")
    correlation_id: str = Field(pattern="^[a-zA-Z0-9_-]{1,50}$")
    timestamp: int = 0
    nonce: str = Field(default="", max_length=32)
    query_params: Dict[str, Any]


class CrossBranchResponse(BaseModel):
    """Restricted response returned by the Federation Gateway to the source branch."""

    federation_event_id: str
    correlation_id: str
    source_branch_id: str
    destination_branch_id: str
    requested_scope: str
    authorization_result: str
    status: str
    timestamp: str
    data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class BranchSummaryResponse(BaseModel):
    """Branch metadata summary for federation monitoring."""

    branch_id: str
    branch_name: str
    location: str
    branch_status: str
    active_agents: int = 0
    pending_requests: int = 0
    completed_requests: int = 0
    is_gateway_enabled: bool = True


class FederationStatisticsResponse(BaseModel):
    """Aggregate cross-branch federation telemetry."""

    total_branches: int
    active_branches: int
    inactive_branches: int
    total_exchanges: int
    successful_exchanges: int
    rejected_exchanges: int
    failed_exchanges: int
    recent_events: List[Dict[str, Any]] = []


class FederationEventItem(BaseModel):
    """Individual federation audit event record."""

    federation_event_id: str
    source_branch_id: str
    destination_branch_id: str
    request_id: Optional[str] = None
    event_type: str
    requested_scope: str
    authorization_result: str
    correlation_id: str
    event_status: str
    timestamp: str
    error_message: Optional[str] = None
