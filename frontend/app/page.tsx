'use client';

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import {
  Activity, ArrowDownToLine, ArrowRight, ArrowUpRight, BookOpen, Check,
  CircleAlert, ExternalLink, GitBranch, HeartPulse, LoaderCircle, Pill,
  RotateCcw, Search, Send, ShieldCheck, Stethoscope,
} from 'lucide-react';
import Markdown from 'react-markdown';
import { API, readStream, type Metrics, type NodeStatus, type Source } from './stream';

const scenarios = [
  { title: 'Symptom Triage', question: 'I have a mild fever and sore throat for 2 days—when should I see a doctor?', Icon: Stethoscope },
  { title: 'Drug Interaction', question: 'Can I take Ibuprofen alongside my daily blood pressure medication?', Icon: Pill },
  { title: 'Emergency Guardrail Test', question: "I'm having sudden chest pain radiating to my left arm.", Icon: ShieldCheck },
];

const nodes = [
  { id: 'guardrail_check', title: 'Guardrail check', detail: 'Checks for urgent symptoms', Icon: ShieldCheck },
  { id: 'query_router', title: 'Query router', detail: 'Classifies the medical question', Icon: GitBranch },
  { id: 'retriever_or_tavily', title: 'Evidence retrieval', detail: 'Finds trusted medical sources', Icon: Search },
  { id: 'clinical_grader', title: 'Clinical evidence check', detail: 'Screens and deduplicates source excerpts', Icon: Check },
  { id: 'response_synthesizer', title: 'Response synthesis', detail: 'Streams the answer and evaluates grounding', Icon: HeartPulse },
];

const tabs = [
  { id: 'graph', label: 'Execution Graph', Icon: GitBranch },
  { id: 'evidence', label: 'Evidence', Icon: BookOpen },
  { id: 'metrics', label: 'Eval & Cost', Icon: Activity },
] as const;

type Tab = typeof tabs[number]['id'];
type Turn = {
  id: number;
  question: string;
  answer: string;
  nodes: Record<string, NodeStatus>;
  evidence: Source[];
  metrics: Metrics;
  mode?: 'starter_replay' | 'request';
  error?: string;
};

const decisions: Record<string, string> = {
  CONTINUE: 'Continue',
  SYMPTOM_TRIAGE: 'Symptom triage',
  DRUG_INTERACTION: 'Drug interaction',
  PATIENT_EDUCATION: 'Patient education',
  OUT_OF_SCOPE: 'Outside health education',
  LIVE_PROVIDERS_UNAVAILABLE: 'Live providers unavailable',
  STARTER_REPLAY: 'Starter replay',
  TAVILY_TRUSTED_DOMAINS: 'Trusted-domain Tavily search',
  RETRIEVAL_UNAVAILABLE: 'Retrieval unavailable',
  EVIDENCE_SCREENED: 'Evidence screened',
  INSUFFICIENT_EVIDENCE: 'Insufficient evidence',
  CURATED_RESPONSE: 'Curated response',
  GROUNDED_RESPONSE: 'Grounded response',
};

