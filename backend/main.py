import time
from collections import defaultdict
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
import ai, engine

app = FastAPI(title="BriefReady")
hits = defaultdict(list)  # per server instance only: a basic guard, not full protection

class AnalyseIn(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    plan: list[str] = Field(default_factory=list, max_length=30)

class ReplyIn(AnalyseIn):
    replies: dict[str, str] = Field(max_length=30)
    candidates: list[ai.Candidate] | None = Field(default=None, max_length=40)

def build(data, candidates):
    result = engine.analyse(data.request, candidates, data.plan)
    result["candidates"] = candidates
    return result

@app.post("/api/analyse")
def analyse(data: AnalyseIn, http: Request):
    if not data.request.strip():
        raise HTTPException(422, "Paste the client's message first.")
    ip, now = http.client.host if http.client else "?", time.time()
    hits[ip] = [t for t in hits[ip] if now - t < 60]
    if len(hits[ip]) >= 10:
        raise HTTPException(429, "Too many requests. Wait a minute and try again.")
    hits[ip].append(now)
    found = ai.extract(data.request)
    if found:  # vague words are always checked by our own rules too
        seen = {c["quote"].lower() for c in found}
        found += [c for c in engine.rule_candidates(data.request)
                  if c["quote"].lower() in engine.VAGUE and c["quote"].lower() not in seen]
    return build(data, found)

@app.post("/api/reply")
def reply(data: ReplyIn):
    candidates = [c.model_dump() for c in data.candidates] if data.candidates else None
    result = build(data, candidates)
    for key, text in data.replies.items():
        engine.record_reply(result, key, text[:500])
    return result

class CheckIn(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    quote: str = Field(min_length=1, max_length=300)

@app.post("/api/check")
def check(data: CheckIn):
    return {"sentence": engine.find_evidence(data.request, data.quote)}
