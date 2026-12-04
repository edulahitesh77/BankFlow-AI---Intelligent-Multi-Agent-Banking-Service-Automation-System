import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import {
  Radio,
  History,
  Orbit,
  Maximize,
  Minimize,
  Landmark,
  ListFilter,
  Search,
  ChevronDown,
  Check,
  X,
  Clock,
  SkipBack,
  SkipForward,
  Play,
  Pause,
  RotateCcw,
  FastForward,
  RefreshCw,
  Waypoints,
  ListOrdered,
  UserRound,
  Inbox,
  Layers,
  ShieldCheck,
  BookCheck,
  CreditCard,
  MapPin,
  FileCheck,
  CircleCheckBig,
  Bell,
  Bot,
  UserRoundCheck,
  LockKeyhole,
  Database,
  Network,
  Send,
  ArrowUpRight,
  MousePointer2,
  CircleAlert,
} from 'lucide-react';
import { readJourneys, runSimulationScenario } from '../../api/auth';
import {
  readable,
  names,
  stripPool,
  services,
  specialists,
  statusName,
  tone,
  projectJourney,
  frameAt,
  evidence,
} from './components/visualizer/journey';
import './RequestJourneyPage.css';

const pools = {
  MAIN: 'Customer portal',
  BLR001: 'Bengaluru',
  CHE001: 'Chennai',
  HYD001: 'Hyderabad',
  SIM: 'Mesa archive',
};
const filters = {
  all: 'All statuses',
  active: 'Active',
  completed: 'Completed',
  review: 'Human review',
  correction: 'Needs correction',
  rejected: 'Rejected or failed',
};
const modes = [
  ['LIVE', Radio, 'Live Request'],
  ['REPLAY', History, 'Recorded Replay'],
  ['SIM', Orbit, 'Mesa Simulation'],
];
const scenarios = {
  1: 'Normal · Cheque book',
  3: 'Incomplete · Address update',
  5: 'Human review · Account application',
};
const clock = new Intl.DateTimeFormat(undefined, {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
  fractionalSecondDigits: 3,
});
const date = at => new Date(at).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
const time = at => (at ? clock.format(new Date(at)) : 'Time unavailable');
const service = record => services[record?.service_type] || readable(record?.service_type);
const noJourney = { steps: [], partial: false };

// Poll serially. Never use a previous selection's data or restart playback on refresh.
function useRead(pool, params, id, interval, enabled) {
  const key = JSON.stringify([pool, params, id]);
  const [result, set] = useState({});
  const [attempt, retry] = useState(0);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let timer;
    const refresh = async () => {
      try {
        const data = await readJourneys(pool, params, id, controller.signal);
        if (!controller.signal.aborted) set({ key, data });
      } catch (error) {
        if (!controller.signal.aborted) {
          const unavailable = [401, 403, 404].includes(error.status);
          set(r => ({ key, data: !unavailable && r.key === key ? r.data : null, error: error.message }));
          if (unavailable) controller.abort();
        }
      } finally {
        if (!controller.signal.aborted && interval) timer = setTimeout(refresh, interval);
      }
    };
    timer = setTimeout(refresh, params?.search ? 220 : 0);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [key, interval, enabled, attempt]);
  return { ...(enabled && key === result.key ? result : {}), retry: () => retry(n => n + 1) };
}

function Select({ icon: Icon, label, options, value, onChange, disabled }) {
  return (
    <label className="j-select">
      <Icon size={16} />
      <select aria-label={label} disabled={disabled} value={value} onChange={e => onChange(e.target.value)}>
        {Object.entries(options).map(([id, name]) => (
          <option value={id} key={id}>
            {name}
          </option>
        ))}
      </select>
      <ChevronDown size={14} />
    </label>
  );
}

