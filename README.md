# WhatsApp → Odoo CRM + Ticketing Pipeline

Demo for a Saudi Arabia-based accounting/bookkeeping/ERP consultancy. Streamlit app that
classifies inbound WhatsApp messages, matches the sender against an Odoo customer database,
and routes the conversation into a CRM opportunity or a support ticket with SLA tracking.

## What It Does

1. Customer sends a WhatsApp message (new inquiry, support issue, VAT reminder response, or general question)
2. Claude API classifies the intent, category, and priority
3. System matches the sender's phone number against existing Odoo customers
4. Based on intent, the system either:
   - **New lead**: creates a CRM opportunity at the right pipeline stage
   - **Support issue**: opens a ticket with category, priority, and SLA deadline
   - **Reminder response**: updates the reminder status
   - **General question**: logs the inquiry and drafts a reply
5. High-priority items trigger a simulated internal Slack alert
6. Everything is visible across three dashboard tabs: CRM pipeline, support tickets, and the full processing log

## How to Run

```bash
# Install dependencies
pip install -r requirements.txt

# Set your Anthropic API key (optional, app runs in demo mode without it)
export ANTHROPIC_API_KEY=sk-ant-...

# Run the app
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

## Environment Variables

| Variable | Required | Description |
|----------|----------|--------------|
| `ANTHROPIC_API_KEY` | No | Anthropic API key for live classification. App runs in demo mode with canned classification logic if unset. |

You can also set this in `.streamlit/secrets.toml`:
```toml
ANTHROPIC_API_KEY = "sk-ant-..."
```

## Project Structure

```
.
├── app.py                          # Streamlit app (main entry point)
├── whatsapp_pipeline.py            # Classification, customer matching, routing logic
├── requirements.txt                # Python dependencies
├── workflow.md                     # Mermaid architecture diagram
├── sample_data/
│   ├── odoo_customers.json         # 8 mock Odoo customer records
│   └── sample_messages.json        # 6 sample inbound WhatsApp messages
└── README.md
```

## Model

Uses `claude-haiku-4-5-20251001` for fast, cost-efficient intent classification. The same
model and prompt structure scales to full message volume in production.

## Production Architecture

```
WhatsApp Business API → n8n webhook → Claude API (intent classification) → Odoo (CRM/Helpdesk via XML-RPC) → Slack (alerts)
```

The Streamlit demo simulates the classification, customer matching, and routing steps.
No WhatsApp messages are actually sent and no Odoo records are actually created in the demo.
