import React, { useState, useEffect } from "react";
import {
  ArrowRight,
  Boxes,
  Database,
  Fingerprint,
  Network,
  ShieldCheck,
  User,
  Workflow,
} from "lucide-react";

export const panel =
  "rounded-2xl border border-slate-700/70 bg-[#0b1730] p-4 sm:p-5 min-w-0";
export const field =
  "rounded-lg border border-slate-600 bg-[#101e36] px-3 py-2 text-sm text-white min-w-0 max-w-full";
export const primary =
  "rounded-lg bg-emerald-300 hover:bg-emerald-200 px-4 py-2 text-sm font-bold text-slate-950 disabled:opacity-40 inline-flex items-center gap-2";
export const button =
  "rounded-lg border border-slate-600 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-40";
export const names = {
  MAIN: "Customer portal",
  BLR001: "Bengaluru",
  CHE001: "Chennai",
  HYD001: "Hyderabad",
};
export const pretty = (s) =>
  String(s ?? "—")
    .replaceAll("_", " ")
    .toLowerCase();
export const number = (n) => (n == null ? "—" : Number(n).toFixed(2));
export const clock = (ts) =>
  ts ? new Date(ts).toLocaleTimeString("en-GB", { hour12: false }) : "—";
const roles = {
  CUSTOMER: [
    User,
    "Customer",
    "Creates requests, resubmits corrections and receives the outcome for the owning customer.",
  ],
  INTAKE: [
    Boxes,
    "Intake",
    "Checks the required fields for this service. Incomplete forms go back to the customer. Lost cards go to staff.",
  ],
  REQUEST: [
    Workflow,
    "Request",
    "Locks an available worker and the request version. Among idle workers, the default policy prefers fewer completed tasks.",
  ],
  VERIFICATION: [
    Fingerprint,
    "Verification",
    "Checks the active customer, account ownership, eligibility and any required branch confirmation. Uncertainty cannot advance to service.",
  ],
  SERVICE: [
    Database,
    "Service",
    "Matches a specialist to the service. Rechecks prerequisites and version-bound human approval before simulated fulfillment.",
  ],
  SUPERVISOR: [
    ShieldCheck,
    "Supervisor",
    "Observes heartbeats, referrals and failures. Fences old versions and reassigns stalled work without granting human approval.",
  ],
};
export function Badge({ children }) {
  const value = String(children);
  const color = /REJECT|FAIL|INVALID|DEAD|UNRESPONSIVE|BLOCKED/.test(value)
    ? "text-rose-300 bg-rose-400/10"
    : /PENDING|HELD|REVIEW|RETRY|CORRECTION|NOT VERIFIED|DISABLED|BUSY/.test(
          value,
        )
      ? "text-amber-300 bg-amber-400/10"
      : /COMPLETED|VERIFIED ACTIVE|PROCESSED|ACK|HEALTHY|CONFIRMED|RECOVERED/.test(
            value,
          )
        ? "text-emerald-300 bg-emerald-400/10"
        : "text-sky-300 bg-sky-400/10";
  return (
    <span
      className={
        color +
        " inline-block rounded-md px-2 py-1 font-mono text-[11px] font-semibold tracking-wide"
      }
    >
      {value.replaceAll("_", " ")}
    </span>
  );
}
export function Facts({ data }) {
  return (
    <dl className="grid sm:grid-cols-2 xl:grid-cols-3 gap-x-5 gap-y-3 my-4">
      {Object.entries(data).map(([k, v]) => (
        <div key={k}>
          <dt className="text-xs text-slate-400">{k}</dt>
          <dd className="text-sm text-slate-100 break-words font-mono">
            {v == null ? "—" : String(v)}
          </dd>
        </div>
      ))}
    </dl>
  );
}
export function Path({ steps, identity }) {
  return (
    <div className="flex flex-wrap items-center gap-2 py-3" key={identity}>
      {steps.map((step, i) => (
        <React.Fragment key={i}>
          {i > 0 && <ArrowRight size={15} className="text-sky-400" />}
          <span
            className="flow-stop rounded-lg bg-sky-400/10 border border-sky-400/25 text-sky-100 px-3 py-2 text-xs break-all"
            style={{ animationDelay: i * 0.32 + "s" }}
          >
            {step}
          </span>
        </React.Fragment>
      ))}
    </div>
  );
}
export function Agents({ data, onSelect }) {
  const [agent, setAgent] = useState("");
  const [role, setRole] = useState("");
  const instances = data.agents.filter((a) => a.role === role);
  const a = instances.find((a) => a.code === agent) || instances[0];
  const input = data.messages.find(
    (m) => m.actor === a?.code && m.event !== "AGENT_HEARTBEAT",
  );
  const outputs = data.messages.filter(
    (m) => m.sender === a?.code && m.event !== "AGENT_HEARTBEAT",
  );
  const output =
    outputs.find((m) => input && m.cause === input.message_id) || outputs[0];
  const history = data.failures.filter((f) => f.agent_code === "L." + a?.code);
  return (
    <section className={panel}>
      <div className="flex justify-between items-center mb-3">
        <h3 className="font-bold">Agent intelligence</h3>
        <span className="text-xs text-slate-400">
          {data.agents.length} instances · select a role
        </span>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-2">
        {Object.entries(roles).map(([r, [Icon, title]]) => {
          const members = data.agents.filter((a) => a.role === r);
          return (
            <button
              key={r}
              className={
                "text-left rounded-xl border p-3 hover:border-sky-400 " +
                (role === r
                  ? "bg-sky-400/10 border-sky-400"
                  : "border-slate-700 bg-[#101e36]")
              }
              onClick={() => {
                setRole(r === role ? "" : r);
                setAgent("");
              }}
            >
              <div className="flex justify-between">
                <Icon size={18} className="text-sky-300" />
                <span className="text-xs text-slate-400">
                  ×{members.length}
                </span>
              </div>
              <div className="mt-2 font-semibold text-xs">{title}</div>
              <div className="mt-1 text-xs text-slate-400">
                {members.filter((x) => x.health === "HEALTHY").length} healthy
              </div>
            </button>
          );
        })}
      </div>
      {a && (
        <div className="mt-4">
          <select
            aria-label="Agent instance"
            className={field}
            value={a.code}
            onChange={(e) => setAgent(e.target.value)}
          >
            {instances.map((i) => (
              <option key={i.code}>{i.code}</option>
            ))}
          </select>
          <p className="text-sm text-slate-300 mt-3">{roles[a.role][2]}</p>
          <Facts
            data={{
              Pool: data.pool,
              State: a.health + " · " + a.state,
              Heartbeat: clock(a.heartbeat),
              "Current binding": a.task || "Unassigned",
              Workload: a.task ? 1 : 0,
              "Completed tasks": a.completed,
              "Latest input": input?.event,
              Service: input?.service_type,
              Decision: input?.result,
              "Rules evaluated": input?.rules?.join(" · "),
              "Reason code": output?.reason || input?.reason,
              "Latest output": output?.event,
              "Next subscribers":
                output &&
                outputs
                  .filter((x) => x.message_id === output.message_id)
                  .map((x) => x.recipient)
                  .join(", "),
              Failures: a.failures,
            }}
          />
          {history.map((f, i) => (
            <p key={i} className="text-xs">
              {f.request_code} · {pretty(f.failure_type)} ·{" "}
              {pretty(f.recovery_status)}
            </p>
          ))}
          <button className={button} onClick={() => onSelect(a.code)}>
            Filter messages for this agent
          </button>
        </div>
      )}
    </section>
  );
}

