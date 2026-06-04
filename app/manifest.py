MANIFEST = {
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
