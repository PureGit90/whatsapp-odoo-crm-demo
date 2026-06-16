import json
import os

import streamlit as st

from whatsapp_pipeline import load_customers, process_message

st.set_page_config(page_title="WhatsApp to Odoo CRM Pipeline", page_icon="\U0001F4AC", layout="wide")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CUSTOMERS_PATH = os.path.join(BASE_DIR, "sample_data", "odoo_customers.json")
MESSAGES_PATH = os.path.join(BASE_DIR, "sample_data", "sample_messages.json")

api_key = os.environ.get("ANTHROPIC_API_KEY") or st.secrets.get("ANTHROPIC_API_KEY", None) if hasattr(st, "secrets") else os.environ.get("ANTHROPIC_API_KEY")

customers = load_customers(CUSTOMERS_PATH)
with open(MESSAGES_PATH, "r", encoding="utf-8") as f:
    sample_messages = json.load(f)

if "log" not in st.session_state:
    st.session_state.log = []
if "opportunities" not in st.session_state:
    st.session_state.opportunities = []
if "tickets" not in st.session_state:
    st.session_state.tickets = []

st.title("WhatsApp → Odoo CRM + Ticketing Pipeline")
st.caption(
    "Simulates inbound WhatsApp messages being classified, matched against Odoo customer "
    "records, and routed into CRM opportunities or support tickets."
)

if not api_key:
    st.info("Running in demo mode (no ANTHROPIC_API_KEY set). Classification uses realistic canned logic.", icon="ℹ️")

tab_inbox, tab_pipeline, tab_tickets, tab_log = st.tabs(
    ["Process a Message", "CRM Pipeline", "Support Tickets", "Processing Log"]
)

with tab_inbox:
    st.subheader("Simulate an inbound WhatsApp message")
    col1, col2 = st.columns([1, 1])

    with col1:
        options = {f"{m['sender_name']} ({m['phone']}) – {m['text'][:50]}...": m for m in sample_messages}
        choice = st.selectbox("Pick a sample message", list(options.keys()))
        selected = options[choice]
        st.text_area("Message preview", value=selected["text"], height=100, disabled=True)
        if st.button("Process this message", type="primary"):
            result = process_message(selected, customers, api_key=api_key)
            st.session_state.log.insert(0, result)
            if result["action"]["record"]["type"] == "crm_opportunity":
                st.session_state.opportunities.append(result["action"]["record"])
            elif result["action"]["record"]["type"] == "support_ticket":
                st.session_state.tickets.append(result["action"]["record"])
            st.rerun()

    with col2:
        st.markdown("**Or paste a custom WhatsApp message**")
        custom_phone = st.text_input("Sender phone", value="+966509998877")
        custom_name = st.text_input("Sender name", value="New Contact")
        custom_text = st.text_area("Paste a WhatsApp message to process", height=100)
        if st.button("Process custom message"):
            if custom_text.strip():
                custom_msg = {
                    "id": "M-CUSTOM",
                    "phone": custom_phone.strip(),
                    "sender_name": custom_name.strip() or "Unknown",
                    "timestamp": "now",
                    "text": custom_text.strip(),
                }
                result = process_message(custom_msg, customers, api_key=api_key)
                st.session_state.log.insert(0, result)
                if result["action"]["record"]["type"] == "crm_opportunity":
                    st.session_state.opportunities.append(result["action"]["record"])
                elif result["action"]["record"]["type"] == "support_ticket":
                    st.session_state.tickets.append(result["action"]["record"])
                st.rerun()
            else:
                st.warning("Enter a message first.")

    if st.session_state.log:
        st.divider()
        st.subheader("Most recent result")
        latest = st.session_state.log[0]
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**Classification**")
            st.json(latest["classification"])
        with c2:
            st.markdown("**Customer Match**")
            match_label = "Existing customer" if latest["customer_match"]["matched"] else "New lead (no match)"
            st.write(match_label)
            st.json(latest["customer_match"]["customer"])
        with c3:
            st.markdown("**Auto-reply (not sent)**")
            st.write(latest["action"]["reply"])
            if latest["slack_alert"]:
                st.markdown("**Internal Alert – #client-alerts**")
                st.code(latest["slack_alert"], language="markdown")

