import os
import json
from flask import Flask, render_template, request, jsonify, redirect

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-me-in-production')

ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', '')
PORTAL_URL        = os.environ.get('PORTAL_URL', '#')

DESTINATIONS = [
    {"name": "Services",                "url": "https://huttonpropertymanagement.com/services-and-basic-job-description/", "description": "Strata management services and what Hutton provides"},
    {"name": "FAQ",                     "url": "https://huttonpropertymanagement.com/frequently-asked-questions/",         "description": "Frequently asked questions about strata living"},
    {"name": "Contact",                 "url": "https://huttonpropertymanagement.com/contact/",                            "description": "Contact Hutton — phone, email, office hours, address"},
    {"name": "Maintenance Request",     "url": "https://huttonpropertymanagement.com/strata-request-maintenance-form/",    "description": "Submit a maintenance or repair request"},
    {"name": "Owner Registration",      "url": "https://huttonpropertymanagement.com/owner-registration-form/",            "description": "Register as a new strata owner"},
    {"name": "Bylaw Complaint",         "url": "https://huttonpropertymanagement.com/bylaw-and-or-rule-violation-complaint-form/", "description": "File a bylaw or rule violation complaint"},
    {"name": "Pre-Authorized Debit",    "url": "https://huttonpropertymanagement.com/pre-authorized-debit-form/",          "description": "Set up automatic strata fee payments"},
    {"name": "Realtor Document Request","url": "https://huttonpropertymanagement.com/realtor-information-request/",        "description": "Realtors requesting Form B or strata documents"},
    {"name": "Legal Document Request",  "url": "https://huttonpropertymanagement.com/legal-information-request-form/",     "description": "Request Form F/B for legal or ownership changes"},
    {"name": "Form K",                  "url": "https://huttonpropertymanagement.com/form-k/",                             "description": "Submit Form K — tenant notification"},
    {"name": "Strata Documents Request","url": "https://huttonpropertymanagement.com/request-for-strata-documents-form/",  "description": "Request general strata corporation documents"},
    {"name": "Client Portal",           "url": PORTAL_URL,                                                                  "description": "Owner and staff login to access strata documents"},
]

@app.route('/')
def home():
    return render_template('home.html', portal_url=PORTAL_URL)

@app.route('/ask', methods=['POST'])
def ask():
    query = request.json.get('query', '').strip()
    if not query:
        return jsonify({'error': 'No query'}), 400
    if ANTHROPIC_API_KEY:
        return _ai_route(query)
    return _fallback_route(query)

def _ai_route(query):
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        caps = "\n".join(f"- {d['name']}: {d['description']} → {d['url']}" for d in DESTINATIONS)
        system = f"""You are the assistant for Hutton, a strata property management company in Victoria, BC.
Direct visitors to the right page based on what they need.

Available pages:
{caps}

Reply with JSON only:
{{"message": "One short friendly sentence.", "destination_name": "Name", "url": "exact URL", "confidence": "high|medium|low"}}

If unrelated to strata or Hutton, reply:
{{"message": "I can help with strata questions, forms, documents, and getting in touch with Hutton. What do you need?", "destination_name": null, "url": null, "confidence": "low"}}"""

        r = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=200,
            system=system,
            messages=[{"role": "user", "content": query}]
        )
        return jsonify(json.loads(r.content[0].text))
    except Exception as e:
        app.logger.warning(f"AI routing failed: {e}")
        return _fallback_route(query)

def _fallback_route(query):
    q = query.lower()
    keywords = {
        "maintenance": "Maintenance Request", "repair": "Maintenance Request", "broken": "Maintenance Request", "fix": "Maintenance Request",
        "complaint": "Bylaw Complaint", "bylaw": "Bylaw Complaint", "noise": "Bylaw Complaint", "neighbour": "Bylaw Complaint", "violation": "Bylaw Complaint",
        "register": "Owner Registration", "new owner": "Owner Registration", "registration": "Owner Registration",
        "payment": "Pre-Authorized Debit", "debit": "Pre-Authorized Debit", "fees": "Pre-Authorized Debit", "pay": "Pre-Authorized Debit",
        "realtor": "Realtor Document Request", "form b": "Realtor Document Request", "selling": "Realtor Document Request",
        "legal": "Legal Document Request", "form f": "Legal Document Request", "lawyer": "Legal Document Request",
        "form k": "Form K", "tenant": "Form K", "renting": "Form K",
        "document": "Strata Documents Request", "minutes": "Strata Documents Request", "strata documents": "Strata Documents Request",
        "contact": "Contact", "phone": "Contact", "email": "Contact", "hours": "Contact", "office": "Contact",
        "faq": "FAQ", "question": "FAQ", "how do i": "FAQ",
        "service": "Services", "manage": "Services", "what do you": "Services",
        "portal": "Client Portal", "login": "Client Portal", "sign in": "Client Portal",
    }
    dest_map = {d['name']: d for d in DESTINATIONS}
    best, best_score = None, 0
    for kw, name in keywords.items():
        if kw in q and name in dest_map:
            score = len(kw)
            if score > best_score:
                best_score = score
                best = dest_map[name]
    if best:
        return jsonify({"message": f"Here's where you need to go.", "destination_name": best['name'], "url": best['url'], "confidence": "medium"})
    return jsonify({"message": "I can help with strata questions, forms, documents, and getting in touch with Hutton. What do you need?", "destination_name": None, "url": None, "confidence": "low"})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
