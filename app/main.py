import time
from fastapi import FastAPI, HTTPException, status
from typing import Set

from app.models import (
    HealthResponse,
    ManifestResponse,
    InvokeRequest,
    InvokeResponse,
    ClassificationResult,
    RoutingResult,
    Anomaly
)
from app.manifest import MANIFEST

app = FastAPI(
    title="Support Ticket Router Agent",
    description="Deterministic support ticket classification and routing agent",
    version="0.1.0"
)

# Startup time for uptime calculation
START_TIME = time.time()

# In-memory store for tracking processed ticket IDs to detect duplicates
PROCESSED_TICKET_IDS: Set[str] = set()

# Helper list of urgent keywords for severity score boost and anomaly check
URGENT_KEYWORDS = ["down", "blocked", "refund", "security", "breach", "cannot login"]

@app.get("/health", response_model=HealthResponse, tags=["Service"])
def get_health():
    uptime = time.time() - START_TIME
    return HealthResponse(
        status="ok",
        service="support-ticket-router-agent",
        version="0.1.0",
        uptime_seconds=uptime
    )

@app.get("/manifest", response_model=ManifestResponse, tags=["Service"])
def get_manifest():
    return ManifestResponse(**MANIFEST)

@app.post("/invoke", response_model=InvokeResponse, tags=["Routing"])
def invoke_agent(request: InvokeRequest):
    ticket = request.ticket
    anomalies = []
    
    # 1. Anomaly Check: Missing critical fields
    # Subject, description or category missing or blank
    if not ticket.subject or not ticket.subject.strip():
        anomalies.append(Anomaly(type="missing_field", detail="Subject is empty or missing."))
    if not ticket.description or not ticket.description.strip():
        anomalies.append(Anomaly(type="missing_field", detail="Description is empty or missing."))
    if not ticket.category or not ticket.category.strip():
        anomalies.append(Anomaly(type="missing_field", detail="Category is empty or missing."))

    # 2. Anomaly Check: Duplicate ticket hint
    is_duplicate = False
    if ticket.ticket_id in PROCESSED_TICKET_IDS:
        is_duplicate = True
        anomalies.append(Anomaly(type="duplicate_ticket", detail=f"Ticket ID {ticket.ticket_id} has already been processed."))
    else:
        # Add to in-memory set
        PROCESSED_TICKET_IDS.add(ticket.ticket_id)

    # 3. Anomaly Check: Priority mismatch
    # Urgent language in description but low or medium priority submitted
    desc_lower = ticket.description.lower() if ticket.description else ""
    subj_lower = ticket.subject.lower() if ticket.subject else ""
    has_urgent_keywords = any(kw in desc_lower or kw in subj_lower for kw in URGENT_KEYWORDS)
    
    if has_urgent_keywords and ticket.priority in ["low", "medium"]:
        anomalies.append(Anomaly(
            type="priority_mismatch", 
            detail=f"Ticket contains urgent keywords but was submitted with '{ticket.priority}' priority."
        ))

    # --- Classification & Sub-category determination ---
    category = ticket.category.lower().strip() if ticket.category else ""
    sub_category = "general-inquiry"
    confidence = 0.85

    # Refine classification based on category and keywords
    if "access" in category or "login" in category or "login" in desc_lower or "password" in desc_lower:
        category = "access"
        if "password" in desc_lower or "password" in subj_lower:
            sub_category = "login-failure"
            confidence = 0.92
        else:
            sub_category = "access-issue"
            confidence = 0.88
            
    elif "billing" in category or "payment" in category or "refund" in desc_lower or "charge" in desc_lower:
        category = "billing"
        if "refund" in desc_lower or "refund" in subj_lower:
            sub_category = "refund-request"
            confidence = 0.94
        else:
            sub_category = "payment-failure"
            confidence = 0.90
            
    elif "bug" in category or "technical" in category or "error" in desc_lower or "crash" in desc_lower:
        category = "technical"
        if "crash" in desc_lower or "down" in desc_lower:
            sub_category = "system-outage"
            confidence = 0.95
        else:
            sub_category = "software-bug"
            confidence = 0.87
            
    elif "account" in category or "cancel" in category or "cancel" in desc_lower:
        category = "account"
        sub_category = "cancellation-request"
        confidence = 0.90
        
    elif "security" in category or "breach" in category or "breach" in desc_lower or "hack" in desc_lower:
        category = "security"
        sub_category = "security-incident"
        confidence = 0.98

    # --- Routing rules ---
    queue = "general-triage"
    team = "triage"
    reason = "Unable to determine specific routing rule, falling back to general triage"

    if category == "access":
        queue = "identity-support"
        team = "customer-success"
        reason = "Login-related issue with high priority" if ticket.priority in ["high", "urgent"] else "Access or credential related query"
    elif category == "billing":
        queue = "billing-support"
        team = "finance"
        reason = "Billing, refund, or payment processing request"
    elif category == "technical":
        queue = "engineering-support"
        team = "engineering"
        reason = "Technical bug, error, or software issue reported"
    elif category == "account":
        queue = "customer-success"
        team = "customer-success"
        reason = "Account tier, maintenance, or cancellation request"
    elif category == "security":
        queue = "security-triage"
        team = "security"
        reason = "Potential security vulnerability or unauthorized access attempt flagged"

    # --- Severity Score ---
    priority_mapping = {
        "low": 2,
        "medium": 5,
        "high": 8,
        "urgent": 10
    }
    base_score = priority_mapping.get(ticket.priority, 5)
    
    # Boost severity if urgent keywords are present
    boost = 2 if has_urgent_keywords else 0
    severity_score = min(base_score + boost, 10)

    # --- SLA Bucket ---
    if severity_score <= 4:
        sla_bucket = "standard"
    elif severity_score <= 8:
        sla_bucket = "priority"
    else:
        sla_bucket = "urgent"

    # --- Suggested Tags ---
    possible_tags = ["login", "billing", "refund", "security", "outage", "bug", "access", "password-reset"]
    suggested_tags = []
    
    # Check if words are in subject or description
    combined_text = (subj_lower + " " + desc_lower)
    for tag in possible_tags:
        # Match word/tag directly in the text
        if tag in combined_text or (tag.replace("-", " ") in combined_text):
            suggested_tags.append(tag)
            
    # Fallback to category if no tags matched
    if not suggested_tags:
        suggested_tags.append(category)

    # Limit suggested tags to 2-5
    suggested_tags = suggested_tags[:5]
    if len(suggested_tags) < 2 and category not in suggested_tags:
        suggested_tags.append(category)
        suggested_tags = suggested_tags[:5]

    # --- Requires Human Review ---
    # True if anomalies exist, confidence is low, or it's a security/ambiguous queue
    requires_human_review = (
        len(anomalies) > 0 or
        confidence < 0.75 or
        queue == "general-triage" or
        queue == "security-triage"
    )

    # --- Suggested Action ---
    if len(anomalies) > 0 and queue == "general-triage":
        suggested_action = "Request clarification"
    else:
        suggested_action = f"Route to {queue}"

    return InvokeResponse(
        request_id=request.request_id,
        status="routed" if not is_duplicate else "duplicate",
        is_valid=len(anomalies) == 0 or (len(anomalies) == 1 and anomalies[0].type == "priority_mismatch"),
        ticket_id=ticket.ticket_id,
        classification=ClassificationResult(
            category=category,
            sub_category=sub_category,
            priority=ticket.priority,
            confidence=confidence
        ),
        routing=RoutingResult(
            queue=queue,
            team=team,
            reason=reason
        ),
        severity_score=severity_score,
        sla_bucket=sla_bucket,
        requires_human_review=requires_human_review,
        suggested_tags=suggested_tags,
        anomalies=anomalies,
        suggested_action=suggested_action
    )
