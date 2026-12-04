// Project recorded evidence only. No publishing, replay endpoints or estimated stages.
export const readable = (value = '') =>
  String(value || '')
    .replaceAll('_', ' ')
    .toLowerCase()
    .replace(/^./, c => c.toUpperCase());

export const services = {
  CHEQUE_BOOK: 'Cheque book',
  DEBIT_CARD_REPLACEMENT: 'Debit card replacement',
  ADDRESS_UPDATE: 'Address update',
  ACCOUNT_APPLICATION: 'Account application',
};

export const specialists = {
  CHEQUE_BOOK: 'Cheque Book Agent',
  DEBIT_CARD_REPLACEMENT: 'Debit Card Replacement Agent',
  ADDRESS_UPDATE: 'Address Update Agent',
  ACCOUNT_APPLICATION: 'Account Application Pre-screening Agent',
};

export const statusName = s => (s === 'REJECTED_INPUT' ? 'Rejected' : readable(s));
export const tone = status => {
  if (['FAILED', 'REJECTED_INPUT'].includes(status)) return 'failed';
  if (['HUMAN_REVIEW', 'NEEDS_CORRECTION'].includes(status)) return 'waiting';
  return status === 'COMPLETED' ? 'done' : 'current';
};

export const names = {
  customer: 'Customer Agent',
  intake: 'Intake Agent',
  request: 'Request Agent',
  verify: 'Verification Agent',
  service: 'Service Agent',
  complete: 'Completion',
  notice: 'Customer notification',
  supervisor: 'Supervisor Agent',
  human: 'Human Review',
};

export const stripPool = code => code?.replace(/^L\./, '');
function role(code = '') {
  if (/INTAKE/i.test(code)) return 'intake';
  if (/VERIF/i.test(code)) return 'verify';
  if (/RequestAgent|Scheduler/.test(code)) return 'request';
  if (/ServiceAgent/.test(code)) return 'service';
  if (/SUPERVISOR/i.test(code)) return 'supervisor';
  if (/CUST/i.test(code)) return 'customer';
  if (code === 'StaffReview') return 'human';
  return null;
}

const reviewStates = {
  REVIEW_COMPLETED: 'CLASSIFIED',
  REVIEW_APPROVED: 'CLASSIFIED',
  REVIEW_REJECTED: 'REJECTED_INPUT',
  ESCALATED: 'HUMAN_REVIEW',
  ADDITIONAL_INFORMATION_REQUIRED: 'NEEDS_CORRECTION',
  CORRECTION_REQUESTED: 'NEEDS_CORRECTION',
};
const outputStates = {
  REQUEST_CREATED: 'NEW',
  REQUEST_CLASSIFIED: 'CLASSIFIED',
  REQUEST_ASSIGNED: 'QUEUED',
  REQUEST_ACCEPTED: 'QUEUED',
  VERIFICATION_COMPLETED: 'VERIFIED',
  SERVICE_STARTED: 'IN_SERVICE',
  SERVICE_COMPLETED: 'COMPLETED',
  HUMAN_REVIEW_REQUIRED: 'HUMAN_REVIEW',
  REQUEST_NEEDS_CORRECTION: 'NEEDS_CORRECTION',
  ...reviewStates,
  VERIFICATION_FAILED: 'REJECTED_INPUT',
  SERVICE_FAILED: 'REJECTED_INPUT',
};