export function Messages({ data, filter, setFilter, act, disabled, paused }) {
  const [selected, setSelected] = useState(null);
  const [trace, setTrace] = useState([]);
  useEffect(() => {
    setTrace([]);
  }, [filter]);
  useEffect(() => {
    if (trace.length === 0 || paused) return;
    setSelected(trace[0]);
    const timer = setTimeout(() => setTrace(trace.slice(1)), 1700);
    return () => clearTimeout(timer);
  }, [trace, paused]);
  const messages = data.messages.filter((m) =>
    [m.sender, m.actor, m.request_id, m.event, m.recipient, m.status, m.reason]
      .join(" ")
      .toLowerCase()
      .includes(filter.toLowerCase()),
  );
  const m =
    messages.find((i) => i.id === selected) ||
    messages.find((i) => i.event !== "AGENT_HEARTBEAT") ||
    messages[0];
  return (
    <section className={panel}>
      <div className="flex flex-wrap gap-2 justify-between items-center">
        <h3 className="font-bold flex gap-2 items-center">
          <Network size={18} /> Communication network
        </h3>
        <input
          type="search"
          className={field}
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Request, agent or event"
          aria-label="Filter deliveries"
        />
      </div>
      {data.requests
        .filter(
          (r) =>
            r.request_status === "HUMAN_REVIEW" &&
            r.reason_code === "RETRY_LIMIT",
        )
        .map((r) => (
          <button
            className={button + " mt-2"}
            key={r.request_id}
            onClick={() => {
              setTrace([]);
              setFilter(r.request_id);
              setSelected(
                data.messages.find(
                  (x) =>
                    x.request_id === r.request_id &&
                    x.status === "DEAD_LETTER" &&
                    x.version === r.assignment_version - 1,
                )?.id,
              );
            }}
          >
            Staff action required · inspect retry limit · {r.request_id}
          </button>
        ))}
      {!m ? (
        <p className="text-slate-400 mt-4">No matching deliveries.</p>
      ) : (
        <>
          <div className="flex items-center gap-2 mt-3">
            <button
              disabled={paused}
              className={button}
              onClick={() =>
                setTrace(
                  trace.length ? [] : messages.map((x) => x.id).reverse(),
                )
              }
            >
              {trace.length ? "Stop trace" : "Replay trace"}
            </button>
            <span className="text-xs text-slate-400">
              {trace.length ? "Recorded order · " : ""}#{m.id} ·{" "}
              {pretty(m.event)}
            </span>
          </div>
          <Path
            identity={m.id + "-" + m.status}
            steps={[
              m.sender,
              ...(m.first_published
                ? ["RabbitMQ · live." + m.recipient]
                : ["Outbox"]),
              ...(m.actor
                ? [m.actor]
                : m.dlq
                  ? [pretty(m.status), ...(m.published ? ["live.dead"] : [])]
                  : []),
            ]}
          />
          <div className="overflow-auto max-h-64">
            <table className="text-left w-full text-xs whitespace-nowrap">
              <thead className="sticky top-0 bg-[#101e36] text-slate-400">
                <tr>
                  {[
                    "Event",
                    "Subscriber",
                    "Published",
                    "Delivery",
                    "Retries",
                    "ms",
                  ].map((h) => (
                    <th className="p-2" key={h}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {messages.map((x) => (
                  <tr
                    key={x.id}
                    onClick={() => {
                      setTrace([]);
                      setSelected(x.id);
                    }}
                    className={
                      "cursor-pointer border-b border-slate-800 " +
                      (x === m ? "bg-sky-400/10" : "hover:bg-slate-800")
                    }
                  >
                    <td className="p-2">
                      <button className="font-semibold">
                        {pretty(x.event)}
                      </button>
                    </td>
                    <td className="p-2">{x.recipient}</td>
                    <td className="p-2">{clock(x.first_published)}</td>
                    <td className="p-2">
                      <Badge>
                        {x.status === "PROCESSED" && x.ack_sent
                          ? "ACK SENT"
                          : x.status}
                      </Badge>
                    </td>
                    <td className="p-2">{x.retries}</td>
                    <td className="p-2">{number(x.latency_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Facts
            data={{
              "Request / correlation": m.request_id,
              Version: m.version,
              Input: m.service_type,
              Reason: m.reason,
              Result: m.result,
              "Duplicates suppressed": m.duplicates,
              "Rules evaluated": m.rules?.join(" · "),
              "Last publish": clock(m.published),
              "Message ID": m.message_id,
              "Caused by": m.cause,
              "Acknowledgment sent": clock(m.ack_sent),
              "Broker TLS": m.tls,
              "Seal (μs)": number(m.encrypt_us),
              "Verify + open (μs)": number(m.decrypt_us),
            }}
          />
          <p className="text-xs text-slate-400">
            Receipts ·{" "}
            {data.receipts
              .filter((x) => x.delivery === m.id)
              .reverse()
              .map((x) => pretty(x.outcome))
              .join(" → ") || "awaiting consumer"}
          </p>
          {m.status === "DEAD_LETTER" && m.result !== "RESTART_AUTHORIZED" && (
            <button
              disabled={disabled || !m.published}
              className={primary}
              onClick={() => act({ action: "replay", delivery: m.id })}
            >
              {["intake", "assignment", "verification", "service"].includes(
                m.recipient,
              )
                ? "Authorize restart from intake"
                : "Replay encrypted delivery"}
            </button>
          )}
        </>
      )}
    </section>
  );
}
export function Exchange({ result: r }) {
  const steps = [r.source_branch_id];
  if (r.gateway_audit) steps.push("Gateway");
  if (r.destination_audit) {
    if (!r.gateway_audit) steps.push("Gateway");
    steps.push(r.destination_branch_id);
    if (r.gateway_audit) steps.push("Gateway");
  }
  if (r.source_audit) steps.push(r.source_branch_id);
  return (
    <div className={panel}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-semibold">Exchange receipt</h3>
        <Badge>{r.authorization_result}</Badge>
        <Badge>
          {r.confirmed
            ? "CONFIRMED"
            : r.status === "SUCCESS"
              ? "NEGATIVE"
              : r.status}
        </Badge>
      </div>
      <Path steps={steps} identity={r.gateway_audit} />
      <Facts
        data={{
          Scope: r.requested_scope,
          Correlation: r.correlation_id,
          "HMAC valid": r.signature_valid,
          Replay: r.replay,
          "Source HTTPS": r.source_tls,
          "Destination HTTPS": r.destination_tls,
          "Destination proof": r.response_authenticated,
          "Gateway proof": r.gateway_response_authenticated,
          "Round trip (ms)": number(r.latency_ms),
          "Source audit": r.source_audit,
          "Gateway audit": r.gateway_audit,
          "Destination audit": r.destination_audit,
        }}
      />
      {r.first_attempt && (
        <details>
          <summary>Original exchange</summary>
          <Exchange result={r.first_attempt} />
        </details>
      )}
    </div>
  );
}
export function Metrics({ metrics }) {
  return (
    <section className={panel}>
      <h3 className="font-bold">Paired live workload</h3>
      <p className="text-xs text-slate-400 my-2">
        Six identical cheque requests per policy. FIFO runs first. One trial
        cannot establish a speed advantage.
      </p>
      <div className="grid md:grid-cols-2 gap-3">
        {metrics.map((m) => (
          <div key={m.experiment} className="bg-slate-950/50 rounded-xl p-4">
            <Badge>{m.experiment}</Badge>{" "}
            <span className="text-xs">
              {m.completed}/{m.size} completed
            </span>
            {m.completed === m.size && (
              <Facts
                data={{
                  "Mean (ms)": number(m.mean_ms),
                  "P95 (ms)": number(m.p95_ms),
                  "To assignment (ms)": number(m.wait_ms),
                  "Requests/s": number(m.per_second),
                  "Owner occupancy %": number(m.utilization_pct),
                }}
              />
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
