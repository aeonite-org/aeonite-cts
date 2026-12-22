// Experimental observation protocol. The optional adapter receives inputs only.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import test from 'node:test';
import { prepare } from './sansa_standalone_examples.mjs';

const root = new URL('../cts/sansa/v1/', import.meta.url);
const track = process.env.SANSA_STANDALONE_TRACK ?? 'semantic';
assert(['semantic', 'execution-budget'].includes(track), 'Unknown SANSA_STANDALONE_TRACK');
const budget = track === 'execution-budget';
const id = budget ? 'standalone-budget' : 'standalone';
const lane = 'sansa-' + id;
const manifest = JSON.parse(readFileSync(new URL(lane + '-cts.v1.next.json', root)));
const { meta, suites, proposals } = manifest;
assert.equal(meta.track, track);
assert.equal(meta.lane, lane);
assert.equal(meta.sut_protocol, 'sansa-standalone-v0.1');
assert.deepEqual(meta.conformance, { surface: 'experimental', experimental_default: 'exclude' });
assert.match(meta.roadmap_revision, /^[a-f0-9]{40}$/);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const roadmap = process.env.SANSA_STANDALONE_ROADMAP;
assert.deepEqual(proposals.map(p => p.file), ['Namespaces', 'Semantic-Values', 'Graph'].map(
  name => 'sansa/proposals/SANSA.' + name + '.md'));
