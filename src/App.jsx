import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const SAMPLES = {
  "Bakery": "I need a modern website for my bakery. Add online ordering, but no online payment. Keep it simple and finish ASAP. I'll send the photos.",
  "Clothing shop": "Build a modern e-commerce website for my clothing business. Keep it simple and finish quickly.",
  "College fest app": "We need an app for our college fest with registration and a gallery. Students pay a fee. Make it attractive. I don't need login.",
};
const COLOR = { Confirmed: "#166534", Unclear: "#7A5200", Missing: "#B3261E", Proposed: "#4B5575", Matched: "#166534", Excluded: "#4B5575" };
const load = () => { try { return JSON.parse(localStorage.getItem("briefready")) || {}; } catch { return {}; } };

async function post(path, body) {
  const res = await fetch("/api/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.");
  return data;
}

const Tag = ({ s }) => <b className="tag" style={{ color: COLOR[s] }}>{s}</b>;

function Copy({ label, text }) {
  const [note, setNote] = useState("");
  const copy = () => navigator.clipboard.writeText(text).then(() => setNote("Copied"), () => setNote("Copy failed. Select the text instead."));
  return <span><button className="btn" onClick={copy}>{label}</button> <span role="status">{note}</span></span>;
}

function Paper({ text, items, active }) {
  const quotes = items.filter(i => i.quote && i.source !== "client reply").sort((a, b) => b.quote.length - a.quote.length);
  if (!quotes.length) return <div className="paper">{text}</div>;
  const esc = q => q.trim().split(/\s+/).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+");
  const parts = text.split(new RegExp(`(${quotes.map(i => esc(i.quote)).join("|")})`, "i" + "g"));
  return <div className="paper">{parts.map((p, n) => {
    const hit = quotes.find(i => new RegExp(`^${esc(i.quote)}$`, "i").test(p));
    return hit ? <mark key={n} style={{ background: { Confirmed: "#B8F2C4", Excluded: "#D5D9E4" }[hit.status] || "#FFE45C", outline: active === hit.title ? "3px solid #B3261E" : "none" }}>{p}</mark> : p;
  })}</div>;
}

