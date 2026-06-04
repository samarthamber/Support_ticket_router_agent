import pytest
from fastapi.testclient import TestClient
from app.main import app, PROCESSED_TICKET_IDS

client = TestClient(app)

@pytest.fixture(autouse=True)
def clear_processed_tickets():
    # Clear the in-memory set before each test
    PROCESSED_TICKET_IDS.clear()

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "support-ticket-router-agent"
    assert "uptime_seconds" in data
    assert isinstance(data["uptime_seconds"], (int, float))

def test_manifest_endpoint():
    response = client.get("/manifest")
    assert response.status_code == 200
    data = response.json()
    assert data["agent_name"] == "Support Ticket Router Agent"
    assert data["agent_id"] == "demo-support-ticket-router-agent"
    assert "capabilities" in data
    assert "ticket-routing" in data["capabilities"]

def test_invoke_valid_ticket():
    payload = {
        "request_id": "req_001",
        "ticket": {
            "ticket_id": "TKT-1001",
            "subject": "Unable to login after password reset",
            "description": "User says password reset succeeded but login still fails.",
            "customer_id": "cust_123",
            "product": "Web App",
            "category": "access",
            "priority": "high",
            "channel": "email",
            "sentiment": "negative"
        }
    }
    response = client.post("/invoke", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["request_id"] == "req_001"
    assert data["status"] == "routed"
    assert data["is_valid"] is True
    assert data["ticket_id"] == "TKT-1001"
    assert data["classification"]["category"] == "access"
    assert data["classification"]["sub_category"] == "login-failure"
    assert data["routing"]["queue"] == "identity-support"
    assert data["routing"]["team"] == "customer-success"
    assert "severity_score" in data
    assert data["sla_bucket"] in ["standard", "priority", "urgent"]

def test_severity_and_sla_buckets():
    # Test high priority + urgent keyword boost -> capped at 10 (urgent SLA)
    payload_urgent = {
        "request_id": "req_002",
        "ticket": {
            "ticket_id": "TKT-1002",
            "subject": "System down and blocked",
            "description": "Production environment is down and we are completely blocked.",
            "customer_id": "cust_456",
            "product": "Web App",
            "category": "technical",
            "priority": "high",  # base 8 + boost 2 = 10 (capped)
            "channel": "portal",
            "sentiment": "negative"
        }
    }
    response = client.post("/invoke", json=payload_urgent)
    data = response.json()
    assert data["severity_score"] == 10
    assert data["sla_bucket"] == "urgent"
    
    # Test low priority, no urgent keywords -> score 2 (standard SLA)
    payload_standard = {
        "request_id": "req_003",
        "ticket": {
            "ticket_id": "TKT-1003",
            "subject": "How to change themes",
            "description": "I would like to know if there is a dark mode feature.",
            "customer_id": "cust_789",
            "product": "Web App",
            "category": "general",
            "priority": "low",  # base 2
            "channel": "chat",
            "sentiment": "neutral"
        }
    }
    response = client.post("/invoke", json=payload_standard)
    data = response.json()
    assert data["severity_score"] == 2
    assert data["sla_bucket"] == "standard"

def test_security_requires_human_review():
    payload = {
        "request_id": "req_004",
        "ticket": {
            "ticket_id": "TKT-1004",
            "subject": "Possible data breach exposure",
            "description": "We noticed unauthorized calls to our API database containing customer records.",
            "customer_id": "cust_999",
            "product": "Web App",
            "category": "security",
            "priority": "urgent",
            "channel": "api",
            "sentiment": "negative"
        }
    }
    response = client.post("/invoke", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["routing"]["queue"] == "security-triage"
    assert data["requires_human_review"] is True
    assert "security" in data["suggested_tags"]

def test_duplicate_ticket_detection():
    payload = {
        "request_id": "req_005",
        "ticket": {
            "ticket_id": "TKT-1005",
            "subject": "Payment failure",
            "description": "Credit card was charged but order status says unpaid.",
            "customer_id": "cust_123",
            "product": "Billing System",
            "category": "billing",
            "priority": "high",
            "channel": "email",
            "sentiment": "negative"
        }
    }
    
    # First invocation
    response1 = client.post("/invoke", json=payload)
    assert response1.status_code == 200
    assert response1.json()["status"] == "routed"
    assert len(response1.json()["anomalies"]) == 0
    
    # Second invocation with same ticket_id
    response2 = client.post("/invoke", json=payload)
    assert response2.status_code == 200
    data = response2.json()
    assert data["status"] == "duplicate"
    assert len(data["anomalies"]) > 0
    assert any(a["type"] == "duplicate_ticket" for a in data["anomalies"])
    assert data["requires_human_review"] is True

def test_missing_required_field_fails_validation():
    # Missing ticket_id and subject
    incomplete_payload = {
        "request_id": "req_006",
        "ticket": {
            "description": "No ticket id or subject here.",
            "customer_id": "cust_123",
            "product": "Web App",
            "category": "access",
            "priority": "high",
            "channel": "email",
            "sentiment": "negative"
        }
    }
    response = client.post("/invoke", json=incomplete_payload)
    # FastAPI returns 422 Unprocessable Entity for Pydantic validation failures
    assert response.status_code == 422
