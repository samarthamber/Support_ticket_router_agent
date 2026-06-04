# Support Ticket Router Agent

This is a standalone, deterministic **Support Ticket Router Agent** designed to run as a FastAPI microservice. It serves as an enterprise-grade demonstration of support ticket classification, routing, and anomaly detection.

## What It Does

The Support Ticket Router Agent accepts support ticket payloads, parses their content, classifies their severity, maps them to designated support queues and teams, performs anomaly checks, and outputs actionable instructions.

## Why It Is Useful

- **Instant Triaging:** Completely automates initial support ticket classification and dispatching.
- **Rule-Based & Deterministic:** Easy to explain, audit, test, and run without high latency or LLM token costs.
- **Enterprise-Ready Metadata:** Computes SLA buckets, severity ratings, downstream tags, and requires-human-review indicators.
- **Anomaly Detection:** Flags duplicates, missing fields, or mismatches between customer-provided priority and internal urgent descriptions.

---

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/health` | `GET` | Health status and real uptime calculation |
| `/manifest` | `GET` | Machine-readable metadata and agent capabilities |
| `/invoke` | `POST` | Primary entry point for routing a ticket payload |
| `/docs` | `GET` | Interactive Swagger API documentation |

---

## Manifest Example

Calling `GET /manifest` returns:
```json
{
  "agent_name": "Support Ticket Router Agent",
  "agent_id": "demo-support-ticket-router-agent",
  "description": "Routes incoming support tickets to the right team using simple classification and priority rules.",
  "protocol_type": "http",
  "endpoint_url": "http://localhost:8000/invoke",
  "owner_domain": "demo.local",
  "capabilities": [
    "ticket-routing",
    "ticket-classification",
    "queue-selection"
  ],
  "input_formats": ["json"],
  "output_formats": ["json"],
  "tags": ["support", "routing", "classification", "demo", "triage"]
}
```

---

## Sample Request Payload

`POST /invoke` accepts:
```json
{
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
```

---

## Sample Response Payload

`POST /invoke` returns:
```json
{
  "request_id": "req_001",
  "status": "routed",
  "is_valid": true,
  "ticket_id": "TKT-1001",
  "classification": {
    "category": "access",
    "sub_category": "login-failure",
    "priority": "high",
    "confidence": 0.92
  },
  "routing": {
    "queue": "identity-support",
    "team": "customer-success",
    "reason": "Login-related issue with high priority"
  },
  "severity_score": 8,
  "sla_bucket": "priority",
  "requires_human_review": false,
  "suggested_tags": [
    "login",
    "access",
    "password-reset"
  ],
  "anomalies": [],
  "suggested_action": "Route to identity-support"
}
```

---

## Enterprise Metrics Explanation

- **`severity_score`:** Scaled from `1` to `10`. Base value mapped from priority (`low` -> 2, `medium` -> 5, `high` -> 8, `urgent` -> 10) plus a `+2` boost if description contains urgent keywords (e.g. `down`, `blocked`, `refund`, `security`, `breach`, `cannot login`).
- **`sla_bucket`:** Derived from `severity_score`:
  - `1–4` -> `standard`
  - `5–8` -> `priority`
  - `9–10` -> `urgent`
- **`requires_human_review`:** Automatically set to `true` if any anomaly is detected, confidence is low (< 0.75), or the ticket lands in a sensitive/ambiguous queue (like `security-triage` or `general-triage`).
- **`suggested_tags`:** Generates 2–5 relevant operational tags extracted from ticket text to assist agents in routing.

---

## Routing & Classification Matrix

| Resolved Category | Targeted Queue | Handling Team | Primary Trigger Conditions |
|---|---|---|---|
| **access** | `identity-support` | `customer-success` | `category` matches `access`, or text has `login`, `password` |
| **billing** | `billing-support` | `finance` | `category` matches `billing`, or text has `payment`, `refund` |
| **technical** | `engineering-support` | `engineering` | `category` matches `bug`/`technical`, or text has `error`, `crash` |
| **account** | `customer-success` | `customer-success` | `category` matches `account`, or text has `cancel` |
| **security** | `security-triage` | `security` | `category` matches `security`, or text has `breach`, `hack` |
| **(fallback)** | `general-triage` | `triage` | Default fallback when classification is ambiguous |

---

## Local Setup & Run

1. **Create and Activate Virtual Environment:**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On Unix/macOS:
   source venv/bin/activate
   ```

2. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Start the FastAPI Server:**
   ```bash
   uvicorn app.main:app --reload
   ```
   The application will be accessible at: http://127.0.0.1:8000
   Interactive API docs: http://127.0.0.1:8000/docs

4. **Run Unit Tests:**
   ```bash
   pytest tests/test_invoke.py -v
   ```

---

## Docker Setup

1. **Build the Container Image:**
   ```bash
   docker build -t support-ticket-router-agent .
   ```

2. **Run the Container:**
   ```bash
   docker run -p 8000:8000 support-ticket-router-agent
   ```

---

## Curl Example

```bash
curl -X POST "http://127.0.0.1:8000/invoke" \
  -H "Content-Type: application/json" \
  -d '{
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
  }'
```