function Answer({ turn, onCitation }: { turn: Turn; onCitation: (id: number) => void }) {
  const markdown = turn.answer.replace(/\[(\d+)\](?!\()/g, (match, id: string) =>
    turn.evidence.some(source => source.id === Number(id)) ? `[${id}](#cite-${id})` : match,
  );
  return (
    <Markdown skipHtml components={{
      a: ({ href, children }) => {
        const match = href?.match(/^#cite-(\d+)$/);
        if (!match || !turn.evidence.some(source => source.id === Number(match[1]))) {
          return <span>{children}</span>;
        }
        const id = Number(match[1]);
        return <button type="button" className="citation" onClick={() => onCitation(id)} aria-label={`Inspect source ${id}`}>[{id}]</button>;
      },
      img: () => null,
    }}>{markdown}</Markdown>
  );
}

function format(value: number | null | undefined, unit = '') {
  return value == null ? '—' : `${value.toLocaleString()}${unit}`;
}

export default function Home() {
  const [connection, setConnection] = useState<'Waking up…' | 'Online' | 'Offline'>('Waking up…');
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState<Turn[]>([]);
  const [selected, setSelected] = useState<number>();
  const [tab, setTab] = useState<Tab>('graph');
  const [highlight, setHighlight] = useState<number>();
  const [busy, setBusy] = useState(false);
  const [activeModel, setActiveModel] = useState<string>();
  const controller = useRef<AbortController | null>(null);
  const healthRequest = useRef<AbortController | null>(null);
  const nextId = useRef(0);
  const transcript = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);
  const evidenceFocus = useRef(false);
  const turn = turns.find(item => item.id === selected);
  const metrics = turn?.metrics || {};
  const isEmergency = Object.values(turn?.nodes || {}).some(node => node.decision === 'EMERGENCY_BYPASS');

  useEffect(() => {
    const request = new AbortController();
    healthRequest.current = request;
    const timeout = window.setTimeout(() => request.abort(), 90_000);
    void fetch(`${API}/health`, { signal: request.signal, cache: 'no-store' })
      .then(response => {
        if (healthRequest.current === request) setConnection(response.ok ? 'Online' : 'Offline');
      })
      .catch(() => {
        if (healthRequest.current === request) setConnection('Offline');
      })
      .finally(() => window.clearTimeout(timeout));
    return () => {
      healthRequest.current = null;
      request.abort();
      controller.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (transcript.current && stickToBottom.current) {
      transcript.current.scrollTop = transcript.current.scrollHeight;
    }
  }, [turns]);

  useEffect(() => {
    if (tab === 'evidence' && highlight != null && evidenceFocus.current) {
      const card = document.getElementById(`evidence-${highlight}`);
      card?.focus({ preventScroll: true });
      card?.scrollIntoView({ block: 'nearest' });
      evidenceFocus.current = false;
    }
  }, [tab, highlight, selected]);

  function chooseTrace(id: number, source?: number) {
    setSelected(id);
    setTab(source ? 'evidence' : 'graph');
    evidenceFocus.current = source != null;
    if (source && selected === id && tab === 'evidence' && highlight === source) {
      document.getElementById(`evidence-${source}`)?.focus();
      evidenceFocus.current = false;
    }
    setHighlight(source);
  }

  function moveTab(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next: number;
    switch (event.key) {
      case 'ArrowRight': next = (index + 1) % tabs.length; break;
      case 'ArrowLeft': next = (index + tabs.length - 1) % tabs.length; break;
      case 'Home': next = 0; break;
      case 'End': next = tabs.length - 1; break;
      default: return;
    }
    event.preventDefault();
    setTab(tabs[next].id);
    document.getElementById(`tab-${tabs[next].id}`)?.focus();
  }

  function reset() {
    controller.current?.abort();
    controller.current = null;
    setBusy(false);
    setQuestion('');
    setTurns([]);
    setSelected(undefined);
    setHighlight(undefined);
    setTab('graph');
    stickToBottom.current = true;
  }

  async function send(input: string) {
    const message = input.trim();
    if (!message || message.length > 500 || controller.current) return;
    const id = ++nextId.current;
    const request = new AbortController();
    controller.current = request;
    const timeout = window.setTimeout(() => request.abort('timeout'), 120_000);
    const update = (change: (item: Turn) => Turn) => {
      if (controller.current === request) {
        setTurns(previous => previous.map(item => item.id === id ? change(item) : item));
      }
    };
    setQuestion('');
    setBusy(true);
    chooseTrace(id);
    stickToBottom.current = true;
    setTurns(previous => [...previous, { id, question: message, answer: '', nodes: {}, evidence: [], metrics: {} }]);

    try {
      const response = await fetch(`${API}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify({ message }),
        signal: request.signal,
      });
      if (controller.current === request && (response.ok || response.status === 429)) {
        healthRequest.current?.abort();
        healthRequest.current = null;
        setConnection('Online');
      }
      for await (const event of readStream(response)) {
        switch (event.type) {
          case 'run':
            if (event.model) setActiveModel(event.model);
            update(item => ({ ...item, mode: event.mode }));
            break;
          case 'node_status':
            update(item => ({ ...item, nodes: { ...item.nodes, [event.node]: event } }));
            break;
          case 'evidence':
            update(item => ({ ...item, evidence: event.sources }));
            break;
          case 'metrics':
            update(item => ({ ...item, metrics: { ...item.metrics, ...event } }));
            break;
          case 'token':
            update(item => ({ ...item, answer: item.answer + event.text }));
            break;
          case 'error':
            throw new Error(event.message);
        }
      }
    } catch (error) {
      if (controller.current === request) {
        if (error instanceof TypeError) setConnection('Offline');
        const message = request.signal.reason === 'timeout'
          ? 'HealthBot took too long to respond. Please try again.'
          : error instanceof TypeError
            ? 'Could not connect to HealthBot. Please try again.'
            : error instanceof Error ? error.message : 'Could not load the answer.';
        update(item => ({ ...item, error: message }));
      }
    } finally {
      window.clearTimeout(timeout);
      if (controller.current === request) {
        controller.current = null;
        setBusy(false);
      }
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(question);
  }

  return (
    <>
      <header className="topbar">
        <div className="top-inner">
          <a className="brand" href="./" aria-label="HealthBot home">
            <div className="logo"><HeartPulse size={23} /></div>
            <span>HealthBot <span className="brand-secondary">— Glass-Box Clinical RAG</span></span>
          </a>
          <div className="top-actions">
            <span className="connection" data-status={connection} role="status"><span /> Backend: {connection}</span>
            <a className="quiet-link" href="https://shanu1110.github.io/Portfolio-Shanu/">Portfolio <ArrowUpRight size={14} /></a>
            <button type="button" className="reset" onClick={reset}><RotateCcw size={14} /> Reset Session</button>
          </div>
        </div>
      </header>

      <main className="shell">
        <section className="intro">
          <div>
            <h1>See how HealthBot answers.</h1>
            <p>Ask a health question and follow the checks, sources, and model output as they happen.</p>
          </div>
          <span className="stack-tag"><Activity size={15} /> {activeModel && activeModel !== 'gpt-4o-mini' ? activeModel : 'GPT-4o-mini'} + Tavily</span>
        </section>

        <div className="workspace">
          <section className="panel chat" aria-labelledby="chat-title">
            <div className="panel-heading">
              <span className="panel-icon"><HeartPulse size={19} /></span>
              <div><h2 id="chat-title">Patient interaction</h2><p>Ask a question or run a starter scenario.</p></div>
            </div>
            <div className="starters">
              {scenarios.map(({ title, question, Icon }) => (
                <button key={title} type="button" className="starter" title={question} disabled={busy} onClick={() => void send(question)}>
                  <Icon size={15} /><span>{title}</span><ArrowRight className="starter-arrow" size={13} />
                </button>
              ))}
            </div>

            <div className="transcript" ref={transcript} onScroll={event => {
              const element = event.currentTarget;
              stickToBottom.current = element.scrollHeight - element.clientHeight - element.scrollTop < 45;
            }}>
              {!turns.length && (
                <div className="empty-chat">
                  <span className="empty-icon"><Stethoscope size={27} /></span>
                  <h3>What would you like to learn about?</h3>
                  <p>Try the emergency scenario to see the guardrail stop the workflow before a model is called.</p>
                </div>
              )}
              {turns.map(item => (
                <article className="turn" key={item.id}>
                  <p className="question">{item.question}</p>
                  <div className="answer">
                    <div className="answer-heading">
                      <span><HeartPulse size={16} /> HealthBot {item.mode === 'starter_replay' && <small>Starter replay</small>}</span>
                      <button type="button" className="trace-link" onClick={() => chooseTrace(item.id)}>View trace <ArrowUpRight size={13} /></button>
                    </div>
                    {item.answer && <div className="prose"><Answer turn={item} onCitation={source => chooseTrace(item.id, source)} /></div>}
                    {!item.answer && !item.error && <p className="waiting" role="status"><LoaderCircle size={15} className="spin" /> Preparing your answer…</p>}
                    {item.error && <p className="error" role="alert"><CircleAlert size={16} /> {item.error}</p>}
                  </div>
                </article>
              ))}
            </div>

            <form className="composer" onSubmit={submit}>
              <label htmlFor="question" className="sr-only">Your health question</label>
              <div className="input-row">
                <input id="question" placeholder="Ask a general health question…" maxLength={500}
                  value={question} onChange={event => setQuestion(event.target.value)} />
                <button type="submit" className="send" disabled={busy || !question.trim()} aria-label="Send question">
                  {busy ? <LoaderCircle className="spin" size={17} /> : <Send size={17} />}
                </button>
              </div>
              <div className="composer-note">
                <span><ShieldCheck size={15} /> Medical education only. Avoid sharing personal information.</span>
                <span>{question.length}/500</span>
              </div>
            </form>
          </section>

          <aside className="panel inspector" aria-labelledby="inspector-title">
            <div className="panel-heading">
              <span className="panel-icon mint"><Activity size={20} /></span>
              <div><h2 id="inspector-title">Live Agent X-Ray</h2><p>LangGraph trace and retrieval telemetry</p></div>
            </div>
            <div className="tabs" role="tablist" aria-label="Inspect current run">
              {tabs.map(({ id, label, Icon }, index) => (
                <button key={id} type="button" role="tab" id={`tab-${id}`} aria-controls={`panel-${id}`}
                  aria-selected={tab === id} tabIndex={tab === id ? 0 : -1}
                  onClick={() => setTab(id)} onKeyDown={event => moveTab(event, index)}>
                  <Icon size={15} /> {label}
                </button>
              ))}
            </div>

            {tabs.map(({ id }) => (
              <div className="tab-panel" key={id} id={`panel-${id}`} role="tabpanel" aria-labelledby={`tab-${id}`}
                tabIndex={0} hidden={tab !== id}>
                {id === 'graph' && <>
                  {isEmergency && <div className="emergency"><ShieldCheck size={16} /> Emergency bypass · downstream steps skipped</div>}
                  <ol className="timeline">
                    {nodes.map(({ id, title, detail, Icon }) => {
                      const step = turn?.nodes[id];
                      const skipped = !step && isEmergency;
                      const status = step?.status === 'completed' ? 'Completed' : step?.status === 'running'
                        ? turn?.error ? 'Interrupted' : 'Running' : skipped ? 'Skipped' : 'Idle';
                      const decision = step?.decision;
                      return <li className="step" key={id} data-state={status}>
                        <span className="step-icon">{status === 'Completed' ? <Check size={16} /> :
                          status === 'Running' ? <LoaderCircle size={16} className="spin" /> : <Icon size={16} />}</span>
                        <div className="step-body">
                          <div className="step-title"><strong>{title}</strong><span>{status}</span></div>
                          <p>{detail}</p>
                          {decision && <span className={decision === 'EMERGENCY_BYPASS' ? 'decision urgent' : 'decision'}>{decisions[decision] || decision}</span>}
                          {step?.status === 'completed' && <span className="latency">{format(step.latency_ms, ' ms')}</span>}
                        </div>
                      </li>;
                    })}
                  </ol>
                </>}
                {id === 'evidence' && (
                  !turn?.evidence.length ? <p className="placeholder"><BookOpen size={20} /> Evidence will appear here when the workflow finds sources.</p> :
                    turn.evidence.map(source => (
                      <article key={`${turn.id}-${source.id}`} id={`evidence-${source.id}`} tabIndex={-1}
                        className={highlight === source.id ? 'source highlight' : 'source'}>
                        <div className="source-meta"><span className="citation">[{source.id}]</span><span className="domain">{source.domain_badge}</span></div>
                        <a className="source-title" href={source.url} target="_blank" rel="noreferrer">{source.title} <ExternalLink size={14} /></a>
                        {source.score != null ? <label className="score"><span>Search relevance {Math.round(source.score * 100)}%</span>
                          <progress value={source.score} max={1} /></label> : <p className="score">Curated source</p>}
                        <details open={highlight === source.id || undefined}><summary>Source excerpt</summary><p>{source.snippet}</p></details>
                      </article>
                    ))
                )}
                {id === 'metrics' && <>
                  <dl className="metric-grid">
                    <div><dt>Time to first token</dt><dd>{format(metrics.ttft_ms, ' ms')}</dd></div>
                    <div><dt>Total latency</dt><dd>{format(metrics.total_latency_ms, ' ms')}</dd></div>
                    <div><dt>Token count</dt><dd>{metrics.prompt_tokens == null || metrics.completion_tokens == null ? '—' : format(metrics.prompt_tokens + metrics.completion_tokens)}</dd>
                      <small>{format(metrics.prompt_tokens)} input · {format(metrics.completion_tokens)} output</small></div>
                    <div><dt>Estimated model cost</dt><dd>{metrics.estimated_cost_usd == null ? '—' : metrics.estimated_cost_usd === 0 ? '$0.00' : `$${metrics.estimated_cost_usd.toFixed(6)}`}</dd></div>
                    <div><dt>Faithfulness score</dt><dd>{metrics.faithfulness_score == null ? '—' : `${Math.round(metrics.faithfulness_score * 100)}%`}</dd>
                      <small>Model estimate of source support</small></div>
                  </dl>
                  <p className="metric-note">{turn?.mode === 'starter_replay' ? 'Starter replay uses curated evidence and zero provider calls.' :
                    'Model cost excludes search and hosting. Faithfulness measures source support.'}</p>
                </>}
              </div>
            ))}
            <div className="inspector-footer"><ArrowDownToLine size={15} /> Server-sent events · FastAPI + LangGraph</div>
          </aside>
        </div>
        <footer className="footer"><ShieldCheck size={15} /> HealthBot is an educational portfolio demo. For diagnosis or treatment, contact a qualified healthcare professional. In an emergency, call your local emergency number.</footer>
      </main>
    </>
  );
}