for (const ref of proposals) {
  assert.match(ref.content_sha256, /^[a-f0-9]{64}$/);
  if (roadmap) assert.equal(sha(readFileSync(resolve(roadmap, ref.file))), ref.content_sha256, ref.file);
}
assert.equal(suites.length, 1);
assert.equal(suites[0].id, id);
assert.equal(suites[0].file, 'suites/' + id + '-candidate.json');
const bytes = readFileSync(new URL(suites[0].file, root));
assert.equal(sha(bytes), suites[0].content_sha256);
const suite = JSON.parse(bytes);
assert.equal(suite.track, track);
assert.equal(suite.id, id);
const adapter = process.env.SANSA_STANDALONE_ADAPTER;
const filter = process.env.SANSA_STANDALONE_IDS;
const selected = filter === undefined ? null : new Set(filter.split(','));
const run = adapter ? (await import(pathToFileURL(resolve(adapter)))).run : prepare;
assert.equal(typeof run, 'function');
const cases = new Set();
const admission = new Map();
if (budget) {
  for (const op of ['one-hop', 'distinct-paths']) {
    for (const [cap, label] of ['zero', 'short', 'exact', 'spare'].entries()) {
      admission.set('g9-' + op + '-' + label, { op, cap });
    }
    admission.set('g9-' + op + '-empty', { op, cap: 0 });
  }
  admission.set('g9-one-hop-parallel', { op: 'one-hop', cap: 2 });
  admission.set('g9-distinct-paths-repeated', { op: 'distinct-paths', cap: 1 });
  for (const op of ['enumerate', 'one-hop']) {
    const prefix = 'g18-' + op + '-';
    for (const [label, cap] of [['empty', 0], ['single', 1], ['mixed', 1]]) {
      admission.set(prefix + label, { op, cap });
    }
    for (const pair of ['different', 'parallel']) {
      for (const [cap, label] of ['zero', 'short', 'exact', 'spare'].entries()) {
        admission.set(prefix + pair + '-' + label, { op, cap });
      }
    }
  }
}
// Plan controls have their own inventory. They cannot fill a missing
// logical-only case, even where a physical allowance has the same number.
const lookups = new Map();
for (const plan of ['scan', 'index', 'scan-and-index']) {
  if (!budget) {
    for (const group of ['g9-lookup-repeat', 'g9-lookup-converge', 'g18-lookup-parallel']) {
      lookups.set(group + '-' + plan, { plan, group });
    }
    continue;
  }
  // Workload totals for one full scan, matching postings and bucket requests.
  for (const [name, op, scans, hits, prefixes] of [
    ['g9-repeat', 'one-hop', 2, 2, 2],
    ['g18-enumerate', 'enumerate', 1, 1, 1],
    ['g18-hop', 'one-hop', 1, 1, 1],
    ['g18-miss', 'one-hop', 2, 1, 1],
    ['g18-empty', 'one-hop', 1, 0, 1],
  ]) {
    const reads = plan === 'scan' ? scans : plan === 'index' ? hits : scans + hits;
    for (const [label, unit, cost] of [['examined', 'maxExamined', reads],
      ['buckets', 'maxIndexLookups', plan === 'scan' ? 0 : prefixes]]) {
      for (const [suffix, cap] of [['short', cost - 1], ['exact', cost]]) {
        if (cap < 0) continue;
        lookups.set([name, label, plan, suffix].join('-'), { plan, op, limit: { [unit]: cap } });
      }
    }
  }
}
if (budget) {
  for (const id of ['g9-one-hop-exact', 'g9-one-hop-short', 'g18-enumerate-single',
    'g18-one-hop-single', 'g18-enumerate-parallel-short', 'g18-one-hop-parallel-short']) {
    const { op, cap } = admission.get(id);
    lookups.set(id + '-overlap', { plan: 'scan-and-index', op, limit: { maxResults: cap }, original: id });
  }
}
// G1 uses its own workloads and cannot satisfy any earlier admission gate.
const split = [['R3', 'R2'], ['R1', 'R4', 'R5']];
const contacts = {
  expand: { depth: 2 },
  sequence: { declarationIndices: [0, 0] },
  split: { declarations: split, declarationIndices: [1, 0] },
  dead: { declarations: split, declarationIndices: [0, 1] },
  repeated: { declarationIndices: [0, 0], repeat: [0, 0] },
};
for (const [plan, examined, buckets] of [['scan', 15, 0], ['index', 4, 3], ['scan-and-index', 19, 3]]) {
  if (!budget) {
    for (const workload of Object.keys(contacts)) {
      lookups.set('g1-' + workload + '-' + plan, { plan, workload, group: 'g1-' + workload });
    }
    continue;
  }
  for (const [workload, size] of [['expand', 4], ['sequence', 2], ['dead', 0]]) {
    const caps = size ? { zero: 0, short: size - 1, exact: size, spare: size + 1 } : { zero: 0 };
    for (const [label, cap] of Object.entries(caps)) {
      lookups.set(['g1', workload, plan, label].join('-'), {
        plan, workload, op: workload === 'expand' ? 'expand' : 'sequence', limit: { maxResults: cap },
      });
    }
  }
  // The split route only expands Alice and Bob. Both have a posting
  // that matches the source but belongs to the other declaration.
  const splitCost = plan === 'scan' ? 10 : plan === 'index' ? 4 : 14;
  for (const [label, cap] of [['short', splitCost - 1], ['exact', splitCost]]) {
    lookups.set(['g1-split-examined', plan, label].join('-'),
      { plan, workload: 'split', op: 'sequence', limit: { maxExamined: cap } });
  }
  const costs = { maxStarts: 2, maxDepth: 2, maxFrontier: 2, maxVisitedNodes: 3, maxRetainedSteps: 6,
    maxExamined: examined, maxIndexLookups: buckets };
  for (const [unit, cost] of Object.entries(costs)) {
    const slug = unit.replace(/[A-Z]/g, c => '-' + c.toLowerCase());
    for (const [label, cap] of [['short', cost - 1], ['exact', cost]]) {
      if (cap >= 0) lookups.set(['g1', slug, plan, label].join('-'),
        { plan, workload: unit === 'maxStarts' ? 'repeated' : 'sequence', op: 'sequence', limit: { [unit]: cap } });
    }
  }
}
// Pin policies and workloads independently of adapter output and ID filtering.
assert.deepEqual(suite.edgeSets.g12, [
  { id: 'R3', source: 'bob', target: 'carol' },
  { id: 'R1', source: 'alice', target: 'bob' },
]);
const bounded = new Map();
for (const [lookupPlan, cost, adjacent] of [['scan', 15, 2], ['index', 4, 0], ['scan-and-index', 19, 3]]) {
  for (const completion of ['strict', 'bounded']) {
    function control(label, limit) {
      const hop = label.startsWith('lookup');
      const family = hop || label.startsWith('frontier') ? 'G12' : 'G11';
      bounded.set([family.toLowerCase(), label, lookupPlan, completion].join('-'), {
        case: family, people: 'contacts', edges: hop ? 'g12' : 'g1',
        predicate: { type: 'symbol', value: 'knows' }, repeat: [0], lookupPlan, completion,
        name: hop ? 'Bob' : label === 'absent' ? 'Absent' : 'Carol',
        ...(!hop && { depth: 2 }), ...(limit && { operation: hop ? 'one-hop' : 'expand', limit }),
      });
    }
    if (!budget) {
      control('carol');
      if (completion === 'bounded') {
        control('absent');
        control('lookup');
      }
      continue;
    }
    control('work-one', { maxExamined: 1 });
    control('work-fit', { maxExamined: cost });
    for (const maxResults of [1, 2, 4]) control('results-' + maxResults, { maxResults });
    control('lookup-one', { maxExamined: 1 });
    if (lookupPlan === 'scan-and-index') control('lookup-rediscovery', { maxExamined: 2 });
    control('lookup-adjacent', { maxExamined: adjacent });
    for (const maxFrontier of [1, 2]) control('frontier-' + maxFrontier, { maxFrontier });
  }
}
const parity = new Map();
const ids = new Set();
for (const row of suite.tests) {
  assert(row.id && !ids.has(row.id));
  ids.add(row.id);
  const { input, expected } = row;
  assert.equal(Object.hasOwn(input, 'limit'), budget);
  assert.equal(Object.hasOwn(input, 'operation'), budget);
  assert.ok(Array.isArray(suite.fixtures[input.people]));
  const lookup = lookups.get(row.id);
  const boundary = bounded.get(row.id);
  if (boundary) {
    assert.deepEqual(input, boundary);
    bounded.delete(row.id);
  } else if (lookup) {
    assert.equal(input.lookupPlan, lookup.plan);
    assert.equal(input.case, row.id.split('-')[0].toUpperCase());
    assert.equal(input.operation, lookup.op);
    assert.deepEqual(input.limit, lookup.limit);
    const { lookupPlan, ...logical } = input;
    if (lookup.workload) {
      const { operation, limit, ...selection } = logical;
      assert.deepEqual(selection, { case: 'G1', people: 'contacts', edges: 'g1',
        predicate: { type: 'symbol', value: 'knows' }, repeat: [0], ...contacts[lookup.workload] });
    } else if (lookup.limit && !lookup.original) {
      const { limit, ...workload } = logical;
      const group = row.id.split(/-(?:examined|buckets)-/)[0];
      if (!parity.has(group)) parity.set(group, workload);
      assert.deepEqual(workload, parity.get(group));
    }
    if (lookup.original) {
      assert.deepEqual({ id: lookup.original, input: logical, expected },
        suite.tests.find(t => t.id === lookup.original));
    }
    if (lookup.group === 'g9-lookup-converge') {
      assert.equal(input.query, 'from paths order by depth select .');
      assert(!Object.hasOwn(input, 'indices'), 'Convergence must observe every Query row');
    }
    if (lookup.group) {
      const pair = { input: logical, expected };
      if (!parity.has(lookup.group)) parity.set(lookup.group, pair);
      assert.deepEqual(pair, parity.get(lookup.group));
    }
    lookups.delete(row.id);
  } else {
    assert(!Object.hasOwn(input, 'lookupPlan'));
  }
  if (!lookup && budget && ['G9', 'G18'].includes(input.case)) {
    assert(row.id.startsWith(input.case.toLowerCase() + '-'));
    const control = admission.get(row.id);
    assert(control, 'Unknown admission control: ' + row.id);
    assert.equal(input.operation, control.op);
    assert.deepEqual(input.limit, { maxResults: control.cap });
    admission.delete(row.id);
  }
  if (budget && input.case === 'G16') {
    const n = input.operation === 'enumerate-symbols' ? 3 : 2;
    const suffix = row.id.split('-').at(-1);
    const caps = { zero: 0, short: n - 1, exact: n, spare: n + 1, empty: 0 };
    const unit = input.operation === 'count-matches' ? 'maxInputs' : 'maxResults';
    assert.equal(row.id, 'g16-' + input.operation + '-' + suffix);
    assert.deepEqual(input.limit, { [unit]: caps[suffix] });
  }
  const family = budget && input.case === 'G16' ? 'G16/' + input.operation : input.case;
  const key = family + (budget ? '/' + (row.id.endsWith('-empty') ? 'empty' : Object.values(input.limit)[0]) : '');
  if (!lookup && !boundary) cases.add(key);
  if (selected && !selected.has(row.id)) continue;
  test([adapter ? 'adapter' : 'preparation', track, row.id].join(' / '), async () => {
    const prepared = { ...input, people: suite.fixtures[input.people] };
    if (typeof input.edges === 'string') {
      prepared.edges = suite.edgeSets[input.edges];
      assert(Array.isArray(prepared.edges));
    }
    const request = structuredClone(prepared);
    const observed = await run(request);
    assert.deepStrictEqual(observed, expected);
  });
}
assert.deepEqual([...bounded.keys()], [], 'Missing bounded controls');
assert.deepEqual([...lookups.keys()], [], 'Missing lookup controls');
assert.deepEqual([...admission.keys()], [], 'Missing admission controls');
const core = ['N0', 'V0', 'G0', 'S1', 'G26', 'G27'];
assert.deepEqual(cases, new Set(budget ? [
  ...['enumerate-symbols', 'match-symbols', 'count-matches', 'project-repeat'].flatMap(op => {
    const n = op === 'enumerate-symbols' ? 3 : 2;
    return [0, n - 1, n, n + 1, 'empty'].map(cap => 'G16/' + op + '/' + cap);
  }),
  'G9/0', 'G9/1', 'G9/2', 'G9/3', 'G9/empty',
  'G18/0', 'G18/1', 'G18/2', 'G18/3', 'G18/empty',
  'G7/0', 'G7/2', 'G7/3', 'G7/4', 'G7/empty',
  'G20/0', 'G20/7', 'G20/8', 'G20/9', 'G20/empty',
  ...core.flatMap(c => [0, 1, 2, 3, 'empty'].map(n => c + '/' + n))]
  : [...core, 'G3', 'G7', 'G9', 'G16', 'G20', 'G25', 'G0a', 'G0b', 'G0c']));

