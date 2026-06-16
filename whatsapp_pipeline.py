import json
import os
import re
from datetime import datetime, timedelta

INTENTS = ["new_lead", "support_issue", "reminder_response", "general_question"]

SLA_HOURS = {"urgent": 2, "high": 4, "normal": 24, "low": 48}

PIPELINE_STAGES = ["New Lead", "Qualified", "Proposal Sent", "Won", "Lost"]

TICKET_CATEGORIES = ["Billing/Invoice", "VAT/Tax", "Portal/Access", "Reporting", "Other"]


def _mock_classify_message(text: str) -> dict:
    lowered = text.lower()

    if any(k in lowered for k in ["invoice", "vat amount", "wrong", "login", "portal", "not working", "urgent", "session expired"]):
        priority = "urgent" if "urgent" in lowered or "right now" in lowered else "high"
        category = "Portal/Access" if "login" in lowered or "portal" in lowered else "Billing/Invoice"
        return {
            "intent": "support_issue",
            "category": category,
            "priority": priority,
            "confidence": 0.91,
            "summary": "Customer reporting an issue requiring support action.",
            "demo_mode": True,
        }

    if any(k in lowered for k in ["submitted", "uploaded", "confirming we", "documents you requested", "vat documents"]):
        return {
            "intent": "reminder_response",
            "category": "VAT/Tax",
            "priority": "normal",
            "confidence": 0.88,
            "summary": "Customer confirming a requested document or reminder action.",
            "demo_mode": True,
        }

    if any(k in lowered for k in ["pricing", "implementation", "minimum contract", "do you work with", "recommended you", "erp setup", "how much"]):
        return {
            "intent": "new_lead",
            "category": "Sales Inquiry",
            "priority": "high",
            "confidence": 0.85,
            "summary": "Prospect asking about services and pricing, qualifies as a new lead.",
            "demo_mode": True,
        }

    return {
        "intent": "general_question",
        "category": "Other",
        "priority": "low",
        "confidence": 0.75,
        "summary": "General question, no immediate action required beyond a reply.",
        "demo_mode": True,
    }


def classify_message(text: str, api_key: str = None) -> dict:
    if not api_key:
        return _mock_classify_message(text)

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        prompt = (
            "Classify this inbound WhatsApp message from a client of a Saudi accounting/ERP "
            "consultancy. Return JSON only with keys: intent (one of new_lead, support_issue, "
            "reminder_response, general_question), category (short label), priority (urgent, "
            "high, normal, low), confidence (0-1 float), summary (one sentence).\n\n"
            f"Message: {text}"
        )
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        result = json.loads(match.group(0)) if match else _mock_classify_message(text)
        result["demo_mode"] = False
        return result
    except Exception:
        return _mock_classify_message(text)


def load_customers(path: str) -> list:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def match_customer(phone: str, customers: list) -> dict:
    normalized = phone.strip().replace(" ", "")
    for c in customers:
        if c["phone"] == normalized:
            return {"matched": True, "customer": c}
    return {
        "matched": False,
        "customer": {
            "id": f"LEAD-{abs(hash(normalized)) % 9000 + 1000}",
            "company": "Unknown (new contact)",
            "contact_name": "Unknown",
            "phone": normalized,
            "email": None,
            "vat_number": None,
            "stage": "New Lead",
            "industry": None,
            "city": None,
            "account_manager": "Unassigned",
        },
    }


def route_message(classification: dict, customer_match: dict, message: dict) -> dict:
    intent = classification["intent"]
    customer = customer_match["customer"]
    now = datetime.now()

    if intent == "new_lead":
        record = {
            "type": "crm_opportunity",
            "opportunity_id": f"OPP-{abs(hash(message['phone'])) % 9000 + 1000}",
            "customer": customer["company"],
            "contact": message.get("sender_name", customer.get("contact_name")),
            "phone": message["phone"],
            "stage": "New Lead" if not customer_match["matched"] else "Qualified",
            "source": "WhatsApp",
            "notes": classification["summary"],
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "assigned_to": customer.get("account_manager") or "Unassigned",
        }
        reply = (
            f"Thank you for reaching out, {message.get('sender_name', 'there')}. "
            "We'd love to learn more about your business needs. One of our advisors "
            "will follow up shortly with pricing details and next steps."
        )
        alert = classification["priority"] in ("urgent", "high")

    elif intent == "support_issue":
        sla_hours = SLA_HOURS.get(classification["priority"], 24)
        record = {
            "type": "support_ticket",
            "ticket_id": f"TKT-{abs(hash(message['phone'] + message.get('text', ''))) % 9000 + 1000}",
            "customer": customer["company"],
            "contact": message.get("sender_name", customer.get("contact_name")),
            "phone": message["phone"],
            "category": classification.get("category", "Other"),
            "priority": classification["priority"],
            "sla_deadline": (now + timedelta(hours=sla_hours)).strftime("%Y-%m-%d %H:%M"),
            "status": "Open",
            "description": classification["summary"],
            "created_at": now.strftime("%Y-%m-%d %H:%M"),
            "assigned_to": customer.get("account_manager") or "Support Queue",
        }
        reply = (
            f"Thanks for flagging this, {message.get('sender_name', 'there')}. "
            f"We've opened ticket {record['ticket_id']} and our team will resolve it "
            f"within {sla_hours} hours."
        )
        alert = classification["priority"] in ("urgent", "high")

    elif intent == "reminder_response":
        record = {
            "type": "reminder_update",
            "reminder_id": f"RMD-{abs(hash(message['phone'])) % 9000 + 1000}",
            "customer": customer["company"],
            "phone": message["phone"],
            "status": "Completed",
            "note": classification["summary"],
            "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        }
        reply = "Received, thank you. We've marked this as completed on our end."
        alert = False

    else:
        record = {
            "type": "general_inquiry",
            "customer": customer["company"],
            "phone": message["phone"],
            "note": classification["summary"],
            "logged_at": now.strftime("%Y-%m-%d %H:%M"),
        }
        reply = "Thanks for your message, our team will get back to you shortly."
        alert = False

    return {"record": record, "reply": reply, "alert": alert}


def build_slack_alert(message: dict, classification: dict, action: dict) -> str:
    record = action["record"]
    label = {
        "crm_opportunity": "New Lead",
        "support_ticket": "Support Ticket",
        "reminder_update": "Reminder Update",
        "general_inquiry": "General Inquiry",
    }.get(record["type"], "Update")

    return (
        f"*[{classification['priority'].upper()}] {label} via WhatsApp*\n"
        f"From: {message.get('sender_name', 'Unknown')} ({message['phone']})\n"
        f"Summary: {classification['summary']}\n"
        f"Record: `{record.get('opportunity_id') or record.get('ticket_id') or record.get('reminder_id') or '-'}`"
    )


def process_message(message: dict, customers: list, api_key: str = None) -> dict:
    classification = classify_message(message["text"], api_key=api_key)
    customer_match = match_customer(message["phone"], customers)
    action = route_message(classification, customer_match, message)
    slack_text = build_slack_alert(message, classification, action) if action["alert"] else None

    return {
        "message": message,
        "classification": classification,
        "customer_match": customer_match,
        "action": action,
        "slack_alert": slack_text,
    }
