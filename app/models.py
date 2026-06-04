from pydantic import BaseModel, Field
from typing import List, Optional, Literal

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    uptime_seconds: float

class TicketPayload(BaseModel):
    ticket_id: str = Field(..., description="Unique ticket identifier")
    subject: str = Field(..., description="Subject of the ticket")
    description: str = Field(..., description="Detailed description of the issue")
    customer_id: str = Field(..., description="Customer identifier")
    product: str = Field(..., description="Product name")
    category: str = Field(..., description="Category of the ticket")
    priority: Literal["low", "medium", "high", "urgent"] = Field(..., description="Priority level")
    channel: Literal["email", "chat", "portal", "api"] = Field(..., description="Submission channel")
    sentiment: str = Field(..., description="Customer sentiment (e.g. negative, neutral, positive)")
    
    # Optional fields
    account_tier: Optional[str] = None
    region: Optional[str] = None
    attachments_present: Optional[bool] = None
    issue_type: Optional[str] = None

class InvokeRequest(BaseModel):
    request_id: str = Field(..., description="Unique request tracker ID")
    ticket: TicketPayload

class ClassificationResult(BaseModel):
    category: str
    sub_category: str
    priority: str
    confidence: float

class RoutingResult(BaseModel):
    queue: str
    team: str
    reason: str

class Anomaly(BaseModel):
    type: str
    detail: str

class InvokeResponse(BaseModel):
    request_id: str
    status: str
    is_valid: bool
    ticket_id: str
    classification: ClassificationResult
    routing: RoutingResult
    severity_score: int
    sla_bucket: Literal["standard", "priority", "urgent"]
    requires_human_review: bool
    suggested_tags: List[str]
    anomalies: List[Anomaly]
    suggested_action: str

class ManifestResponse(BaseModel):
    agent_name: str
    agent_id: str
    description: str
    protocol_type: Literal["http"]
    endpoint_url: str
    owner_domain: str
    capabilities: List[str]
    input_formats: List[str]
    output_formats: List[str]
    tags: List[str]