for (const suffix of budget ? ['zero', 'short', 'exact', 'spare', 'empty']
  : ['ordered', 'permuted', 'typed', 'incomplete-zero', 'missing', 'container', 'binding']) {
  assert(ids.has('g7-' + suffix), 'Missing G7 control: ' + suffix);
}
for (const suffix of budget ? ['zero', 'short', 'exact', 'spare', 'repeat', 'empty']
  : ['direct', 'descending', 'subset', 'repeat', 'empty']) {
  assert(ids.has('g20-' + suffix), 'Missing G20 control: ' + suffix);
}
if (!budget) {
  for (const id of ['g9-repeated', 'g9-incomplete', 'g9-empty', 'g9-parallel', 'g9-extracted', 'g9-declarations',
    'g3-forward', 'g3-reverse', 'g16-select', 'g16-repeat', 'g16-typed', 's1-local-reorder', 's1-query-order', 's1-detached-rename', 'g0c-mixed', 'g0c-value-filter',
    'g25-ordinary-entries', 'g26-request', 'g26-pin', 'g26-both', 'g26-empty-starts', 'g26-missing',
    'g26-mismatch', 'g26-mixed-late', 'g26-mixed-first', 'g26-conflict', 'g26-empty-constraint',
    'g26-duplicate-version', 'g27-complete-hit', 'g27-complete-zero', 'g27-incomplete-hit',
    'g27-incomplete-zero', 'g27-strict']) {
    assert(ids.has(id), 'Missing semantic control: ' + id);
  }
}
if (selected) {
  for (const id of selected) assert(ids.has(id), 'Unknown ID on this track: ' + id);
}