function App() {
  const [saved] = useState(load);
  const [text, setText] = useState(saved.text || ""), [plan, setPlan] = useState(saved.plan || "");
  const [result, setResult] = useState(saved.result?.overlooked ? saved.result : null), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [tab, setTab] = useState("Review"), [active, setActive] = useState("");
  const [edits, setEdits] = useState(saved.edits || {}), [list, setList] = useState(saved.list || []);
  const [replies, setReplies] = useState(saved.replies || {}), [draft, setDraft] = useState({});
  const [fixed, setFixed] = useState(saved.fixed || {});
  useEffect(() => { try { localStorage.setItem("briefready", JSON.stringify({ text, plan, result, edits, list, replies, fixed })); } catch {} }, [text, plan, result, edits, list, replies, fixed]);
  const [quote, setQuote] = useState(""), [checked, setChecked] = useState(null);
  const body = () => ({ request: text, plan: plan.split("\n").filter(Boolean) });
  const toList = r => r.items.filter(i => i.status === "Confirmed").map(i => i.title);

  async function run(job) {
    setBusy(true); setError("");
    try { await job(); } catch (e) { setError(e.message === "Failed to fetch" ? "No connection. Check your internet and try again." : e.message); }
    setBusy(false);
  }
  const analyse = () => run(async () => {
    const r = await post("analyse", body());
    setResult(r); setEdits({}); setReplies({}); setDraft({}); setFixed({}); setChecked(null); setTab("Review");
    setList(toList(r).map(t => ({ t, done: false })));
  });
  const record = key => run(async () => {
    const next = { ...replies, [key]: draft[key] };
    const r = await post("reply", { ...body(), replies: next, candidates: result.candidates });
    setResult(r); setReplies(next);
    setList(old => [...old, ...toList(r).filter(t => !old.some(x => x.t === t)).map(t => ({ t, done: false }))]);
  });

  if (!result) return <main className="wrap grid md:grid-cols-2 gap-10 items-start">
    <div><p className="brand">BriefReady</p><h1>Know what was agreed before you start building.</h1>
      <p className="lead">Paste a client’s message. See what they really said, what they ruled out and what you still need to ask.</p>
      <ol className="steps"><li>Paste the message</li><li>Ask the open questions</li><li>Record replies and copy the brief</li></ol></div>
    <div><textarea className="paper w-full" rows="6" maxLength="4000" aria-label="Client's message" placeholder="Paste your client's message here" value={text} onChange={e => setText(e.target.value)} />
      <div className="flex flex-wrap gap-2 mt-3 items-center">Try a sample:{Object.entries(SAMPLES).map(([n, v]) => <button key={n} className="btn" onClick={() => setText(v)}>{n} sample</button>)}</div>
      <label className="block mt-4">Your planned scope (optional, one item per line)<textarea className="field" rows="3" value={plan} onChange={e => setPlan(e.target.value)} /></label>
      <p className="text-sm my-3">Remove names and private details. Your text is sent to an AI service, which may use it to improve its products. Your draft is saved in this browser.</p>
      <button className="btn pri w-full" disabled={busy || !text.trim()} onClick={analyse}>{busy ? "Reviewing…" : "Review this request"}</button>
      {error && <p role="alert" className="mt-3 text-red-700">{error}</p>}</div></main>;

  const value = i => edits[i.title] ?? i.title;
  const open = [...result.items.filter(i => i.status === "Unclear").map(i => ({ key: i.title, q: i.question, impact: i.impact, why: i.why + " Affects " + i.impact.join(", ") })),
    ...result.missing.map(m => ({ key: m.topic, q: m.question, impact: m.impact, why: "Affects " + m.impact.join(", ") }))];
  const level = o => o.impact.length >= 3 ? "High" : "Medium";
  open.sort((a, b) => b.impact.length - a.impact.length);
  const said = re => result.items.filter(i => re.test(i.title + " " + i.quote)).map(i => `${value(i)} [${i.status}]`).join("; ") || "To be confirmed";
  const sections = [["Constraints (time, budget)", said(/deadline|date|quick|soon|days|week|budget|₹/i)], ["Responsibilities", said(/photo|content|provide|send|supply/i)], ["Definition of done", said(/done|approv|sign.?off/i)]];
  const brief = ["PROJECT BRIEF", "Client's message: " + text, ...result.items.map(i => `[${i.status}] ${value(i)}${i.sentence ? ` (client: "${i.sentence}")` : ""}`), ...result.missing.map(m => `[Missing] ${m.question}`), ...sections.map(([h, v]) => `${h}: ${v}`)].join("\n");
  const message = "Hi! Before I start, could you confirm:\n" + open.map((o, n) => `${n + 1}. ${o.q}`).join("\n");

  return <main className="wrap">
    <header className="flex justify-between items-center"><p className="brand">BriefReady</p><button className="btn" onClick={() => { setResult(null); setText(""); setPlan(""); setList([]); setEdits({}); setReplies({}); setFixed({}); }}>New request</button></header>
    <section className="verdict">
      <p className={"stamp " + (result.ready ? "go" : "")}>{result.ready ? "Ready to start" : "Not ready to start"}</p>
      <div className="grow"><p>{result.agreed} of {result.total} points are settled.</p><progress aria-label="Points settled" max={result.total || 1} value={result.agreed} /></div>
      {!result.ready && <button className="btn mt-3" onClick={() => setTab("Questions")}>Next: ask the client {open.length} questions</button>}
      {result.source === "rules" && <p>The AI service was unavailable, so this is a basic rules-only review. Check it carefully.</p>}
    </section>
    <nav className="flex flex-wrap gap-3 my-4">{["Review", "Gap Check", "Brief", "Questions"].map(t => <button key={t} className={"btn " + (tab === t ? "pri" : "")} onClick={() => setTab(t)}>{t}</button>)}</nav>
    {error && <p role="alert" className="text-red-700">{error}</p>}

    {tab === "Review" && <div className="grid md:grid-cols-2 gap-8"><div><Paper text={text} items={result.items} active={active} />
      <h2>Test a quote</h2><input className="field" aria-label="Quote to test" value={quote} onChange={e => { setQuote(e.target.value); setChecked(null); }} />
      <button className="btn mt-3" disabled={!quote.trim()} onClick={() => run(async () => setChecked(await post("check", { request: text, quote })))}>Check quote</button>
      {checked && <p className="mt-2">{checked.sentence ? `Found in: “${checked.sentence}”` : "Not found in the client's message. It cannot be Confirmed."}</p>}</div>
      <div>{result.items.map(i => <button key={i.title} className="card block w-full text-left" onClick={() => setActive(i.title)}>
        <Tag s={i.status} /> <b>{i.title}</b><br />{i.why}{i.sentence && <><br /><i>“{i.sentence}”</i></>}</button>)}
        {result.missing.map(m => <div key={m.topic} className="card"><Tag s="Missing" /> {m.question}<br /><small>Could affect: {m.impact.join(", ")}</small></div>)}</div></div>}

    {tab === "Gap Check" && <div>{!result.plan.length && <p>Add your planned scope on the first screen to compare it.</p>}
      {!!result.overlooked.length && <div className="card"><b>Asked by the client but missing from your plan:</b> {result.overlooked.join(", ")}</div>}
      {result.plan.map((p, n) => { const st = fixed[n] || p.status; return <div key={n} className="card flex flex-wrap gap-3 items-center"><Tag s={st} /> {p.item}{st === "Proposed" && ": needs the client's approval."}{fixed[n] && <small>User edited</small>}
        <button className="btn" onClick={() => setFixed({ ...fixed, [n]: st === "Matched" ? "Proposed" : "Matched" })}>Mark as {st === "Matched" ? "Proposed" : "Matched"}</button></div>; })}
      {!!result.plan.length && <><h2>Still unanswered by the client</h2>{result.missing.map(m => <div key={m.topic} className="card">{m.question}</div>)}</>}</div>}

    {tab === "Brief" && <div className="grid md:grid-cols-2 gap-8"><div><h2>Editable brief</h2>
      {result.items.map(i => <label key={i.title} className="card block"><Tag s={i.status} /> {edits[i.title] !== undefined && <small>User edited (not client approval)</small>}
        <input className="field" value={value(i)} onChange={e => setEdits({ ...edits, [i.title]: e.target.value })} />{i.sentence && <small><i>Client: “{i.sentence}”</i></small>}</label>)}
      {sections.map(([h, v]) => <div key={h} className="card"><b>{h}</b><br />{v}</div>)}
      <div className="mt-4"><Copy label="Copy brief" text={brief} /> <button className="btn" onClick={() => window.print()}>Print or save as PDF</button></div></div>
      <div><h2>Deliverables checklist</h2>{list.map((c, n) => <div key={n} className="card flex gap-2">
        <input type="checkbox" aria-label="Done" checked={c.done} onChange={() => setList(list.map((x, k) => k === n ? { ...x, done: !x.done } : x))} />
        <input className="field" aria-label="Deliverable" value={c.t} onChange={e => setList(list.map((x, k) => k === n ? { ...x, t: e.target.value } : x))} />
        <button aria-label="Delete item" onClick={() => setList(list.filter((_, k) => k !== n))}>✕</button></div>)}
        <div className="flex flex-wrap gap-3 mt-4"><button className="btn" onClick={() => setList([...list, { t: "", done: false }])}>Add item</button>
          <Copy label="Copy checklist" text={list.map(c => `[${c.done ? "x" : " "}] ${c.t}`).join("\n")} /></div></div></div>}

    {tab === "Questions" && <div>{open.map(o => <div key={o.key} className="card"><small><b style={{ color: level(o) === "High" ? "#B3261E" : "#7A5200" }}>{level(o)} priority</b></small><br /><b>{o.q}</b><br /><small>{o.why}</small>
      <div className="flex gap-3 mt-2"><input className="field" aria-label={"Client's answer: " + o.q} placeholder="Record the client's answer" value={draft[o.key] || ""} onChange={e => setDraft({ ...draft, [o.key]: e.target.value })} />
        <button className="btn" disabled={busy || !draft[o.key]?.trim()} onClick={() => record(o.key)}>Record</button></div></div>)}
      {open.length ? <><h2>Ready-to-send reply</h2><div className="paper">{message}</div><div className="mt-4"><Copy label="Copy reply" text={message} /> <a className="btn" target="_blank" rel="noreferrer" href={"https://wa.me/?text=" + encodeURIComponent(message)}>Send on WhatsApp</a></div></> : <p>Nothing left to ask.</p>}</div>}
  </main>;
}
createRoot(document.getElementById("root")).render(<App />);
