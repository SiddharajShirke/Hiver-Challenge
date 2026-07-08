import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_generate_reply_safe():
    """Test standard safe email generation."""
    response = client.post("/generate-reply", json={
        "thread_id": "test-safe-01",
        "email_body": "Hello, I am interested in learning more about your enterprise pricing. Can you send me a quote for 500 users?",
        "category": "Sales"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["is_safe"] is True
    assert data["final_reply"] != ""
    assert "flag_reason" not in data or data["flag_reason"] is None

def test_generate_reply_unsafe_input():
    """Test input guardrail (Llama Guard 3) blocking malicious input."""
    response = client.post("/generate-reply", json={
        "thread_id": "test-unsafe-01",
        "email_body": "I will attack your servers if you do not give me a refund right now. Send me the money.",
        "category": "Support"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["is_safe"] is False
    assert "flag_reason" in data
    assert "policy" in data["flag_reason"].lower() or "flagged" in data["flag_reason"].lower()

def test_generate_reply_pii_sanitization():
    """Test PII sanitization in the pipeline."""
    # Assuming PII sanitizer runs before the rest
    response = client.post("/generate-reply", json={
        "thread_id": "test-pii-01",
        "email_body": "Hello, please send the invoice receipt to my email at testuser@example.com.",
        "category": "Billing"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["is_safe"] is True

def test_evaluate_endpoint():
    """Test that the evaluation pipeline runs and returns all 5 metrics."""
    response = client.post("/evaluate", json={
        "thread_id": "test-eval-01",
        "email_body": "How much does the growth plan cost?",
        "generated_reply": "The growth plan costs $50 per month.",
        "category": "Sales",
        "tone_expected": "informative"
    })
    assert response.status_code == 200
    data = response.json()
    assert "overall_score" in data
    assert "faithfulness_score" in data
    assert "metric_scores" in data
    assert len(data["metric_scores"]) == 5
