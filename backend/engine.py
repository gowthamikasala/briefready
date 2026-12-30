"""BriefReady rules engine. The AI may propose items; only this code assigns a status."""
import re

VAGUE = ["modern", "simple", "quickly", "soon", "asap", "beautiful", "attractive",
         "professional", "affordable", "user-friendly", "nice", "good", "complete"]
HEDGE = r"\b(not|no|don['’]?t|never|without|maybe|might|perhaps|possibly|if)\b"
INJECTION = r"ignore (all |any |the )?(previous |above |your )?instructions|mark (every|all|everything)"
FEATURES = ["e-commerce website", "portfolio website", "website", "mobile app", "app",
            "online ordering", "online payment", "contact page", "contact form", "gallery", "login", "online payments", "registration"]
# topic: (words showing the request settles it, question, affected work)
TOPICS = {
    "payments": (r"pay|checkout|upi", "Should people pay online?",
                 ["checkout", "payment setup", "failed-payment testing", "order confirmation"]),
    "pages": (r"\bpages?\b|screens?", "Which pages or screens do you need?",
              ["design", "build", "testing"]),
    "deadline": (r"\b\d{1,2}(st|nd|rd|th)?\s+(of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
                 r"|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}\b"
                 r"|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(in|within)\s+\d+\s+(day|week|month)s?\b",
                 "What exact date do you need it by?", ["schedule", "scope"]),
    "content": (r"photos?|images?|content|descriptions?", "Who will provide photos and text?",
                ["page layout", "launch"]),
    "budget": (r"budget|₹|\$|\brs\.?\s?\d|\binr\b|\d\s*(rupees|usd)\b", "What is your budget?", ["scope"]),
    "done": (r"done when|approv|sign.?off", "Who approves it, and what counts as finished?",
             ["acceptance"]),
}
SELLING = r"e-?commerce|\bshop\b|store|sell|order|ticket|fee"

UNSURE = r"\b(maybe|might|perhaps|possibly|if|not sure|not only|don['’]?t know)\b"
NEGATED = r"\b(no|without|(don['’]?t|do not|does not|doesn['’]?t)\s+(need|want|add|include))(\s+(a|an|any|the))?\s*$"
VAGUE_Q = {"modern": "What does “modern” mean to you? Please share two websites you like.",
           "simple": "What should “simple” leave out? Name the must-have features.",
           "asap": "Which exact date does “ASAP” mean?", "quickly": "Which exact date does “quickly” mean?",
           "soon": "Which exact date does “soon” mean?"}
IMPACT = {"modern": ["design", "approval"], "simple": ["scope", "design"],
          "asap": ["schedule", "scope"], "quickly": ["schedule", "scope"], "soon": ["schedule", "scope"]}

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
    status, why = "Confirmed", "The client's exact words were found."
    if sentence is None:
        status, why = "Unclear", "The quote was not found in the request."
    else:
        clause = next((c for c in re.split(r"[,;]|\bbut\b", sentence, flags=re.I)
                       if re.search(_pattern(quote), c, re.I)), sentence)
        before = clause[:re.search(_pattern(quote), clause, re.I).start()]
        if re.search(UNSURE, sentence, re.I):
            status, why = "Unclear", "The client sounds unsure. Check the meaning."
        elif re.search(NEGATED, before, re.I) or re.match(r"no\s", quote, re.I):
            status, why = "Excluded", "The client said this is not wanted."
        elif re.search(HEDGE, clause, re.I):
            status, why = "Unclear", "This part has a 'not' or 'never'. Check the meaning."
        elif any(re.search(_pattern(v), quote, re.I) for v in VAGUE):
            status, why = "Unclear", "This wording is open to interpretation."
    word = next((v for v in VAGUE if re.search(_pattern(v), quote, re.I)), "")
    return {"title": title, "quote": quote if sentence else "", "sentence": sentence or "",
            "status": status, "why": why,
            "question": VAGUE_Q.get(word, f"What exactly do you mean by “{quote}”?"),
            "impact": IMPACT.get(word, ["scope", "build", "testing"])}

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
    out = []
    for p in (x.strip() for x in plan):
        if not p:
            continue
        forms = [p, p + "s"] + ([p[:-1]] if p.lower().endswith("s") else [])
        found = [classify(request, p, f)["status"] for f in forms]
        status = "Matched" if "Confirmed" in found else "Excluded" if "Excluded" in found else "Proposed"
        out.append({"item": p, "status": status})
    return out

SETTLED = ("Confirmed", "Excluded")

def score(result):
    result["agreed"] = sum(i["status"] in SETTLED for i in result["items"])
    result["total"] = len(result["items"]) + len(result["missing"])
    result["ready"] = result["total"] > 0 and result["agreed"] == result["total"]
    planned = [p["item"].lower().rstrip("s") for p in result["plan"]]
    result["overlooked"] = [i["title"] for i in result["items"] if planned and i["status"] == "Confirmed"
                            and not any(p in i["quote"].lower() or i["quote"].lower().rstrip("s") in p for p in planned)]
    return result

def analyse(request, candidates=None, plan=()):
    used_ai = candidates is not None
    items, titles = [], set()
    for c in (candidates if used_ai else rule_candidates(request)):
        title = c["title"] if c["title"] not in titles else f'{c["title"]} ({c["quote"]})'[:80]
        if title not in titles:
            titles.add(title)
            items.append(classify(request, title, c["quote"]))
    return score({"items": items, "missing": missing(request), "plan": gap_check(request, plan),
                  "source": "ai" if used_ai else "rules"})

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
    unsure = (len(reply) < 2 and not reply.isdigit()) or re.search(
        r"\b(maybe|might|perhaps|possibly|not sure|not yet|not decided|no idea|tbd|later|will (tell|confirm|let)"
        r"|let me|(don['’]?t|do not) (know|have))\b|^[\W_]+$", reply, re.I)
    target.update(quote=reply, sentence=reply, source="client reply",
                  status="Unclear" if unsure else "Confirmed",
                  why="The reply does not settle this yet." if unsure else "Recorded client reply.",
                  question=f"Can you give a definite answer on {target['title'].lower()}?",
                  impact=(gap or target).get("impact", ["scope"]))
    return score(result)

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