function describe(step, data) {
  const { type, sender, reason, status, employee } = step;
  const svc = specialists[data.service_type] || names.service;
  const origin = role(sender);
  const staff = employee ? `Staff · ${employee}` : 'Bank staff';
  let actor = origin === 'service' ? svc : names[origin] || sender;
  if (sender?.startsWith('RequestAgent')) actor = sender;
  if (reviewStates[type]) actor = staff;
  const described = (stage, title, explanation, more = {}) => ({
    ...step,
    actor,
    stage,
    title,
    explanation,
    ...more,
  });
  switch (type) {
    case 'REQUEST_CREATED':
      if (reason === 'CUSTOMER_CORRECTION_RESUBMISSION' || step.previous === 'NEEDS_CORRECTION')
        return described(
          'customer',
          'Customer correction',
          'The customer resubmitted the corrected request for another intake check.',
        );
      if (reason === 'AUTHORIZED_RESTART')
        return described(
          'customer',
          'Restart authorized',
          'An authorized restart sent this version back to intake.',
        );
      return described('customer', 'Request submitted', 'The Customer Agent sent the request to intake.');
    case 'REQUEST_CLASSIFIED':
      if (origin === 'supervisor')
        return described(
          'supervisor',
          'Supervisor recovery',
          'The Supervisor Agent released the failed owner and requested a new assignment.',
        );
      return described(
        'intake',
        'Request classified',
        'Intake checked the required fields and classified the service.',
      );
    case 'REQUEST_ASSIGNED':
      return described(
        'request',
        'Agent assigned',
        sender === 'WorkloadScheduler'
          ? 'The scheduler assigned the request to an available worker.'
          : `${sender} was selected from the Request Agent pool.`,
        { actor: sender === 'WorkloadScheduler' ? 'Workload scheduler' : actor },
      );
    case 'REQUEST_ACCEPTED':
      return described(
        'request',
        'Request accepted',
        `${actor} accepted ownership and queued the request for verification.`,
      );
    case 'VERIFICATION_COMPLETED':
      return described(
        'verify',
        'Verification passed',
        step.input?.rules?.includes('Ownership and account activity')
          ? 'Verification checked account ownership and activity, then cleared the request for service.'
          : 'The Verification Agent cleared the service prerequisites.',
      );
    case 'SERVICE_STARTED':
      return described('service', 'Service started', `The ${svc} began processing the verified request.`);
    case 'SERVICE_COMPLETED':
      return described('complete', 'Service completed', `The ${svc} recorded simulated fulfillment.`, {
        origin: 'service',
      });
    case 'HUMAN_REVIEW_REQUIRED':
      return described(
        'human',
        'Human review required',
        `The ${actor} stopped automatic processing and referred this version to staff.`,
        { origin },
      );
    case 'REVIEW_COMPLETED':
    case 'REVIEW_APPROVED':
      return described(
        'human',
        'Review approved',
        'Authorized staff approved this version. It returns to assignment and verification.',
      );
    case 'ADDITIONAL_INFORMATION_REQUIRED':
    case 'CORRECTION_REQUESTED':
      return described(
        'human',
        'Correction requested',
        'A staff member asked the customer to correct the request.',
      );
    case 'REVIEW_REJECTED':
      return described('human', 'Review rejected', 'A staff member declined the request and stopped processing.');
    case 'ESCALATED':
      return described(
        'human',
        'Review escalated',
        'Staff raised the priority. A human decision is still required.',
      );
    case 'REQUEST_NEEDS_CORRECTION':
      return described(origin, 'Correction needed', `${actor} returned the request for a customer correction.`);
    case 'AGENT_FAILED':
      return described(origin, 'Agent failure', `${actor || 'A worker'} stopped handling this assignment.`, {
        fault: true,
      });
    case 'VERIFICATION_FAILED':
    case 'SERVICE_FAILED':
      return described(origin, 'Processing stopped', `${actor} blocked the request at this stage.`, {
        fault: true,
      });
    default:
      return described(
        origin,
        readable(type),
        status ? `Recorded state changed to ${statusName(status).toLowerCase()}.` : 'Agent activity recorded.',
      );
  }
}

// Keep sub-millisecond order when multiple events commit in one transaction.
const micros = at => Date.parse(at) * 1000 + Number(at?.match(/\.\d{3}(\d{1,3})/)?.[1]?.padEnd(3, '0') || 0);
const processed = m => m.status === 'PROCESSED' && !!m.processed;

