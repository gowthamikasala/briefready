"""BriefReady rules engine. The AI may propose items; only this code assigns a status."""
import re

VAGUE = ["modern", "simple", "quickly", "soon", "asap", "beautiful", "attractive",
         "professional", "affordable", "user-friendly", "nice", "good", "complete"]
HEDGE = r"\b(not|no|don['’]?t|never|without|maybe|might|perhaps|possibly|if)\b"
INJECTION = r"ignore (all |any |the )?(previous |above |your )?instructions|mark (every|all|everything)"
FEATURES = ["e-commerce website", "portfolio website", "website", "mobile app", "app",
            "contact page", "contact form", "gallery", "login", "online payments", "registration"]
# topic: (words showing the request settles it, question, affected work)
TOPICS = {
    "payments": (r"pay|checkout|upi", "Should people pay online?",
                 ["checkout", "payment setup", "failed-payment testing", "order confirmation"]),
    "pages": (r"\bpages?\b|screens?", "Which pages or screens do you need?",
              ["design", "build", "testing"]),
    "deadline": (r"\d{1,2}(st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|within \d+",
                 "What exact date do you need it by?", ["schedule", "scope"]),
    "content": (r"photos?|images?|content|descriptions?", "Who will provide photos and text?",
                ["page layout", "launch"]),
    "budget": (r"budget|₹|\$|\brs\.?\s?\d", "What is your budget?", ["scope"]),
    "done": (r"done when|approv|sign.?off", "Who approves it, and what counts as finished?",
             ["acceptance"]),
}
SELLING = r"e-?commerce|\bshop\b|store|sell|order|ticket|fee"

def _pattern(text):
    words = r"\s+".join(map(re.escape, text.split()))
    return rf"(?<!\w){words}(?!\w)"

def sentences(request):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", request) if s.strip()]

def find_evidence(request, quote):
    """Return the sentence holding the exact quote (case and spacing ignored), else None."""
    if not quote.strip():
        return None
    for s in sentences(request):
        if not re.search(INJECTION, s, re.I) and re.search(_pattern(quote), s, re.I):
            return s
    return None

def classify(request, title, quote):
    sentence = find_evidence(request, quote)
    if sentence is None:
        status, why = "Unclear", "The quote was not found in the request."
    elif re.search(HEDGE, sentence, re.I):
        status, why = "Unclear", "The sentence has a 'not' or 'maybe'. Check the meaning."
    elif any(re.search(_pattern(v), quote, re.I) for v in VAGUE):
        status, why = "Unclear", "This wording is open to interpretation."
    else:
        status, why = "Confirmed", "The client's exact words were found."
    return {"title": title, "quote": quote if sentence else "", "sentence": sentence or "",
            "status": status, "why": why}

def rule_candidates(request):
    """Fallback used when the AI service is unavailable."""
    found, taken = [], []
    for term in FEATURES + VAGUE:
        for m in re.finditer(_pattern(term), request, re.I):
            if not any(m.start() < end and start < m.end() for start, end in taken):
                taken.append(m.span())
                found.append({"title": m.group().capitalize(), "quote": m.group()})
                break
    return found

def missing(request):
    clean = " ".join(s for s in sentences(request) if not re.search(INJECTION, s, re.I))
    out = []
    for topic, (settled, question, impact) in TOPICS.items():
        if topic == "payments" and not re.search(SELLING, clean, re.I):
            continue
        if not re.search(settled, clean, re.I):
            out.append({"topic": topic, "status": "Missing", "question": question, "impact": impact})
    return sorted(out, key=lambda m: -len(m["impact"]))

def gap_check(request, plan):
    """A planned line is Matched only if the client's words support the whole line."""
    return [{"item": p, "status": "Matched" if classify(request, p, p)["status"] == "Confirmed"
             else "Proposed"} for p in (x.strip() for x in plan) if p]

def analyse(request, candidates=None, plan=()):
    used_ai = candidates is not None
    items = [classify(request, c["title"], c["quote"])
             for c in (candidates if used_ai else rule_candidates(request))]
    gaps = missing(request)
    confirmed = sum(i["status"] == "Confirmed" for i in items)
    unclear = len(items) - confirmed
    return {"items": items, "missing": gaps, "plan": gap_check(request, plan),
            "source": "ai" if used_ai else "rules",
            "agreed": confirmed, "total": confirmed + unclear + len(gaps),
            "ready": not unclear and not gaps}

def record_reply(result, key, reply):
    """Apply a client's later answer to one open item (by title or topic)."""
    reply = reply.strip()
    target = next((i for i in result["items"] if i["title"] == key), None)
    gap = next((m for m in result["missing"] if m["topic"] == key), None)
    if not reply or not (target or gap):
        return result
    if gap:
        result["missing"].remove(gap)
        target = {"title": key.capitalize()}
        result["items"].append(target)
    unsure = re.search(r"\b(maybe|might|perhaps|possibly|not sure|don['’]?t know)\b", reply, re.I)
    target.update(quote=reply, sentence=reply, source="client reply",
                  status="Unclear" if unsure else "Confirmed",
                  why="The reply is still unsure." if unsure else "Recorded client reply.")
    result["agreed"] = sum(i["status"] == "Confirmed" for i in result["items"])
    result["total"] = len(result["items"]) + len(result["missing"])
    result["ready"] = result["agreed"] == result["total"]
    return result

def tidy(request, found):
    """Split leading vague adjectives from the thing asked for, and drop double counts."""
    lead = r"^(?:(?:a|an|the)\s+)?(?:(?:%s)[\s,]+(?:and\s+)?)+" % "|".join(VAGUE)
    out = []
    for c in found:
        quote = re.sub(lead, "", c["quote"], flags=re.I).strip()
        title = re.sub(lead, "", c["title"], flags=re.I).strip()
        if quote and title:
            out.append({"title": title[0].upper() + title[1:], "quote": quote})
    for c in rule_candidates(request):
        word = c["quote"].lower()
        if word in VAGUE and not any(re.search(_pattern(word), o["quote"], re.I) for o in out):
            out.append(c)
    return list({o["quote"].lower(): o for o in out}.values())
