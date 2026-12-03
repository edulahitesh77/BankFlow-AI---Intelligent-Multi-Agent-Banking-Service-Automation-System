import React, { useState, useEffect } from "react";
import { BookOpen, Database, Lock, Play } from "lucide-react";
import { getStoredToken } from "../../../../api/auth";
import {
  Agents,
  Badge,
  Exchange,
  Facts,
  Messages,
  Metrics,
  names,
  primary,
  panel,
  button,
  field,
  pretty,
  number,
  clock,
} from "./LiveViews";

const lessons = [
  [
    "From submission to service",
    "Watch one cheque request pass from intake to an exclusive owner, then to verification and service.",
    "start",
    "normal",
  ],
  [
    "Share the workload",
    "Compare the workers selected for simultaneous submissions. Open an acceptance event to identify the owner.",
    "start",
    "concurrent",
  ],
  [
    "Correct an incomplete request",
    "Intake returns a form without a leaf count. Resubmit 50 leaves and follow the new version.",
    "start",
    "incomplete",
  ],
  [
    "Protect a message",
    "Inspect the minimal event, the signed ciphertext and the recipient receipt from RabbitMQ.",
    "lab",
    "success",
  ],
  [
    "Detect tampering",
    "A ciphertext character changes after signing. Check the rejection and the absence of a service completion.",
    "lab",
    "ciphertext",
  ],
  [
    "Verify across branches",
    "Trace a Bengaluru cheque request through Chennai eligibility and the three audit ledgers.",
    "start",
    "federated",
  ],
  [
    "Reject an unauthorized branch",
    "A synthetic caller presents an invalid signature. Look for the point where the exchange stops.",
    "federation",
    "INVALID_KEY",
  ],
  [
    "Block a replay",
    "The source repeats the exact signed request. Compare the first result with the second.",
    "federation",
    "DUPLICATE_REPLAY",
  ],
  [
    "Recover a failed worker",
    "Compare ownership before and after failure. The supervisor fences the old version before reassignment.",
    "start",
    "failure",
  ],
  [
    "Defer to a human",
    "A lost card requires staff review. No service completion should appear.",
    "start",
    "human",
  ],
  [
    "Compare scheduling policies",
    "Run the same six submissions twice. Compare latency, throughput and owner occupancy.",
    "start",
    "FIFO",
  ],
];
const presets = {
  success: "Unmodified message",
  ciphertext: "Modified ciphertext",
  metadata: "Modified nonce",
  signature: "Invalid signature",
  recipient: "Unauthorized recipient",
  key: "Wrong encryption key",
  duplicate: "Duplicate delivery",
  version: "Future version",
  retry: "Transient failure",
  exhaust: "Retry exhaustion",
};
const probes = [
  "VALID_LOGIN",
  "INVALID_LOGIN",
  "CUSTOMER_ACCESS_EMPLOYEE",
  "UNAUTHORIZED_BRANCH",
  "EXPIRED_JWT",
  "DUPLICATE_FEDERATION",
  "OUTSIDE_SCOPE",
];
const branches = ["BLR001", "CHE001", "HYD001"];

