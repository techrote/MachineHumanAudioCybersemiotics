'use strict';
// Synthetic integer microsecond clocks only. Software markers are not physical
// onset, transport/delivery, participant input, or perceptual evidence.
const PLAY = 'fixture/play/v1', CAP = 'fixture/capture/v1';
const DEADLINE = 5_000_000n;
const fail = reason => ({reason, delivery: 'unknown'});

function witness({plan, markers, response, anchors}) {
  if (markers.length !== 1)
    return fail(markers.length ? 'duplicate_marker' : 'missing_marker');
  const [marker] = markers;
  if (typeof plan.token !== 'string' || !plan.token || plan.token !== marker.token || plan.token !== response.token)
    return fail('wrong_token');
  if (marker.kind !== 'synthetic_software_output') return fail('not_output_marker');
  // Fixture allowlist only; matching names do not authenticate real clocks.
  if (plan.clock !== PLAY || marker.clock !== PLAY || response.clock !== CAP ||
      anchors.length !== 2 || anchors.some(a => a.playClock !== PLAY || a.captureClock !== CAP))
    return fail('unqualified_clock');

  const [lo, hi] = anchors;
  const ticks = [plan.trigger, plan.onset, marker.tick, response.tick,
    lo.play, hi.play, lo.capture, hi.capture];
  if (ticks.some(t => typeof t !== 'bigint' || t < 0n)) return fail('invalid_tick');
  if (hi.play <= lo.play || hi.capture <= lo.capture) return fail('invalid_anchor_order');
  const deadline = plan.trigger + DEADLINE;
  if (lo.play > plan.trigger || hi.play < deadline ||
      plan.onset < plan.trigger || plan.onset > hi.play ||
      marker.tick < plan.trigger || marker.tick > hi.play ||
      response.tick < lo.capture || response.tick > hi.capture)
    return fail('outside_witness_span');

  const offset = lo.capture - lo.play;
  const drift = hi.capture - hi.play - offset;
  // A changed anchor offset invalidates the diagnostic comparison, not the event.
  // Equal offsets at two points are not proof of real intra-span stability.
  if (drift !== 0n) return {...fail('clock_drift'), drift};
  const responsePlayTick = response.tick - offset;
  if (responsePlayTick < plan.trigger) return fail('before_trigger');
  return {
    reason: responsePlayTick <= deadline ? 'timely' : 'late',
    delivery: 'unknown',
    plannedOnset: plan.onset,
    observedSoftwareMarker: marker.tick,
    softwareMarkerLag: marker.tick - plan.onset,
    responseSinceTrigger: responsePlayTick - plan.trigger,
  };
}

function checks(test, assert) {
  const fixture = () => ({
    plan: {token: 't1', clock: PLAY, trigger: 1_000_000n, onset: 1_250_000n},
    markers: [{token: 't1', clock: PLAY, kind: 'synthetic_software_output', tick: 1_250_017n}],
    response: {token: 't1', clock: CAP, tick: 6_000_200n},
    anchors: [
      {playClock: PLAY, captureClock: CAP, play: 900_000n, capture: 900_200n},
      {playClock: PLAY, captureClock: CAP, play: 6_100_000n, capture: 6_100_200n},
    ],
  });
  test('exact inclusive cutoff independent of software marker lag', () => {
    const r = witness(fixture());
    assert.equal(r.reason, 'timely'); assert.equal(r.delivery, 'unknown');
    assert.equal(r.responseSinceTrigger, 5_000_000n);
    assert.equal(r.softwareMarkerLag, 17n);
    assert.equal(r.plannedOnset, 1_250_000n);
    assert.equal(r.observedSoftwareMarker, 1_250_017n);
  });
  const cases = [
    ['one tick late', x => { x.response.tick++; }, 'late'],
    ['one tick anchor drift, same boundary input', x => { x.anchors[1].capture++; }, 'clock_drift', 1n],
    ['negative anchor drift', x => { x.anchors[1].capture--; }, 'clock_drift', -1n],
    ['wrong marker token', x => { x.markers[0].token = 't2'; }, 'wrong_token'],
    ['wrong response token', x => { x.response.token = 't2'; }, 'wrong_token'],
    ['missing marker cannot use planned onset', x => { x.markers.length = 0; }, 'missing_marker'],
    ['identical duplicate marker', x => { x.markers.push({...x.markers[0]}); }, 'duplicate_marker'],
    ['wrong capture clock with plausible ticks', x => { x.response.clock = 'other'; }, 'unqualified_clock'],
    ['wrong anchor identity', x => { x.anchors[1].playClock = 'other'; }, 'unqualified_clock'],
    ['planned onset mislabeled as observation', x => { x.markers[0].kind = 'planned_onset'; }, 'not_output_marker'],
    ['fractional tick', x => { x.response.tick = 6_000_200.5; }, 'invalid_tick'],
    ['no extrapolation', x => { x.response.tick = 6_100_201n; }, 'outside_witness_span'],
    ['valid span but before trigger', x => { x.response.tick = 999_999n; }, 'before_trigger'],
    ['reversed anchors', x => { x.anchors.reverse(); }, 'invalid_anchor_order'],
  ];
  for (const [name, modify, expected, drift] of cases) test(name, () => {
    const x = fixture();
    modify(x);
    const r = witness(x);
    assert.equal(r.reason, expected);
    assert.equal(r.delivery, 'unknown');
    if (drift !== undefined) assert.equal(r.drift, drift);
  });
}

module.exports = {witness, checks};
if (require.main === module) checks(require('node:test'), require('node:assert/strict'));