export function projectJourney(data) {
  const sim = data.execution_mode === 'SIM';
  const groups = new Map();
  for (const m of data.messages) {
    if (!groups.has(m.message_id)) groups.set(m.message_id, []);
    groups.get(m.message_id).push(m);
  }
  const remaining = new Set(data.events);
  const reviews = new Set(data.reviews);
  const failures = new Set(data.failures);
  const steps = [];
  // A single publication may have several subscribers. AgentEvent uses its own
  // event ID, so pair repeats in publication order by type and sender.
  for (const deliveries of groups.values()) {
    const m = deliveries[0];
    const ev = [...remaining].find(
      e =>
        e.event_type === m.event && e.sender_agent === m.sender && (!e.reason_code || e.reason_code === m.reason),
    );
    remaining.delete(ev);
    const review =
      m.event === 'REVIEW_APPROVED'
        ? [...reviews].findLast(
            r => r.review_decision === 'REVIEW_COMPLETED' && micros(r.created_at) <= micros(m.created),
          )
        : null;
    reviews.delete(review);
    if (m.event === 'AGENT_FAILED') {
      failures.delete([...failures].find(f => stripPool(f.agent_code) === m.sender));
    }
    const input = groups.get(m.cause)?.find(d => d.actor === m.sender && processed(d));
    const publication = describe(
      {
        id: m.message_id,
        at: m.created,
        type: m.event,
        sender: m.sender,
        previous: ev?.previous_state || (review ? 'HUMAN_REVIEW' : null),
        status: ev?.new_state || outputStates[m.event],
        reason: ev?.reason_code || m.reason,
        employee: review?.employee_code,
        version: m.version,
        deliveries,
        input,
        cause: m.cause,
      },
      data,
    );
    steps.push(publication);
    for (const d of deliveries) {
      if (d.status !== 'REJECTED' || d.result === 'STALE_VERSION') continue;
      steps.push({
        id: 'rejected-' + d.id,
        cause: m.message_id,
        at: d.processed,
        stage: {
          intake: 'intake',
          verification: 'verify',
          service: 'service',
          assignment: 'request',
          customer: 'notice',
          supervisor: 'supervisor',
        }[d.recipient],
        actor: 'Delivery policy',
        fault: true,
        version: d.version,
        reason: d.result,
        title: 'Delivery rejected',
        explanation: `The ${d.recipient} delivery was blocked.`,
        deliveries: [d],
        input: d,
      });
    }
  }
  for (const ev of remaining) {
    steps.push(
      describe(
        {
          id: ev.event_id,
          at: ev.timestamp,
          type: ev.event_type,
          sender: ev.sender_agent,
          reason: ev.reason_code,
          previous: ev.previous_state,
          status: ev.new_state || outputStates[ev.event_type],
        },
        data,
      ),
    );
  }
  for (const r of reviews) {
    const status = reviewStates[r.review_decision];
    steps.push(
      describe(
        {
          id: 'review-' + r.id,
          at: r.created_at,
          type: r.review_decision,
          employee: r.employee_code,
          previous: 'HUMAN_REVIEW',
          status,
          reason:
            r === data.reviews.at(-1) && status === data.request_status &&
            ['REJECTED_INPUT', 'NEEDS_CORRECTION'].includes(status)
              ? data.reason_code
              : null,
        },
        data,
      ),
    );
  }
  for (const c of data.corrections) {
    steps.push(
      describe(
        {
          id: 'correction-' + c.id,
          at: c.created_at,
          type: 'CORRECTION_REQUESTED',
          employee: c.employee_code,
          reason: c.correction_reason,
          status: 'NEEDS_CORRECTION',
        },
        data,
      ),
    );
  }
  for (const f of failures) {
    const sender = stripPool(f.agent_code);
    steps.push({
      id: 'failure-' + f.id,
      at: f.created_at,
      reason: f.failure_type,
      sender,
      stage: role(sender),
      actor: sender || 'Delivery monitor',
      fault: true,
      title: sender ? 'Agent failure' : 'Delivery failure',
      explanation: readable(f.failure_type) + '.',
    });
  }
  // Source receipts carry the gateway and destination audit references.
  for (const f of data.federation) {
    const path = [
      f.source_branch_id,
      f.gateway && 'Gateway',
      f.destination && f.destination_branch_id,
      f.destination && f.gateway && 'Gateway',
      f.gateway && f.source_branch_id,
    ]
      .filter(Boolean)
      .join(' → ');
    steps.push({
      id: 'federation-' + f.id,
      at: f.timestamp,
      actor: 'Branch federation',
      federation: f,
      stage: 'verify',
      title: f.confirmed ? 'Confirmed by branch' : 'No branch confirmation',
      explanation: path + ' · ' + (f.confirmed ? 'Confirmed' : 'Not confirmed'),
    });
  }
  steps.sort((a, b) => micros(a.at) - micros(b.at));
  // Place a recorded parent first even across clocks, preserving the
  // chronological order of independent actions.
  const byId = new Map(steps.map(s => [s.id, s]));
  function append(s) {
    if (!byId.delete(s.id)) return;
    if (byId.has(s.cause)) append(byId.get(s.cause));
    steps.push(s);
  }
  steps.splice(0).forEach(append);
  let partial = false;
  if (steps[0]?.type !== 'REQUEST_CREATED' || steps[0]?.reason === 'CUSTOMER_CORRECTION_RESUBMISSION') {
    partial = !sim;
    steps.unshift({
      id: 'created',
      stage: 'customer',
      at: data.created_at,
      actor: sim ? names.customer : 'Request record',
      title: sim ? 'Simulation request created' : 'Request registered',
      status: 'NEW',
      explanation: sim ? 'Mesa generated this synthetic request.' : 'Submission time comes from the saved request.',
    });
  }
  let state;
  for (const s of steps) {
    // The service gate can also request destination confirmation after verification.
    if (s.federation && state === 'VERIFIED') s.stage = 'service';
    if (state && s.previous && s.previous !== state) {
      partial = true;
      s.gap = true;
    }
    state = s.status || state;
    s.state = state;
  }
  if (state !== data.request_status) {
    partial = true;
    steps.push({
      id: 'state-' + data.request_status,
      at: data.completed_at || data.updated_at,
      stage: { COMPLETED: 'complete', HUMAN_REVIEW: 'human' }[data.request_status],
      title: 'Saved request state',
      actor: 'Request record',
      reason: data.reason_code,
      status: data.request_status,
      state: data.request_status,
      gap: true,
      explanation: 'The saved status is available. The transition was not recorded.',
    });
  }
  if (data.request_status === 'COMPLETED') {
    const expected = [
      'REQUEST_ASSIGNED',
      'REQUEST_ACCEPTED',
      'VERIFICATION_COMPLETED',
      'SERVICE_STARTED',
      'SERVICE_COMPLETED',
    ];
    if (expected.some(type => !steps.some(s => s.type === type))) partial = true;
    const receipt = data.messages.find(
      m => m.event === 'SERVICE_COMPLETED' && m.recipient === 'customer' && processed(m),
    );
    const notice = data.completion_notice[0];
    if (!receipt && !notice && data.execution_mode === 'LEGACY') partial = true;
    // Mesa timestamps the notice at transaction start. Display it after the
    // fulfillment in that same transaction, without inventing a later timestamp.
    if (receipt || notice)
      steps.push({
        id: 'notice',
        at: receipt?.processed || notice.created_at,
        stage: 'notice',
        actor: receipt ? names.customer : 'In-app notification',
        state: 'COMPLETED',
        title: 'Notification saved',
        input: receipt,
        sender: receipt?.actor,
        deliveries: receipt ? [receipt] : [],
        version: receipt?.version,
        explanation: sim
          ? 'Mesa saved a notice in the fulfillment transaction.'
          : 'An in-app completion notice was saved for the customer.',
      });
  }
  return { steps, partial };
}