with tab_pipeline:
    st.subheader("Odoo CRM Pipeline")
    seed_opps = [
        {"opportunity_id": "OPP-2210", "customer": "Reem Al Otaibi Clinic Group", "contact": "Reem Al Otaibi",
         "phone": "+966509445566", "stage": "New Lead", "source": "WhatsApp",
         "notes": "Multi-branch clinic, interested in bookkeeping + monthly reporting.",
         "created_at": "2026-06-15 08:55", "assigned_to": "Unassigned"},
        {"opportunity_id": "OPP-1188", "customer": "Tariq Al Ghamdi Trading", "contact": "Tariq Al Ghamdi",
         "phone": "+966509112233", "stage": "Proposal Sent", "source": "WhatsApp",
         "notes": "15-staff trading company, requested full Odoo ERP + accounting module quote.",
         "created_at": "2026-06-14 09:20", "assigned_to": "Lina Hassan"},
    ]
    all_opps = seed_opps + st.session_state.opportunities

    stages = ["New Lead", "Qualified", "Proposal Sent", "Won", "Lost"]
    cols = st.columns(len(stages))
    for col, stage in zip(cols, stages):
        with col:
            st.markdown(f"**{stage}**")
            stage_opps = [o for o in all_opps if o["stage"] == stage]
            if not stage_opps:
                st.caption("No opportunities")
            for o in stage_opps:
                with st.container(border=True):
                    st.markdown(f"**{o['customer']}**")
                    st.caption(f"{o['contact']} · {o['phone']}")
                    st.caption(o["notes"][:80])
                    st.caption(f"Owner: {o['assigned_to']}")

    st.divider()
    st.dataframe(all_opps, use_container_width=True)

with tab_tickets:
    st.subheader("Support Tickets")
    seed_tickets = [
        {"ticket_id": "TKT-3041", "customer": "Dammam Auto Parts Est.", "contact": "Yousef Al Qahtani",
         "phone": "+966504567890", "category": "Portal/Access", "priority": "urgent",
         "sla_deadline": "2026-06-15 12:15", "status": "Open",
         "description": "Odoo portal session expired, blocking sales invoice issuance.",
         "created_at": "2026-06-15 10:15", "assigned_to": "Omar Saleh"},
        {"ticket_id": "TKT-2987", "customer": "Al Rashid Trading Co.", "contact": "Faisal Al Rashid",
         "phone": "+966501234567", "category": "Billing/Invoice", "priority": "high",
         "sla_deadline": "2026-06-14 15:40", "status": "In Progress",
         "description": "VAT calculated on original price instead of discounted price on INV-2291.",
         "created_at": "2026-06-14 11:40", "assigned_to": "Lina Hassan"},
    ]
    all_tickets = seed_tickets + st.session_state.tickets

    def priority_badge(p):
        return {"urgent": "\U0001F534", "high": "\U0001F7E0", "normal": "\U0001F7E1", "low": "\U0001F7E2"}.get(p, "")

    for t in all_tickets:
        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 1, 1])
            with c1:
                st.markdown(f"**{t['ticket_id']}** – {t['customer']}")
                st.caption(t["description"])
            with c2:
                st.write(f"{priority_badge(t['priority'])} {t['priority'].title()}")
                st.caption(t["category"])
            with c3:
                st.write(f"SLA: {t['sla_deadline']}")
                st.caption(f"Status: {t['status']}")

    st.divider()
    st.dataframe(all_tickets, use_container_width=True)

with tab_log:
    st.subheader("Message Processing Log")
    if not st.session_state.log:
        st.caption("Process a message in the first tab to see the pipeline trace here.")
    for entry in st.session_state.log:
        msg = entry["message"]
        cls = entry["classification"]
        with st.container(border=True):
            st.markdown(f"**{msg['sender_name']}** ({msg['phone']}) – {msg.get('timestamp', 'now')}")
            st.caption(msg["text"])
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"Intent: `{cls['intent']}`  |  Priority: `{cls['priority']}`  |  Confidence: {cls['confidence']}")
            with c2:
                action_type = entry["action"]["record"]["type"].replace("_", " ").title()
                st.write(f"Action: {action_type}")
            if entry["slack_alert"]:
                st.caption("Internal alert fired → #client-alerts")

st.divider()
st.caption(
    "Demo simulates the full WhatsApp → CRM → Ticketing flow. In production this runs as a "
    "webhook-triggered n8n workflow writing directly into Odoo via XML-RPC."
)
