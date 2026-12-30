"""Templates library: ready business texts the engines can run or users can copy."""
TEMPLATES = [
    {"id": "support-apology", "name": "Support apology + fix", "type": "support",
     "text": "Hello,\n\nI'm sorry for the trouble with {issue}. Here is what I have done: {action}. You should see the result by {when}. If it is not resolved by then, reply here and I will escalate it personally.\n\nKind regards,\n{name}"},
    {"id": "refund-confirmation", "name": "Refund confirmation", "type": "support",
     "text": "Hello,\n\nYour refund of {amount} has been approved and sent back to your original payment method. Banks usually take 3-5 business days to show it. Your reference is {reference}.\n\nThank you for your patience,\n{name}"},
    {"id": "meeting-invite", "name": "Meeting invitation", "type": "meeting",
     "text": "Hello team,\n\nI would like to invite you to a meeting on {date} at {time} to decide {topic}. Agenda: context (5 min), options (15 min), decision and owners (10 min). Please read {material} beforehand.\n\nKind regards,\n{name}"},
    {"id": "project-update", "name": "Project status update", "type": "email",
     "text": "Hello,\n\nQuick update on {project}: completed {done}; in progress {doing}; next milestone {next} by {date}. One risk to flag: {risk}. No action needed from you unless you disagree with the direction.\n\nBest,\n{name}"},
    {"id": "caption-launch", "name": "Launch caption", "type": "instagram",
     "text": "It is live. {product} — built slowly, tested honestly, ready now. {one_line_promise}. Link in bio. Tell me what you try first."},
    {"id": "caption-behind", "name": "Behind-the-scenes caption", "type": "instagram",
     "text": "Behind the scenes: {process}. The part nobody posts is usually the part that matters. {detail}."},
    {"id": "follow-up-nudge", "name": "Polite follow-up nudge", "type": "email",
     "text": "Hello {name},\n\nJust following up on {topic} from {date}. Happy to answer questions or adjust the proposal — a short reply is enough to keep things moving.\n\nKind regards"},
    {"id": "invoice-reminder", "name": "Invoice reminder", "type": "email",
     "text": "Hello,\n\nA friendly reminder that invoice {number} for {amount} was due on {date}. If payment is already on its way, please ignore this. Otherwise, I would appreciate settlement this week.\n\nThank you,\n{name}"},
]