function Picker({ id, items, data, onChoose, search, setSearch, open, setOpen, error, onClose }) {
  const wrap = useRef(null);
  const record = data || items?.find(r => r.request_id === id);
  useEffect(() => {
    if (!open) return;
    function dismiss(e) {
      if (!wrap.current?.contains(e.target)) onClose();
    }
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, [open, onClose]);
  return (
    <div
      className="j-picker"
      ref={wrap}
      onKeyDown={e => {
        if (e.key === 'Escape') {
          e.stopPropagation();
          onClose();
        }
      }}
    >
      <button
        className="j-select"
        aria-label="Select request"
        aria-expanded={open}
        onClick={() => (open ? onClose() : setOpen(true))}
      >
        <Search size={16} />
        <span>
          <strong>{service(record) || 'Select a request'}</strong> <code>{id}</code>
        </span>
        <ChevronDown size={15} />
      </button>
      {open && (
        <div className="j-options">
          <input
            autoFocus
            aria-label="Search requests"
            placeholder="Search request ID or service…"
            maxLength={80}
            value={search}
            onChange={e => setSearch(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter' && items?.length) onChoose(items[0].request_id);
            }}
          />
          <div>
            {!items?.length && <p>{error || (items ? 'No matching requests' : 'Searching…')}</p>}
            {items?.map(r => (
              <button key={r.request_id} aria-pressed={r.request_id === id} onClick={() => onChoose(r.request_id)}>
                <span>
                  {service(r)} <small>{r.created_at && date(r.created_at)}</small>
                  <code>{r.request_id}</code>
                </span>
                <span data-tone={tone(r.request_status)}>{statusName(r.request_status)}</span>
              </button>
            ))}
            {items?.length === 100 && <p>Showing the latest 100 matches. Search by ID for older requests.</p>}
          </div>
        </div>
      )}
    </div>
  );
}

// The three rows read left to right, right to left, then down to notification.
const cells = ['customer', 'intake', 'request', 'complete', 'service', 'verify', 'notice', 'supervisor', 'human'];
const normal = [
  'customer-intake',
  'intake-request',
  'request-verify',
  'verify-service',
  'service-complete',
  'complete-notice',
];
const icons = {
  customer: UserRound,
  intake: Inbox,
  request: Layers,
  verify: ShieldCheck,
  complete: CircleCheckBig,
  notice: Bell,
  supervisor: Bot,
  human: UserRoundCheck,
};
const skills = {
  CHEQUE_BOOK: BookCheck,
  DEBIT_CARD_REPLACEMENT: CreditCard,
  ADDRESS_UPDATE: MapPin,
  ACCOUNT_APPLICATION: FileCheck,
};

function connector(a, b, box) {
  const from = box[a],
    to = box[b];
  if (!from || !to) return '';
  const { x, y, w, h } = from;
  const dx = to.x - x,
    dy = to.y - y;
  if (!dy && Math.abs(dx) < w * 1.9)
    return `M${x + (Math.sign(dx) * w) / 2} ${y} H${to.x - Math.sign(dx) * (to.w / 2 + 3)}`;
  if (!dx && Math.abs(dy) < h * 1.9)
    return `M${x} ${y + (Math.sign(dy) * h) / 2} V${to.y - Math.sign(dy) * (to.h / 2 + 3)}`;
  // Route exceptional handoffs through the gutters, including returns to an earlier row.
  const gutter = (box.intake.x + box.request.x) / 2;
  const rowGap = Math.abs(box.intake.y - box.service.y) - h;
  const dir = Math.sign(dy) || -1;
  const start = y + (dir * h) / 2,
    end = to.y - (dir * to.h) / 2;
  return `M${x} ${start} V${start + (dir * rowGap) / 2} H${gutter} V${end - (dir * rowGap) / 2} H${to.x} V${end - dir * 3}`;
}

function Diagram({ data, frame, step, inspect, selected, speed }) {
  const ref = useRef(null),
    motion = useRef(null);
  const [box, setBox] = useState({});
  useLayoutEffect(() => {
    const grid = ref.current;
    const observer = new ResizeObserver(() => {
      const bounds = grid.getBoundingClientRect();
      const cells = {};
      grid.querySelectorAll('button').forEach(el => {
        const { width: w, height: h, left, top } = el.getBoundingClientRect();
        cells[el.dataset.node] = {
          x: Math.round(left - bounds.left + w / 2),
          y: Math.round(top - bounds.top + h / 2),
          w,
          h,
        };
      });
      setBox(cells);
    });
    observer.observe(grid);
    return () => observer.disconnect();
  }, []);
  const { states, owner, move, links } = frame;
  const activeLink = move?.join('-');
  const path = move && connector(...move, box);
  useLayoutEffect(() => {
    motion.current?.beginElement();
  }, [path, step?.id]);
  const subtitles = {
    customer:
      data?.execution_mode === 'SIM'
        ? 'Mesa customer'
        : data?.pool && data.pool !== 'MAIN'
          ? 'Teaching branch'
          : 'Customer portal',
    intake: 'Check & classify',
    request: owner || 'Assignment pool',
    verify: 'Eligibility & risk',
    service: specialists[data?.service_type] || 'Service specialist',
    complete: 'Record outcome',
    notice: 'Customer update',
    supervisor: 'Software · recovery',
    human: 'Employee / supervisor',
  };
  return (
    <div className="j-grid" ref={ref}>
      <svg className="j-lines" aria-hidden="true">
        <defs>
          {['base', 'done', 'current', 'waiting', 'failed'].map(color => (
            <marker
              key={color}
              id={'arrow-' + color}
              markerWidth="9"
              markerHeight="10"
              refX="7"
              refY="5"
              orient="auto"
              markerUnits="userSpaceOnUse"
            >
              <path data-tone={color} d="M2 1 L7 5 L2 9" />
            </marker>
          ))}
        </defs>
        {[...normal, 'verify-human'].map(link => {
          const [a, b] = link.split('-');
          if (link === activeLink || b + '-' + a === activeLink) return null;
          const color = links.has(link) ? 'done' : 'base';
          return (
            <path
              key={link}
              data-tone={color}
              d={connector(a, b, box)}
              strokeDasharray={b === 'human' ? '4 4' : undefined}
              markerEnd={`url(#arrow-${color})`}
            />
          );
        })}
        {path && (
          <g key={step.id} data-tone={states[frame.stage]}>
            <path className="j-flow" d={path} markerEnd={`url(#arrow-${states[frame.stage]})`} />
            <circle r="4.2" className="j-packet">
              <animateMotion ref={motion} path={path} begin="indefinite" dur={0.85 / speed + 's'} fill="freeze" />
            </circle>
          </g>
        )}
      </svg>
      {cells.map(key => {
        const state = states[key] || 'pending';
        const Icon = icons[key] || skills[data?.service_type] || Landmark;
        const Badge = { done: Check, failed: X, waiting: Clock, observed: Check }[state];
        const title = names[key];
        return (
          <button
            key={key}
            data-node={key}
            data-tone={state}
            className="j-node"
            aria-label={title + ' · ' + state}
            aria-pressed={selected === key}
            onClick={() => inspect(key)}
          >
            <span className="j-icon">
              <Icon size={21} strokeWidth={1.7} />
            </span>
            <span className="j-node-text">
              <strong>{key === 'notice' ? 'Notification' : title}</strong>
              <small className={key === 'request' && owner ? 'j-mono' : ''}>{subtitles[key]}</small>
            </span>
            {state !== 'pending' && (
              <span className="j-check">{Badge ? <Badge size={13} strokeWidth={3} /> : <i />}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

function Proof({ step, data }) {
  const p = evidence(step);
  return (
    <div className="j-proof" aria-label="Recorded evidence for this step">
      {data && (
        <span>
          <Database /> State committed
        </span>
      )}
      {p.encrypted && (
        <span>
          <LockKeyhole /> Encrypted
        </span>
      )}
      {p.verified && (
        <span>
          <ShieldCheck /> Signature verified
        </span>
      )}
      {p.processed > 0 && (
        <span>
          <Check /> RabbitMQ processed {p.processed}/{p.total}
        </span>
      )}
      {step?.federation?.confirmed && (
        <span>
          <Network /> Federation confirmed
        </span>
      )}
    </div>
  );
}

const roles = {
  customer: 'Submits requests and receives customer updates.',
  intake: 'Classifies services and checks required fields.',
  request: 'Takes ownership of a version and queues verification.',
  verify: 'Checks eligibility, ownership and review requirements.',
  service: 'Handles one service and records synthetic fulfillment.',
  complete: 'The recorded outcome of service processing.',
  notice: 'An in-app notice is saved for the customer.',
  supervisor: 'Software that observes deliveries and coordinates recovery.',
  human: 'Bank staff can refer or decline a request. Only authorized staff can approve it.',
};

function Inspector({ node, frame, data, close }) {
  const seen = frame.latest[node];
  const referral = node === 'human' && seen?.type === 'HUMAN_REVIEW_REQUIRED';
  const input = !referral && seen?.input;
  const name = node === 'service' ? specialists[data?.service_type] : node === 'request' ? frame.owner : '';
  const fields = {
    'Request ID': data?.request_id,
    'Actor at step': seen?.employee || seen?.sender || seen?.actor,
    'Latest input': referral
      ? seen.type
      : input
        ? input.event + ' · ' + input.sender
        : node === 'human' && seen?.previous === 'HUMAN_REVIEW'
          ? 'Human review'
          : null,
    'Decision / action': referral ? 'Waiting for human supervisor' : seen?.title,
    'Recorded status': statusName(seen?.state || seen?.status),
    'Reason code': seen?.reason,
    'Output event': referral ? null : seen?.type,
  };
  return (
    <>
      <div className="j-head">
        <strong>Stage details</strong>
        <button onClick={close} aria-label="Close details">
          <X size={19} />
        </button>
      </div>
      <div className="j-scroll j-inspector">
        <h3>{name || names[node]}</h3>
        <p>{roles[node]}</p>
        {!seen && <p>No activity recorded through this step.</p>}
        <dl>
          {Object.entries(fields).map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v || 'Unavailable'}</dd>
            </div>
          ))}
        </dl>
        <h4>Rules evaluated</h4>
        {input?.rules?.length ? (
          <ul>
            {input.rules.map((rule, i) => (
              <li key={i}>{rule}</li>
            ))}
          </ul>
        ) : (
          <p>Not recorded</p>
        )}
        {seen && <Proof data={data} step={seen} />}
      </div>
    </>
  );
}

function Timeline({ steps, index, seek }) {
  const ref = useRef(null);
  useEffect(() => {
    const container = ref.current,
      row = container?.children[index];
    if (
      row &&
      (row.offsetTop < container.scrollTop ||
        row.offsetTop + row.offsetHeight > container.scrollTop + container.clientHeight)
    )
      container.scrollTop = row.offsetTop - container.clientHeight / 2 + row.offsetHeight / 2;
  }, [index, steps[index]?.id]);
  return (
    <>
      <div className="j-head">
        <strong>
          <ListOrdered size={17} /> Event timeline
        </strong>
        <small>{steps.length} steps</small>
      </div>
      <div className="j-scroll j-events" ref={ref}>
        {!steps.length && <p className="j-tip">Recorded actions will appear here.</p>}
        {steps.map((s, i) => {
          const state = tone(s.status);
          const accent = s.fault
            ? 'failed'
            : ['failed', 'waiting'].includes(state)
              ? state
              : i === index
                ? 'current'
                : i < index
                  ? 'done'
                  : 'pending';
          return (
            <div key={s.id} data-tone={accent}>
              {s.at && (!i || date(s.at) !== date(steps[i - 1].at)) && (
                <small className="j-day">{date(s.at)}</small>
              )}
              <button
                aria-current={i === index ? 'step' : undefined}
                onClick={() => seek(i)}
                title={s.type || s.title}
              >
                <span className="j-event-dot" />
                <span className="j-by">
                  <b>{s.actor}</b> <time>{time(s.at)}</time>
                </span>
                <strong>{s.title}</strong>
                <p>{s.explanation}</p>
                {s.state && (
                  <small className="j-state">
                    {s.previous && s.previous !== s.state && statusName(s.previous) + ' → '}
                    {statusName(s.state)}
                    {s.version != null && ' · v' + s.version}
                  </small>
                )}
              </button>
            </div>
          );
        })}
      </div>
    </>
  );
}

function nextAction(data) {
  const pending = data?.messages.findLast(
    m =>
      ['intake', 'assignment', 'verification', 'service'].includes(m.recipient) &&
      m.version === data.assignment_version,
  );
  if (
    pending &&
    !['COMPLETED', 'NEEDS_CORRECTION', 'HUMAN_REVIEW', 'REJECTED_INPUT', 'FAILED'].includes(data.request_status)
  ) {
    if (pending.status === 'REJECTED') return 'Delivery rejected · ' + readable(pending.result);
    if (pending.status === 'HELD') return 'Waiting for publication';
    if (pending.status === 'RETRY') return readable(pending.result);
  }
  return (
    {
      NEW: 'Awaiting intake',
      CLASSIFIED: 'Awaiting assignment',
      QUEUED: 'Awaiting verification',
      VERIFIED: 'Ready for service',
      IN_SERVICE: 'Awaiting fulfillment',
      HUMAN_REVIEW:
        data?.reason_code === 'RETRY_LIMIT' ? 'Supervisor restart required' : 'Waiting for human supervisor',
      NEEDS_CORRECTION: 'Waiting for customer correction',
      COMPLETED: 'No further action',
      REJECTED_INPUT: readable(data?.reason_code) || 'Request rejected',
      FAILED: readable(data?.reason_code) || 'Processing stopped',
    }[data?.request_status] || '—'
  );
}

function Player({ mode, pool, id, result, empty, onLoaded }) {
  const live = mode === 'LIVE';
  const { data: record, error, retry } = useRead(pool, null, id, live ? 1100 : 0, !!id);
  const data = record && (mode === 'REPLAY' || record.execution_mode === mode) ? record : null;
  useEffect(() => {
    onLoaded(data);
  }, [data, onLoaded]);
  const { steps, partial } = useMemo(() => (data ? projectJourney(data) : noJourney), [data]);
  const [cursor, setCursor] = useState(null);
  const [playing, setPlaying] = useState(mode !== 'REPLAY');
  const [speed, setSpeed] = useState(1);
  const [selected, inspect] = useState(null);
  const end = steps.length - 1;
  const index = Math.max(
    0,
    steps.findIndex(s => s.id === cursor),
  );
  const step = steps[index];
  const next = steps[index + 1]?.id;
  const frame = frameAt(steps, index);
  const moving = playing && !selected && !!next;
  useEffect(() => {
    if (!moving) return;
    const timer = setTimeout(() => setCursor(next), 1250 / speed);
    return () => clearTimeout(timer);
  }, [moving, step?.id, next, speed]);
  const seek = (i, play = false) => {
    setCursor(steps[i]?.id);
    setPlaying(play);
    inspect(null);
  };
  const lastOwner = steps.findLast(s => s.sender?.startsWith('RequestAgent'))?.sender;
  const owner = stripPool(data?.owner);
  const label = selected
    ? 'Inspecting'
    : live && !error
      ? !playing
        ? 'Animation paused'
        : moving
          ? 'Catching up'
          : 'Following live'
      : moving
        ? 'Playing'
        : index === end
          ? 'End of recording'
          : 'Paused';
  const sim = mode === 'SIM' || data?.execution_mode === 'SIM';
  const control = (label, Icon, action, disabled = false) => (
    <button onClick={action} aria-label={label} title={label} disabled={!step || disabled}>
      <Icon size={17} />
    </button>
  );
  const accent = step?.fault
    ? 'failed'
    : ['waiting', 'failed'].includes(tone(step?.state))
      ? tone(step.state)
      : 'current';
  const reviewLink =
    live && pool === 'MAIN' && data?.request_status === 'HUMAN_REVIEW' && data.reason_code !== 'RETRY_LIMIT';
  return (
    <>
      {error && (
        <div className="j-error" role="alert">
          {error} {data && 'Showing the last snapshot.'}
          <button onClick={retry}>Retry</button>
        </div>
      )}
      <div className="j-summary">
        <div>
          <small>{live ? 'Latest backend status' : sim ? 'Simulation outcome' : 'Latest saved status'}</small>
          <b data-tone={tone(data?.request_status)}>
            <i />
            {statusName(data?.request_status) || '—'}
          </b>
        </div>
        <div>
          <small>
            {owner && ['QUEUED', 'VERIFIED', 'IN_SERVICE'].includes(data.request_status)
              ? 'Assigned agent'
              : 'Last assigned agent'}
          </small>
          <b>
            {owner || lastOwner || (data ? 'Unassigned' : '—')}
            {data && <em title="Current assignment version">v{data.assignment_version}</em>}
          </b>
        </div>
        <div>
          <small>Last recorded action</small>
          <b>{steps.at(-1)?.title || '—'}</b>
        </div>
        <div>
          <small>
            Next action{' '}
            {reviewLink && (
              <a
                href={'/bank/dashboard?tab=review&request=' + encodeURIComponent(id)}
                target="_blank"
                rel="noreferrer"
              >
                Open queue <ArrowUpRight size={13} />
              </a>
            )}
          </small>
          <b data-tone={data && tone(data.request_status)}>{nextAction(data)}</b>
        </div>
      </div>
      <div className="j-body">
        <section className="j-board">
          <div className="j-head">
            <strong>
              <Waypoints size={17} /> Agent workflow {partial && <em data-tone="waiting">Partial History</em>}
            </strong>
            <div className="j-legend">
              <span data-tone="done">
                <i />
                Visited
              </span>
              <span data-tone="current">
                <i />
                Showing
              </span>
              <span data-tone="waiting">
                <i />
                Waiting
              </span>
              {steps.some(s => s.fault || tone(s.status) === 'failed') && (
                <span data-tone="failed">
                  <i />
                  Stopped
                </span>
              )}
            </div>
          </div>
          <div className="j-canvas">
            <Diagram
              data={data}
              frame={frame}
              step={step}
              speed={speed}
              selected={selected}
              inspect={node => inspect(selected === node ? null : node)}
            />
            <div className="j-infra">
              <span>
                <Database /> PostgreSQL <small>State store</small>
              </span>
              {!sim && (
                <>
                  <span>
                    <Send /> Transactional outbox <small>Event store</small>
                  </span>
                  <span>
                    <Network /> RabbitMQ <small>Message routing</small>
                  </span>
                </>
              )}
              {sim && (
                <span>
                  <Orbit /> Python Mesa{' '}
                  <small>
                    {result
                      ? result.execution_logs.length + ' ticks · ' + result.total_requests + ' requests'
                      : 'Isolated simulation'}
                  </small>
                </span>
              )}
              <span className="j-hint">
                <MousePointer2 /> Inspect a card
              </span>
            </div>
          </div>
          <div className="j-story" data-tone={accent}>
            {step ? (
              <>
                <div className="j-now">
                  <span>
                    <i /> {label} · {names[frame.stage] || step.actor}
                    {frame.version != null && ' · v' + frame.version}
                  </span>
                  <code>{step.type || step.title}</code>
                </div>
                <p>
                  {step.explanation}
                  {step.reason && ['waiting', 'failed'].includes(accent) && ' ' + readable(step.reason) + '.'}
                </p>
                <Proof step={step} data={data} />
              </>
            ) : (
              <p>
                {id ? error || (record ? 'Select a request from this mode.' : 'Reading request history…') : empty}
              </p>
            )}
          </div>
          <div className="j-player">
            {control('Restart visualization', RotateCcw, () => seek(0, true))}
            {control('Previous step', SkipBack, () => seek(index - 1), !index)}
            <button
              className="j-play"
              disabled={!step}
              aria-label={moving ? 'Pause' : 'Play'}
              title={moving ? 'Pause visualization' : 'Play visualization'}
              onClick={() => (moving ? setPlaying(false) : seek(index === end ? 0 : index, true))}
            >
              {moving ? <Pause /> : <Play />}
            </button>
            {control('Next step', SkipForward, () => seek(index + 1), !next)}
            <input
              type="range"
              aria-label="Journey step"
              min="0"
              max={Math.max(0, end)}
              value={index}
              disabled={!step}
              style={{ '--progress': (end > 0 ? (100 * index) / end : 0) + '%' }}
              onChange={e => seek(+e.target.value)}
            />
            <span>
              {step ? index + 1 : 0} <small>/ {steps.length}</small>
            </span>
            <select aria-label="Playback speed" value={speed} onChange={e => setSpeed(+e.target.value)}>
              {[0.5, 1, 1.5, 2, 3].map(n => (
                <option key={n} value={n}>
                  {n}×
                </option>
              ))}
            </select>
            {live && (
              <button disabled={!step} title="Follow latest event" onClick={() => seek(end, true)}>
                <FastForward size={15} />
                Latest
              </button>
            )}
          </div>
        </section>
        <section
          className="j-panel"
          onKeyDown={e => {
            if (e.key === 'Escape') inspect(null);
          }}
        >
          {selected ? (
            <Inspector key={selected} frame={frame} data={data} node={selected} close={() => inspect(null)} />
          ) : (
            <Timeline steps={steps} index={index} seek={seek} />
          )}
        </section>
      </div>
    </>
  );
}

export function RequestJourneyPage({ initialId }) {
  const [mode, setMode] = useState(initialId ? 'REPLAY' : 'LIVE');
  const [pool, setPool] = useState(initialId?.startsWith('BFA-SIM-') ? 'SIM' : 'MAIN');
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [open, setOpen] = useState(false);
  const [focus, setFocus] = useState(false);
  const [request, setRequest] = useState(initialId);
  const [record, setRecord] = useState(null);
  const [scenario, setScenario] = useState('1');
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState('');
  const [run, setRun] = useState(null);
  const [simId, setSimId] = useState(null);
  const sim = mode === 'SIM';
  const branch = sim || pool === 'SIM' ? 'MAIN' : pool;
  const id = sim ? simId : request;
  const data = record?.request_id === id && record?.pool === branch ? record : null;
  const source = pool === 'SIM' ? 'SIM' : mode;
  const list = useRead(branch, { source, search, status: filter }, null, mode === 'LIVE' ? 2000 : 0, !sim);
  const items = sim
    ? run?.requests.filter(r => (r.request_id + ' ' + service(r)).toLowerCase().includes(search.toLowerCase()))
    : list.data;
  useEffect(() => {
    // Stay on the selected ID even if it leaves the review or active filter.
    if (!sim && !request && !search && list.data?.length) setRequest(list.data[0].request_id);
  }, [sim, request, search, list.data]);
  useEffect(() => {
    if (mode === 'REPLAY' && data?.pool === 'MAIN') {
      setPool(data.execution_mode === 'SIM' ? 'SIM' : 'MAIN');
    }
  }, [data, mode]);
  const close = () => {
    setOpen(false);
    setSearch('');
  };
  const reset = () => {
    setRequest(null);
    setRecord(null);
    close();
  };
  function switchMode(value) {
    if (value === mode) return;
    if (value === 'REPLAY') {
      setFilter('completed');
      if (data?.request_status !== 'COMPLETED') reset();
    } else if (value === 'LIVE') {
      setFilter('all');
    }
    if (value === 'LIVE' && (pool === 'SIM' || data?.execution_mode === 'LEGACY')) {
      setPool('MAIN');
      reset();
    }
    close();
    setMode(value);
  }
  async function start() {
    setRunning(true);
    setRunError('');
    setRun(null);
    setSimId(null);
    close();
    try {
      const result = await runSimulationScenario(scenario);
      const target = { 1: 'COMPLETED', 3: 'NEEDS_CORRECTION', 5: 'HUMAN_REVIEW' }[scenario];
      const sample =
        result.requests?.find(
          r => r.request_status === target && (scenario !== '1' || r.service_type === 'CHEQUE_BOOK'),
        ) || result.requests?.[0];
      if (!sample) throw new Error('No saved requests were returned by Mesa.');
      setRun(result);
      setSimId(sample.request_id);
    } catch (e) {
      setRunError(e.message);
    } finally {
      setRunning(false);
    }
  }
  const poolOptions = Object.fromEntries(
    Object.entries(pools)
      .filter(([key]) => mode === 'REPLAY' || key !== 'SIM')
      .map(([key, name]) => [key, name + ' · ' + key]),
  );
  const hint = sim
    ? 'Mesa simulation playback · Controls step through saved events'
    : mode === 'REPLAY'
      ? 'Read-only playback · ' +
        (pool === 'SIM'
          ? 'Stored Mesa events'
          : data?.execution_mode === 'LEGACY'
            ? 'Legacy request records'
            : 'Stored request history')
      : 'Live RabbitMQ workflow · ' +
        (pool === 'MAIN' ? 'Synthetic customer requests' : 'Isolated teaching requests');
  const empty = sim
    ? running
      ? 'The Python Mesa model is running…'
      : 'Start a scenario to watch its recorded steps.'
    : !items
      ? 'Reading available requests…'
      : 'No requests match this filter. Choose another status or pool.';
  return (
    <div
      className={'journey' + (focus ? ' j-focus' : '')}
      onKeyDown={e => {
        if (e.key === 'Escape') setFocus(false);
      }}
    >
      <div className="j-title">
        <div>
          <h1>Request Journey</h1>
          <p>{hint}</p>
        </div>
        <nav aria-label="Journey mode">
          {modes.map(([value, Icon, title]) => (
            <button key={value} aria-pressed={mode === value} onClick={() => switchMode(value)}>
              <Icon size={17} />
              {title}
            </button>
          ))}
        </nav>
        <button
          className="j-focus-btn"
          aria-label={focus ? 'Exit presentation view' : 'Presentation view'}
          title={focus ? 'Exit presentation view' : 'Presentation view'}
          onClick={() => setFocus(!focus)}
        >
          {focus ? <Minimize size={18} /> : <Maximize size={18} />}
        </button>
      </div>
      <div className="j-filters">
        {sim ? (
          <>
            <Select
              icon={Orbit}
              label="Mesa scenario"
              options={scenarios}
              disabled={running}
              value={scenario}
              onChange={v => {
                setScenario(v);
                setRun(null);
                setSimId(null);
                setRunError('');
                close();
              }}
            />
            <button className="j-start" disabled={running} onClick={start}>
              {running ? <RefreshCw className="animate-spin" size={16} /> : <Play size={16} />}
              {running ? 'Running Mesa…' : 'Start Simulation'}
            </button>
          </>
        ) : (
          <>
            <Select
              label="Agent pool"
              icon={Landmark}
              options={poolOptions}
              value={pool}
              onChange={v => {
                setPool(v);
                setFilter(mode === 'REPLAY' ? 'completed' : 'all');
                reset();
              }}
            />
            <Select
              label="Request status"
              icon={ListFilter}
              options={filters}
              value={filter}
              onChange={v => {
                setFilter(v);
                reset();
              }}
            />
          </>
        )}
        {(!sim || run) && (
          <Picker
            items={items}
            id={id}
            data={data}
            open={open}
            setOpen={setOpen}
            search={search}
            setSearch={setSearch}
            onClose={close}
            error={list.error}
            onChoose={v => {
              (sim ? setSimId : setRequest)(v);
              close();
            }}
          />
        )}
        {mode === 'LIVE' && !search && items?.length > 0 && items[0].request_id !== id && (
          <button className="j-newest" onClick={() => setRequest(items[0].request_id)}>
            Newest
          </button>
        )}
      </div>
      {(sim ? runError : list.error) && (
        <div className="j-error" role="alert">
          <CircleAlert size={16} />
          {sim ? runError : list.error}
          {!sim && <button onClick={list.retry}>Retry</button>}
        </div>
      )}
      <Player
        key={[mode, branch, id].join('/')}
        id={id}
        pool={branch}
        mode={mode}
        result={sim && run}
        empty={empty}
        onLoaded={setRecord}
      />
    </div>
  );
}