export function frameAt(steps, index) {
  const states = {};
  const latest = {};
  const links = new Set();
  let owner, version, move, stage;
  for (const step of steps.slice(0, index + 1)) {
    move = null;
    if (step.gap) stage = null;
    if (
      step.type === 'REQUEST_CREATED' ||
      step.type === 'REVIEW_APPROVED' ||
      step.type === 'REVIEW_COMPLETED' ||
      (step.stage === 'supervisor' && step.type === 'REQUEST_CLASSIFIED')
    ) {
      owner = undefined;
      for (const node of ['request', 'verify', 'service', 'complete', 'notice']) delete states[node];
      if (step.type === 'REQUEST_CREATED') {
        delete states.intake;
        delete states.human;
      }
      for (const link of links) {
        if (
          step.type === 'REQUEST_CREATED' ||
          !['customer-intake', 'intake-request', 'verify-human'].includes(link)
        )
          links.delete(link);
      }
    }
    if (step.sender?.startsWith('RequestAgent')) owner = step.sender;
    if (step.version != null) version = step.version;
    const observer = step.deliveries?.find(m => m.recipient === 'supervisor' && processed(m));
    if (observer && !states.supervisor) states.supervisor = 'observed';
    if (observer && states.supervisor === 'observed')
      latest.supervisor = {
        ...step,
        input: observer,
        type: null,
        title: 'Delivery observed',
        sender: observer.actor,
        reason: observer.reason,
        actor: names.supervisor,
        deliveries: [observer],
      };
    for (const node of [step.origin, step.stage].filter(Boolean)) {
      if (stage && node !== stage) {
        links.add(stage + '-' + node);
        move = [stage, node];
      }
      latest[node] = step;
      states[node] = 'done';
      stage = node;
    }
    if (!step.stage) stage = null;
    if (step.fault || tone(step.status) === 'failed') states[stage] = 'failed';
    else if (tone(step.status) === 'waiting') states[stage] = 'waiting';
  }
  if (states[stage] === 'done') states[stage] = 'current';
  return { states, latest, move, links, owner, version, stage };
}

export function evidence(step) {
  const deliveries = step?.deliveries || [];
  const verified = m => processed(m) && m.rules?.includes('Signature, GCM and event policy');
  return {
    encrypted: deliveries.length > 0 && deliveries.every(m => m.encrypted),
    verified: deliveries.length > 0 && deliveries.every(verified),
    processed: deliveries.filter(processed).length,
    total: deliveries.length,
  };
}
