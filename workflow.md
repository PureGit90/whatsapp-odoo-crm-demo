# Workflow

```mermaid
graph LR
    A[Trigger: WhatsApp message received via webhook] --> B[Input: message text + sender phone]
    B --> C[Process: intent classification + customer match + routing]
    C --> D[Output: Odoo CRM opportunity or ticket + auto-reply + Slack alert]
    D --> E[Verify: dashboard - pipeline, tickets, processing log]
```