async function api(path, data, signal) {
  const r = await fetch("/api/bank/visualizer/" + path, {
    signal,
    method: data ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + getStoredToken(),
      "Content-Type": "application/json",
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!r.ok) throw Error("Service returned HTTP " + r.status);
  return r.json();
}
function Security({ data, disabled }) {
  const [checks, setChecks] = useState(null),
    [scenario, setScenario] = useState(0),
    [probe, setProbe] = useState(null);
  useEffect(() => {
    api("security/overview")
      .then(setChecks)
      .catch(() => setChecks(null));
  }, []);
  const verified = "VERIFIED ACTIVE",
    unknown = "NOT VERIFIED";
  const opened = data.messages.find((x) => x.decrypt_us != null);
  const broker = data.runtime.worker;
  const permissions = data.permissions.filter((p) => p.allowed);
  const evidence = [
    ...["argon2id", "jwt", "rbac", "aes_gcm"].map((k, i) => [
      [
        "Password storage",
        "Session validation",
        "Staff permission",
        "Field protection",
      ][i],
      checks?.[k].status || unknown,
      checks?.[k].evidence,
    ]),
    [
      "Agent AES-GCM + Ed25519",
      opened ? verified : unknown,
      opened
        ? "Authenticated delivery #" + opened.id
        : "No receipt in this view",
    ],
    [
      "Payload allowlist",
      opened ? verified : "IMPLEMENTED",
      "Only event-specific service type or empty object",
    ],
    [
      "Browser HTTPS",
      location.protocol === "https:" ? verified : "DISABLED",
      location.protocol === "https:"
        ? "HTTPS / WSS"
        : "Loopback HTTP / WS · unencrypted",
    ],
    [
      "RabbitMQ transport",
      data.online && broker?.tls ? verified : unknown,
      broker?.tls,
    ],
    [
      "Duplicate protection",
      data.messages.some((m) => m.duplicates) ? verified : "CONFIGURED",
      "Unique message and subscriber",
    ],
    [
      "Database isolation",
      permissions.length === 1 ? verified : "FAILED",
      permissions.map((p) => p.datname).join(", "),
    ],
    [
      "Audit privileges",
      data.audit_append_only ? verified : "FAILED",
      "UPDATE, DELETE and TRUNCATE privilege check",
    ],
  ];
  return (
    <section className={panel}>
      <h3 className="font-bold mb-3">Security evidence</h3>
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-3">
        {evidence.map(([k, s, d]) => (
          <div key={k} className="bg-slate-950/40 rounded-lg p-3">
            <div className="text-sm mb-2">{k}</div>
            <Badge>{s}</Badge>
            <div className="text-xs text-slate-400 mt-2">{d}</div>
          </div>
        ))}
      </div>
      <div className="flex gap-2 flex-wrap mt-4">
        <select
          aria-label="Security check"
          className={field}
          value={scenario}
          onChange={(e) => {
            setScenario(+e.target.value);
            setProbe(null);
          }}
        >
          {probes.map((p, i) => (
            <option value={i} key={p}>
              {pretty(p)}
            </option>
          ))}
        </select>
        <button
          className={button}
          disabled={disabled}
          onClick={() =>
            api("security/execute-scenario", {
              scenario_id:
                "SCENARIO_" + (scenario + 1) + "_" + probes[scenario],
            })
              .then(setProbe)
              .catch((e) => setProbe({ checks: [e.message] }))
          }
        >
          Run function or branch check
        </button>
      </div>
      {probe && (
        <p className="text-sm mt-3">
          <Badge>{probe.passed ? "VERIFIED ACTIVE" : "FAILED"}</Badge>{" "}
          {probe.checks.join(" · ")}
        </p>
      )}
    </section>
  );
}
function Envelope({ lab, source, delivery, publish, disabled }) {
  const wire = lab.envelope;
  return (
    <section className={panel}>
      <div className="flex justify-between items-center">
        <h3 className="font-bold flex gap-2">
          <Lock size={18} /> Signed envelope
        </h3>
        <Badge>{delivery?.result || delivery?.status || "PENDING"}</Badge>
      </div>
      <Facts
        data={{
          Algorithm: "AES-256-GCM + Ed25519",
          "Key ID": wire.kid,
          Nonce: wire.nonce,
          "Tag length": lab.tag_bits + " bits",
          "Broker TLS": delivery?.tls,
          "Recipient action": delivery?.actor || delivery?.result,
        }}
      />
      <div className="grid md:grid-cols-2 gap-3">
        {[
          ["Permitted content", JSON.stringify(lab.original, null, 2)],
          ["Ciphertext + tag · Base64", wire.ciphertext],
        ].map(([label, code]) => (
          <div key={label} className="min-w-0">
            <h4 className="text-xs font-semibold mb-2">{label}</h4>
            <pre className="text-xs text-sky-200 bg-slate-950/70 p-3 rounded-lg whitespace-pre-wrap break-all max-h-56 overflow-auto">
              {code}
            </pre>
          </div>
        ))}
      </div>
      {source && (
        <p className="text-xs text-slate-400 mt-3">
          Cloned service type from {source.message_id}. The new request has its
          own identity.
        </p>
      )}
      {delivery?.status === "REJECTED" && (
        <p className="text-xs text-amber-200 mt-3">
          The intake delivery was rejected. The synthetic request remains NEW
          because the recipient applied no business change.
        </p>
      )}
      {delivery?.status === "HELD" && (
        <button
          disabled={disabled}
          onClick={publish}
          className={primary + " mt-3"}
        >
          Publish to RabbitMQ
        </button>
      )}
    </section>
  );
}

export function Classroom({ view = "demo" }) {
  const [branch, setBranch] = useState("BLR001"),
    [dest, setDest] = useState("CHE001");
  const [lesson, setLesson] = useState(0),
    [current, setCurrent] = useState(null),
    [filter, setFilter] = useState("");
  const [info, setInfo] = useState(null),
    [error, setError] = useState(""),
    [pollError, setPollError] = useState("");
  const [paused, setPaused] = useState(false),
    [busy, setBusy] = useState(false),
    [refresh, setRefresh] = useState(0);
  const [preset, setPreset] = useState("success"),
    [source, setSource] = useState(""),
    [fed, setFed] = useState("VALID");
  const [scope, setScope] = useState("ACCOUNT_STATUS_CONFIRMATION"),
    [packet, setPacket] = useState("");
  const run = current?.run;
  const path = "live/" + branch + (run ? "?run=" + run : "");
  const data = info?.path === path ? info.data : null;
  const disabled = busy || !data?.controls;
  const [title, guide, action, mode] = lessons[lesson];
  function reset() {
    setCurrent(null);
    setFilter("");
    setPaused(false);
    setSource("");
    setPacket("");
    setError("");
    setPollError("");
  }
  function select(i) {
    reset();
    setLesson(i);
    if (i >= 5 && i <= 7) {
      setBranch("BLR001");
      setDest("CHE001");
    }
  }
  useEffect(() => {
    const abort = new AbortController();
    let timer;
    async function poll() {
      try {
        const result = await api(path, null, abort.signal);
        if (!abort.signal.aborted) {
          setInfo({ path, data: result });
          setPollError("");
        }
      } catch (e) {
        if (!abort.signal.aborted)
          setPollError(e.message + " · snapshot may be stale");
      }
      if (!abort.signal.aborted) timer = setTimeout(poll, run ? 1300 : 5000);
    }
    if (!paused) poll();
    return () => {
      abort.abort();
      clearTimeout(timer);
    };
  }, [path, paused, refresh]);
  async function act(body) {
    setBusy(true);
    setError("");
    try {
      const r = await api("live/" + branch, body);
      if (r.run && body.action !== "correct") {
        reset();
        setCurrent(r);
      }
      setPaused(false);
      setRefresh((x) => x + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const start = (kind, m, more = {}) =>
    act({ action: kind, mode: m, dest, ...more });
  const exchanges = data?.federation || [];
  const result =
    exchanges.find((e) => e.audit === packet)?.result ||
    current?.exchange ||
    exchanges[0]?.result;
  async function download() {
    try {
      const documentData = await api(
        "live/" + branch + "/manifest?run=" + encodeURIComponent(run),
      );
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(documentData)], { type: "application/json" }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = run + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setError(e.message);
    }
  }
  const fixtures = branch !== "MAIN";
  const showControls = fixtures && data?.controls;
  const titleByView = {
    demo: "Guided demonstration",
    live: "Agent intelligence",
    security: "Message encryption lab",
    federation: "Federation network",
    recovery: "Failure & recovery",
  };
  return (
    <div className="space-y-4 text-slate-100 min-w-0">
      <style>
        {
          "@media(prefers-reduced-motion:no-preference){@keyframes flow{from{opacity:.3;transform:translateX(-5px)}to{opacity:1;transform:none}}.flow-stop{animation:flow .45s both}}"
        }
      </style>
      <header className="flex justify-between items-center gap-3 flex-wrap">
        <div>
          <div className="text-[10px] tracking-[.19em] font-bold text-emerald-300 uppercase">
            BankFlow · Live agent lab
          </div>
          <h2 className="text-xl font-bold mt-1">{titleByView[view]}</h2>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <select
            disabled={busy}
            aria-label="Agent pool"
            className={field}
            value={branch}
            onChange={(e) => {
              reset();
              setBranch(e.target.value);
              if (e.target.value === dest)
                setDest(branches.find((x) => x !== dest));
              setLesson(0);
            }}
          >
            {Object.entries(names).map(([b, n]) => (
              <option key={b} value={b}>
                {n} · {b}
              </option>
            ))}
          </select>
          <button
            className={button}
            disabled={!data}
            onClick={() => setPaused(!paused)}
          >
            {paused ? "Resume view" : "Pause view"}
          </button>
          {run && (
            <button disabled={busy} className={button} onClick={download}>
              Export Unity replay
            </button>
          )}
          <button disabled={busy} className={button} onClick={reset}>
            Reset view
          </button>
        </div>
      </header>
      {(error || pollError) && (
        <div role="alert" className="text-rose-300">
          {error || pollError}
        </div>
      )}
      {!data ? (
        <p>Reading branch evidence…</p>
      ) : (
        <>
          <div className="flex items-center gap-3 flex-wrap text-xs text-slate-400">
            <Badge>
              {paused
                ? "PAUSED SNAPSHOT"
                : pollError
                  ? "NOT VERIFIED"
                  : data.online
                    ? "LIVE"
                    : "UNRESPONSIVE"}
            </Badge>
            <span>{run || "Recent deliveries"}</span>
            <span>
              {data.active}/{data.agents.length} healthy
            </span>
            <span>
              Browser{" "}
              {location.protocol === "https:" ? "HTTPS" : "HTTP · unencrypted"}{" "}
              · Broker {data.runtime.worker?.tls || "TLS not verified"} ·{" "}
              {clock(data.runtime.worker?.updated)}
            </span>
            {!showControls && (
              <span>
                {fixtures
                  ? "Staff view · supervisor required for demos"
                  : "Select a branch to run isolated demos"}
              </span>
            )}
          </div>
          {view === "demo" && fixtures && (
            <section className="rounded-2xl border border-sky-400/25 bg-gradient-to-r from-[#12294c] to-[#0d1932] p-5">
              <div className="flex items-center gap-3 text-sky-300">
                <BookOpen size={18} />
                <span className="uppercase tracking-widest text-xs font-bold">
                  Lesson {String(lesson + 1).padStart(2, "0")} / 11
                </span>
                <div className="flex gap-1 flex-1">
                  {lessons.map(([t], i) => (
                    <button
                      key={t}
                      disabled={busy}
                      title={t}
                      aria-label={t}
                      onClick={() => select(i)}
                      className={
                        "h-1.5 rounded-full flex-1 " +
                        (i === lesson
                          ? "bg-sky-300"
                          : "bg-slate-600 hover:bg-sky-500")
                      }
                    />
                  ))}
                </div>
              </div>
              <h3 className="text-2xl font-semibold mt-4">{title}</h3>
              <p className="text-sm text-slate-300 max-w-3xl mt-1.5">{guide}</p>
              <div className="mt-4 flex items-center gap-2 flex-wrap">
                <button
                  className={primary}
                  disabled={disabled}
                  onClick={() => start(action, mode)}
                >
                  <Play size={15} />
                  {busy ? "Starting…" : run ? "Run again" : "Start lesson"}
                </button>
                <button
                  className={button}
                  disabled={busy}
                  onClick={() => select((lesson + 1) % 11)}
                >
                  Next lesson →
                </button>
                <select
                  aria-label="Lesson"
                  className={field + " sm:ml-auto"}
                  disabled={busy}
                  value={lesson}
                  onChange={(e) => select(+e.target.value)}
                >
                  {lessons.map(([t], i) => (
                    <option key={t} value={i}>
                      {i + 1}. {t}
                    </option>
                  ))}
                </select>
              </div>
            </section>
          )}
          {view === "security" && showControls && (
            <section className={panel}>
              <p className="text-sm text-slate-300 mb-3">
                Prepare a new synthetic intake message. Inspect the envelope
                before releasing it to the branch queue.
              </p>
              <div className="flex gap-2 flex-wrap">
                <select
                  className={field}
                  aria-label="Source delivery"
                  value={source}
                  onChange={(e) => setSource(e.target.value)}
                >
                  <option value="">New cheque fixture</option>
                  {data.messages
                    .filter(
                      (m) =>
                        m.run_id &&
                        m.event === "REQUEST_CREATED" &&
                        m.status === "PROCESSED",
                    )
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        Copy #{m.id} · {pretty(m.service_type)}
                      </option>
                    ))}
                </select>
                <select
                  aria-label="Envelope preset"
                  className={field}
                  value={preset}
                  onChange={(e) => setPreset(e.target.value)}
                >
                  {Object.entries(presets).map(([k, s]) => (
                    <option value={k} key={k}>
                      {s}
                    </option>
                  ))}
                </select>
                <button
                  className={primary}
                  disabled={disabled}
                  onClick={() =>
                    start("lab", preset, {
                      hold: true,
                      delivery: source ? +source : undefined,
                    })
                  }
                >
                  Encrypt fixture
                </button>
              </div>
            </section>
          )}
          {view === "federation" && (
            <section className={panel}>
              <h3 className="font-bold mb-2">Private branch pools</h3>
              <div className="grid grid-cols-3 gap-2 mb-4">
                {branches.map((b) => (
                  <button
                    key={b}
                    disabled={busy}
                    className={button + (branch === b ? " bg-sky-400/15" : "")}
                    onClick={() => {
                      reset();
                      setBranch(b);
                      if (b === dest) setDest(branches.find((k) => k !== b));
                    }}
                  >
                    <Database className="mx-auto mb-1 text-sky-300" size={18} />
                    {names[b]}
                    <span className="block text-slate-400">{b}</span>
                  </button>
                ))}
              </div>
              {showControls && (
                <div className="flex flex-wrap gap-2">
                  <select
                    className={field}
                    value={dest}
                    aria-label="Destination"
                    onChange={(e) => setDest(e.target.value)}
                  >
                    {branches
                      .filter((b) => b !== branch)
                      .map((b) => (
                        <option value={b} key={b}>
                          To {names[b]}
                        </option>
                      ))}
                  </select>
                  <select
                    className={field}
                    value={scope}
                    aria-label="Scope"
                    onChange={(e) => setScope(e.target.value)}
                  >
                    {[
                      "ACCOUNT_STATUS_CONFIRMATION",
                      "CUSTOMER_KYC_VERIFICATION",
                      "SERVICE_ELIGIBILITY_CONFIRMATION",
                    ].map((s) => (
                      <option value={s} key={s}>
                        {pretty(s)}
                      </option>
                    ))}
                  </select>
                  <select
                    className={field}
                    value={fed}
                    aria-label="Federation preset"
                    onChange={(e) => setFed(e.target.value)}
                  >
                    {[
                      "VALID",
                      "INVALID_KEY",
                      "DUPLICATE_REPLAY",
                      "OUTSIDE_SCOPE",
                      "NEGATIVE",
                      "OFFLINE",
                    ].map((s) => (
                      <option key={s} value={s}>
                        {s === "OFFLINE" ? "Simulated offline" : pretty(s)}
                      </option>
                    ))}
                  </select>
                  <button
                    disabled={disabled}
                    className={primary}
                    onClick={() => start("federation", fed, { scope })}
                  >
                    Send fixture
                  </button>
                </div>
              )}
              {exchanges.length > 0 && (
                <select
                  className={field + " mt-4"}
                  aria-label="Recent exchange"
                  value={packet}
                  onChange={(e) => setPacket(e.target.value)}
                >
                  <option value="">Latest exchange</option>
                  {exchanges.map((x, i) => (
                    <option key={i} value={x.audit}>
                      {x.event_type} · {x.correlation_id} ·{" "}
                      {x.result.authorization_result}
                    </option>
                  ))}
                </select>
              )}
            </section>
          )}
          {result && (view === "federation" || run) && (
            <Exchange result={result} />
          )}
          {view === "recovery" && (
            <section className={panel}>
              <h3 className="font-bold">Supervisor controls</h3>
              {data.backlog?.delayed > 0 && <Badge>DISPATCH BACKLOG</Badge>}
              <Facts
                data={{
                  "Dispatcher circuit": data.runtime.dispatcher?.circuit,
                  "Outbox due now": data.backlog?.due,
                  "Over 10 s late": data.backlog?.delayed,
                  "Oldest delay (s)": number(data.backlog?.oldest_seconds),
                  "Last report": clock(data.runtime.dispatcher?.updated),
                  ...Object.fromEntries(
                    Object.entries(data.runtime.worker?.queues || {}).map(
                      ([k, v]) => [
                        k + " queue",
                        v.ready + " ready · " + v.consumers + " consumers",
                      ],
                    ),
                  ),
                }}
              />
              {showControls && (
                <div className="flex flex-wrap gap-2">
                  {[
                    ["Stop assigned worker", "start", "failure"],
                    ["Hold broker delivery", "lab", "outage"],
                    ["Retry once", "lab", "retry"],
                    ["Exhaust retries", "lab", "exhaust"],
                    ["Refuse branch query", "federation", "OFFLINE"],
                  ].map(([t, a, m]) => (
                    <button
                      className={button}
                      key={t}
                      disabled={disabled}
                      onClick={() => start(a, m)}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              )}
              <p className="text-xs text-slate-400 mt-3">
                These controls simulate faults for one synthetic run. Other
                services remain online.
              </p>
            </section>
          )}
          {current?.lab && (
            <Envelope
              {...current}
              delivery={data.messages.find(
                (m) => m.event === "REQUEST_CREATED",
              )}
              disabled={disabled}
              publish={() => act({ action: "publish", run })}
            />
          )}
          {run && data.metrics?.length > 0 && (
            <Metrics metrics={data.metrics} />
          )}
          {run && data.requests.length > 0 && (
            <div className="flex flex-wrap gap-2 items-center">
              {data.requests.map((r) => (
                <button
                  title={r.request_id}
                  className={button}
                  key={r.request_id}
                  onClick={() =>
                    setFilter(filter === r.request_id ? "" : r.request_id)
                  }
                >
                  {r.request_id.slice(-6)} · v{r.assignment_version}{" "}
                  <Badge>{r.request_status}</Badge>
                </button>
              ))}
              {data.requests[0]?.request_status === "NEEDS_CORRECTION" && (
                <button
                  className={primary}
                  disabled={disabled}
                  onClick={() => act({ action: "correct", run })}
                >
                  Resubmit 50 leaves
                </button>
              )}
            </div>
          )}
          {(run || view === "recovery") &&
            data.failures.slice(0, 6).map((f, i) => (
              <div className={panel} key={i}>
                <Badge>{f.recovery_status}</Badge> {f.agent_code} ·{" "}
                {pretty(f.failure_type)} · {number(f.recovery_ms)} ms
              </div>
            ))}
          {view === "security" && !run && (
            <Security data={data} disabled={disabled} />
          )}
          {!current?.lab && <Agents data={data} onSelect={setFilter} />}
          <Messages
            paused={paused}
            key={path}
            data={data}
            filter={filter}
            setFilter={setFilter}
            act={act}
            disabled={disabled}
          />
          {view === "security" && run && (
            <Security data={data} disabled={disabled} />
          )}
          <p className="text-xs text-slate-400">
            Rule-based agents act on events and persisted state. Pause freezes
            the view. Reset clears your selection and preserves the audit trail.
          </p>
        </>
      )}
    </div>
  );
}
