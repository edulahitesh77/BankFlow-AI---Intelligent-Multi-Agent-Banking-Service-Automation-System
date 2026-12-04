import { test } from 'node:test';
import assert from 'node:assert/strict';
import { evidence, frameAt, projectJourney } from '../frontend/src/pages/bank/components/visualizer/journey.js';

const at = i => new Date(1000 * i).toISOString();
const record = {
  execution_mode: 'LIVE',
  service_type: 'CHEQUE_BOOK',
  created_at: at(0),
  updated_at: at(90),
  events: [],
  reviews: [],
  corrections: [],
  messages: [],
  failures: [],
  federation: [],
  completion_notice: [],
};
const message = (i, event, sender, extra) => ({
  message_id: 'm' + i,
  event,
  sender,
  created: at(i),
  version: 0,
  ...extra,
});
const start = message(1, 'REQUEST_CREATED', 'AGT-CUST-SIM-01');
const intake = message(2, 'REQUEST_CLASSIFIED', 'AGT-INTAKE-01');

test('One referral for two subscribers. One authorized decision for a review record and its message.', () => {
  const referral = message(2, 'HUMAN_REVIEW_REQUIRED', 'AGT-INTAKE-01', { recipient: 'customer' });
  const { steps, partial } = projectJourney({
    ...record,
    request_status: 'QUEUED',
    events: [{ event_type: referral.event, sender_agent: referral.sender, new_state: 'HUMAN_REVIEW' }],
    messages: [
      start,
      referral,
      { ...referral, recipient: 'supervisor' },
      message(4, 'REVIEW_APPROVED', 'StaffReview'),
      message(5, 'REQUEST_ASSIGNED', 'RequestAgent_2'),
    ],
    reviews: [
      { id: 10, review_decision: 'ESCALATED', created_at: at(3), employee_code: 'EMP-1' },
      { id: 11, review_decision: 'REVIEW_COMPLETED', created_at: at(4), employee_code: 'EMP-2' },
    ],
  });
  assert.equal(partial, false);
  assert.equal(steps.length, 5);
  assert.equal(steps[1].deliveries.length, 2);
  assert.equal(steps[3].employee, 'EMP-2');
  assert.equal(frameAt(steps, 2).states.human, 'waiting');
  assert.deepEqual(frameAt(steps, 4).move, ['human', 'request']);
});

test('Customer correction returns to intake on a new version', () => {
  const { steps } = projectJourney({
    ...record,
    request_status: 'CLASSIFIED',
    messages: [
      start,
      message(2, 'REQUEST_NEEDS_CORRECTION', intake.sender),
      message(3, start.event, start.sender, { reason: 'CUSTOMER_CORRECTION_RESUBMISSION', version: 1 }),
      message(4, intake.event, intake.sender, { version: 1 }),
    ],
  });
  assert.equal(frameAt(steps, 1).states.intake, 'waiting');
  assert.equal(steps[2].title, 'Customer correction');
  assert.deepEqual(frameAt(steps, 2).move, ['intake', 'customer']);
  assert.equal(frameAt(steps, 3).version, 1);
});

test('Failure and recovery preserve the old worker, new worker and causal order', () => {
  const { steps } = projectJourney({
    ...record,
    request_status: 'QUEUED',
    failures: [{ id: 1, agent_code: 'L.RequestAgent_1', created_at: at(4) }],
    messages: [
      start,
      intake,
      message(3, 'REQUEST_ASSIGNED', 'RequestAgent_1'),
      message(4, 'AGENT_FAILED', 'RequestAgent_1'),
      message(5, 'REQUEST_CLASSIFIED', 'AGT-SUPERVISOR-01', { version: 1, cause: 'm4' }),
      message(6, 'REQUEST_ASSIGNED', 'RequestAgent_3', { version: 1, cause: 'm5', created: at(4.5) }),
    ],
  });
  assert.equal(steps.length, 6);
  assert.equal(frameAt(steps, 3).states.request, 'failed');
  assert.equal(frameAt(steps, 3).owner, 'RequestAgent_1');
  assert.deepEqual(frameAt(steps, 4).move, ['request', 'supervisor']);
  assert.deepEqual(frameAt(steps, 5).move, ['supervisor', 'request']);
  assert.equal(frameAt(steps, 5).owner, 'RequestAgent_3');
  assert.equal(frameAt(steps, 5).version, 1);
});

test('Partial history does not claim unrecorded stages, notifications or security checks', () => {
  const { steps, partial } = projectJourney({ ...record, request_status: 'COMPLETED' });
  assert.equal(partial, true);
  assert.deepEqual(
    steps.map(s => s.stage),
    ['customer', 'complete'],
  );
  assert.equal(frameAt(steps, 1).states.verify, undefined);
  assert.equal(frameAt(steps, 1).move, null);
  assert.equal(evidence(steps[1]).verified, false);
  const msg = {
    ...start,
    encrypted: true,
    status: 'PROCESSED',
    processed: at(1),
    rules: ['Signature, GCM and event policy'],
  };
  assert.equal(evidence({ deliveries: [msg] }).verified, true);
  assert.equal(evidence({ deliveries: [msg, { ...msg, status: 'REJECTED' }] }).verified, false);
});
