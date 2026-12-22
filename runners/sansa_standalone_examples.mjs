// Small fixture model, independent of SANSA. Only the literal forms below
// are supported. Its outputs check the examples, never implementation claims.
import assert from 'node:assert/strict';

const address = i => '$.people[' + i + ']';
const nameAt = i => address(i) + '.name';

function projection({ people, query, repeat }) {
  assert.equal(query, 'from $.people.* select .name');
  const records = people.map(({ name }, i) => ({
    ordinal: i, candidate: address(i),
    selected: [{ address: nameAt(i), type: 'string', value: name }],
  }));
  const groups = new Map();
  for (const [ordinal, i] of repeat.entries()) {
    if (!groups.has(i)) groups.set(i, { address: records[i].selected[0].address, contributors: [] });
    groups.get(i).contributors.push(ordinal);
  }
  return { records, count: records.length, complete: true, distinct: [...groups.values()] };
}

function namespace({ people, address: target, missing }) {
  let closed = false;
  function resolve(path) {
    if (closed) throw new Error('unavailable');
    const [, index, key] = /^\$\.people\[(\d+)\]\.(\w+)$/.exec(path);
    const row = people[index];
    return row && Object.hasOwn(row, key) ? [{ address: path, value: row[key] }] : [];
  }
  function close() { closed = true; return 'ok'; }
  const result = { resolved: resolve(target), missing: resolve(missing),
    names: people.map((_, i) => resolve(nameAt(i))[0].value), complete: true };
  result.close = [close(), close()];
  try { resolve(target); } catch (error) { result.afterClose = error.message; }
  return result;
}

function* steps({ starts, predicates, people }) {
  assert.equal(people.length, 2);
  for (const [ordinal, start] of starts.entries()) {
    assert(people[start]);
    if (start === 0) {
      for (const edge of predicates.keys()) yield { ordinal, edge, orientation: 'forward', end: address(1) };
    }
  }
}

function mixed({ predicates, equals }) {
  if (!equals) return { relationships: predicates, complete: true };
  const narrowed = [];
  let incompatible = false;
  for (const [i, predicate] of predicates.entries()) {
    if (predicate.type !== equals.type) incompatible = true;
    else if (predicate.value === equals.value) narrowed.push(i);
  }
  assert(incompatible);
  return { relationships: predicates, unrestricted: { error: 'incompatible-comparison' }, narrowed };
}

function identity(people, key) {
  const matches = people.map((row, i) => row.id === key ? i : -1).filter(i => i >= 0);
  assert.equal(matches.length, 1, 'unique structural identity required');
  return matches[0];
}

function* expand({ people, edges, predicate, depth, selector }) {
  assert.deepEqual(predicate, { type: 'symbol', value: 'knows' });
  assert.equal(selector, '$.people.\\alice\\');
  yield* walk(people, edges, depth, identity(people, 'alice'));
}

function* walk(people, edges, depth, start) {
  let frontier = [{ end: start, edges: [] }];
  for (let hop = 0; hop < depth; hop++) {
    const next = [];
    for (const prefix of frontier) {
      for (const [i, edge] of edges.entries()) {
        if (identity(people, edge.source) !== prefix.end) continue;
        const path = { end: identity(people, edge.target), edges: [...prefix.edges, i] };
        yield path;
        next.push(path);
      }
    }
    frontier = next;
  }
}

function read(input) {
  const { people, edges, query } = input;
  const [, name] = /^from paths where end[.]name == "(Carol|Cora)" order by depth select [.]$/.exec(query);
  const expanded = Array.from(expand(input));
  const paths = input.queryOrder ? input.queryOrder.map(i => expanded[i]) : expanded;
  const selected = paths.filter(p => people[p.end].name === name)
    .sort((a, b) => a.edges.length - b.edges.length);
  if (input.queryOrder) {
    assert.deepEqual([...input.queryOrder].sort((a, b) => a - b), expanded.map((_, i) => i));
    return {
      paths: expanded.map(p => p.edges.map(i => edges[i].id)),
      selected: selected.map(p => ({
        ordinal: paths.indexOf(p), depth: p.edges.length,
        evidence: p.edges.map(i => '$.edges[' + i + ']'), end: address(p.end),
      })),
      complete: true,
    };
  }
  assert.equal(selected.length, 1);
  const [path] = selected;
  return {
    snapshot: Symbol(), copy: { type: 'string', value: people[path.end].name, complete: true },
    observed: { start: address(identity(people, 'alice')),
      paths: paths.map(p => p.edges.map(i => edges[i].id)),
      selected: selected.map(p => paths.indexOf(p)), depth: path.edges.length,
      evidence: path.edges.map(i => '$.edges[' + i + ']'), end: address(path.end), complete: true },
  };
}

function reorder(input) {
  const before = read(input);
  const people = input.peopleOrder.map(i => ({ ...input.people[i] }));
  if (input.rename) people[identity(people, input.rename.id)].name = input.rename.name;
  const after = read({ ...input, people, query: input.afterQuery ?? input.query,
    edges: input.edgeOrder.map(i => input.edges[i]) });
  return { before: before.observed, after: after.observed,
    distinctSnapshots: before.snapshot !== after.snapshot, detachedAfterClose: before.copy,
    ...(input.rename ? { reopened: after.copy } : {}) };
}

// Only logical result/input charges. This does not model physical scan cost.
// The preparation model checks example data only. Lifecycle refusals are
// prescribed observations that a live adapter must obtain from the runtime.
function ordinaryEntries(input) {
  const paths = [...expand({ ...input, selector: '$.people.\\alice\\' })];
  const entry = {
    paths: paths.map(p => p.edges.map(i => input.edges[i].id)),
    ends: paths.filter(p => input.people[p.end].name === requestedName(input)).map(p => address(p.end)),
    complete: true, empty: { type: 'pathSet', count: 0, complete: true },
  };
  return { local: entry, provider: entry, foreign: 'incompatible', closed: 'unavailable' };
}

function applicability({ declarations, viewVersion, schemaVersion, emptyStarts, emptyEvidence }) {
  const refuse = error => ({ error, evidenceRead: false });
  if (viewVersion !== undefined && schemaVersion !== undefined && viewVersion !== schemaVersion) {
    return refuse('incompatible');
  }
  const version = viewVersion ?? schemaVersion;
  for (const { schemaVersions: versions } of declarations) {
    if (versions === undefined) continue;
    if (!Array.isArray(versions) || !versions.length || new Set(versions).size !== versions.length ||
        versions.some(v => typeof v !== 'string' || !v)) return refuse('invalid-mapping');
    if (!versions.includes(version)) return refuse('unsupported');
  }
  const ids = declarations.map(d => d.id);
  return { schemaVersion: version, declarations: ids, paths: emptyStarts || emptyEvidence ? [] : ids,
    complete: true, evidenceRead: !emptyEvidence };
}

function requestedName(input) {
  const match = /^from paths where end[.]name == "(Carol|Absent)" order by depth select [.]$/.exec(input.query);
  assert(match);
  return match[1];
}

function repeated(input) {
  const { people, edges, predicate, depth, repeat } = input;
  assert.deepEqual(predicate, { type: 'symbol', value: 'knows' });
  let frontier = repeat.map((end, start) => ({ end, start, evidence: [] }));
  const paths = [];
  for (let i = 0; i < depth; i++) {
    frontier = frontier.flatMap(p => edges.filter(e => e.source === people[p.end].id)
      .map(e => ({ end: identity(people, e.target), start: p.start, evidence: [...p.evidence, e.id] })));
    paths.push(...frontier);
  }
  return paths;
}

function provenance(input) {
  if (!input.coverage.complete && !input.allowIncompleteStarts) return { error: 'incompatible' };
  const paths = repeated(input);
  const name = requestedName(input);
  assert.deepEqual([...input.queryOrder].sort((a,b) => a-b), paths.map((_, i) => i));
  const selected = input.queryOrder.map((i, ordinal) => ({ ...paths[i], ordinal }))
    .filter(p => input.people[p.end].name === name)
    .sort((a,b) => a.evidence.length - b.evidence.length);
  const groups = new Map();
  for (const { end, ...origin } of selected) {
    if (!groups.has(end)) groups.set(end, []);
    groups.get(end).push(origin);
  }
  const ends = Array.from(groups, ([i, contributors]) => ({ end: address(i), contributors }));
  return { ...input.coverage, count: ends.length, ends };
}

function projectDepth(input) {
  if (input.bindingQuery) {
    assert.equal(input.bindingQuery, 'from $.people[2] where .depth > 4000 select .');
    assert.equal(input.invalidQuery, 'from $.people[2] order by depth select .');
    return { selected: BigInt(input.people[2].depth) > 4000n ? [address(2)] : [], bareDepth: 'rejected' };
  }
  const [, threshold] = /^from paths where end\.depth > (\d+) order by depth select \{ location = end\.name oceanDepth = end\.depth depth = depth \}$/.exec(input.query);
  const paths = [...expand(input)];
  const order = input.queryOrder ?? paths.map((_, i) => i);
  assert.deepEqual([...order].sort((a, b) => a - b), paths.map((_, i) => i));
  const hits = [];
  for (const [ordinal, index] of order.entries()) {
    const { end, edges } = paths[index];
    const { name, depth } = input.people[end];
    if (typeof depth === 'object') return { error: 'invalid-comparison' };
    if (BigInt(depth) > BigInt(threshold)) hits.push({ ordinal, edges, name, depth });
  }
  hits.sort((a, b) => a.edges.length - b.edges.length);
  if (input.limit) {
    assert.equal(input.operation, 'project-depth');
    assert.deepEqual(Object.keys(input.limit), ['maxResults']);
    const cap = input.limit.maxResults;
    assert(Number.isSafeInteger(cap) && cap >= 0);
    if (hits.length > cap) return { used: cap, refused: cap + 1, error: 'exhausted' };
    return { used: hits.length, refused: null, complete: true, result: hits.map(h => h.ordinal) };
  }
  if (hits.some(h => h.name === undefined)) return { error: 'missing-scalar' };
  const records = hits.map(({ ordinal, edges, name, depth }) => ({
    ordinal, evidence: edges.map(i => input.edges[i].id), location: name, oceanDepth: depth,
    depth: edges.length, locationType: 'string', oceanDepthType: 'number', depthLexeme: String(edges.length),
  }));
  return { records, count: records.length, ...(input.coverage ?? { complete: true, reasons: [] }) };
}

function subgraph(input) {
  let paths = [...expand(input)].map(({ edges }, ordinal) => ({ edges, ordinal }));
  if (input.query) {
    assert.equal(input.query, 'from paths order by depth desc select .');
    paths.sort((a, b) => b.edges.length - a.edges.length);
  }
  if (input.indices) paths = input.indices.map(i => paths[i]);
  const nodes = new Map(), relationships = new Map();
  function visit(groups, key, path, position) {
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push([path, position]);
  }
  for (const [path, { edges }] of paths.entries()) {
    visit(nodes, input.edges[edges[0]].source, path, 0);
    for (const [i, index] of edges.entries()) {
      const edge = input.edges[index];
      visit(relationships, edge.id, path, i + 1);
      visit(nodes, edge.target, path, i + 1);
    }
  }
  if (input.limit) {
    assert.equal(input.operation, 'subgraph');
    assert.deepEqual(Object.keys(input.limit), ['maxResults']);
    const cap = input.limit.maxResults;
    assert(Number.isSafeInteger(cap) && cap >= 0);
    const used = nodes.size + relationships.size;
    if (used > cap) return { used: cap, refused: cap + 1, error: 'exhausted' };
    return { used, refused: null, complete: true,
      result: { nodes: [...nodes.keys()], relationships: [...relationships.keys()] } };
  }
  return { ...input.coverage, pathOrder: paths.map(p => p.ordinal),
    nodes: [...nodes], relationships: [...relationships] };
}

function boundary(input) {
  const [operation, unit] = {
    N0: ['enumerate', 'maxBindings'], V0: ['count', 'maxInputs'],
    G0: ['one-hop', 'maxResults'], S1: ['expand', 'maxResults'],
    G26: ['enumerate-declarations', 'maxResults'], G27: ['one-hop-incomplete', 'maxResults'],
  }[input.case];
  assert.equal(input.operation, operation);
  assert.deepEqual(Object.keys(input.limit), [unit]);
  const limit = input.limit[unit];
  assert(Number.isSafeInteger(limit) && limit >= 0);
  const output = [];
  function* units() {
    switch (operation) {
      case 'enumerate-declarations': {
        const result = applicability(input);
        assert(!result.error);
        if (!input.emptyEvidence) yield* result.declarations;
        break;
      }
      case 'one-hop-incomplete':
        assert.equal(input.depth, 1);
        assert.equal(input.allowIncompleteStarts, true);
        assert.equal(input.coverage.complete, false);
        for (const path of repeated(input)) yield path.start;
        break;
      case 'enumerate': for (const row of input.people) yield row.name; break;
      case 'count':
        assert.equal(input.query, 'from $.people.* select .name');
        yield* input.people;
        break;
      case 'one-hop': for (const step of steps(input)) yield step.ordinal; break;
      case 'expand': for (const path of expand(input)) yield path.edges.map(i => input.edges[i].id); break;
    }
  }
  for (const value of units()) {
    if (output.length === limit) return { used: limit, refused: limit + 1, error: 'exhausted' };
    output.push(value);
  }
  return { used: output.length, refused: null, ...(operation === 'one-hop-incomplete' ? input.coverage : { complete: true }),
    result: operation === 'count' ? output.length : output };
}

function projections(input) {
  const { people, edges, operation, limit } = input;
  const predicates = edges.map(edge => edge.predicate);
  const narrow = type => predicates.flatMap((p, i) => p.type === type ? [i] : []);
  function match({ type, value }) {
    const domain = narrow(type);
    const positions = domain.flatMap((i, j) => predicates[i].value === value ? [j] : []);
    return { positions, assertions: positions.map(j => domain[j]) };
  }
  function charged(values) {
    const count = operation === 'count-matches';
    const unit = count ? 'maxInputs' : 'maxResults';
    assert.deepEqual(Object.keys(limit), [unit]);
    const cap = limit[unit];
    if (values.length > cap) return { used: cap, refused: cap + 1, error: 'exhausted' };
    return { used: values.length, refused: null, complete: true, result: count ? values.length : values };
  }
  if (input.comparisons) {
    assert(predicates.some(p => p.type !== input.comparisons[0].type));
    return { unrestricted: 'incompatible-comparison', matches: input.comparisons.map(match) };
  }
  if (operation === 'enumerate-symbols') return charged(narrow(input.predicateType));
  if (input.equals) return charged(match(input.equals).assertions);

  assert.equal(input.bindingQuery, 'from $.people[0] select .');
  assert.equal(input.orderQuery, 'from paths order by depth desc select .');
  assert.equal(input.query, 'from paths where end.depth > 4000 order by depth select { location = end.name oceanDepth = end.depth depth = depth }');
  const paths = [...walk(people, edges, input.depth, 0)];
  const order = paths.map((_, i) => i).sort((a, b) => paths[b].edges.length - paths[a].edges.length);
  const chosen = (input.indices ?? order.map((_, i) => i)).map(i => paths[order[i]]);
  const records = chosen.flatMap((path, ordinal) => {
    const { name, depth } = people[path.end];
    return BigInt(depth) > 4000n ? [{ ordinal, location: name, oceanDepth: depth, depth: path.edges.length }] : [];
  }).sort((a, b) => a.depth - b.depth);
  if (limit) return charged(records.map(row => row.ordinal));
  assert.equal(input.storedQuery, 'from $.people[2] select { depth = .depth }');
  return { start: address(0), storedDepth: people[2].depth, order,
    selected: chosen.map(path => path.edges.map(i => edges[i].id)), records };
}

function assertions(input) {
  const { edges, operation, limit } = input;
  const relationships = edges.map(edge => edge.id);
  assert.equal(new Set(relationships).size, edges.length);
  assert.deepEqual(input.predicate, { type: 'symbol', value: 'knows' });
  const hops = operation === 'enumerate' ? [] : [...expand({ ...input, depth: 1 })];
  const paths = hops.map(path => path.edges.map(i => relationships[i]));
  if (limit) {
    assert(['enumerate', 'one-hop'].includes(operation));
    const result = operation === 'enumerate' ? relationships : paths.map(([id]) => id);
    const cap = limit.maxResults;
    if (result.length > cap) return { used: cap, refused: cap + 1, error: 'exhausted' };
    return { used: result.length, refused: null, complete: true, result };
  }
  const groups = new Map();
  for (const [i, hop] of hops.entries()) {
    const end = address(hop.end);
    if (!groups.has(end)) groups.set(end, []);
    groups.get(end).push({ start: 0, evidence: paths[i][0] });
  }
  const ends = Array.from(groups, ([end, contributors]) => ({ end, contributors }));
  return { complete: true, relationships, paths, ends,
    ...(input.lookupPlan && { ordinals: edges.map((_, i) => i) }) };
}

function distinctRoutes(input) {
  const { repeat, edges, operation, limit, indices } = input;
  assert.equal(new Set(edges.map(e => e.id)).size, edges.length);
  let paths = repeated(input);
  if (input.declarationIds) {
    assert.equal(input.depth, 1);
    assert.equal(edges.length, 1);
    paths = paths.flatMap(path => input.declarationIds.map(declaration => ({ ...path, declaration })));
  }
  if (input.query || indices) {
    // This ascending, stable depth Query retains the breadth-first order.
    assert.equal(input.query, 'from paths order by depth select .');
    if (indices) assert(indices.every(i => Number.isInteger(i) && i >= 0 && i < paths.length));
  }
  const supplied = indices ? indices.map(i => paths[i]) : paths;
  const routes = new Map();
  for (const [position, path] of supplied.entries()) {
    const { start, end, evidence } = path;
    const key = JSON.stringify([repeat[start], path.declaration, evidence]);
    if (!routes.has(key)) routes.set(key, { end, evidence, contributors: [],
      ...(input.declarationIds && { declaration: path.declaration }) });
    routes.get(key).contributors.push({ position, start, ...(input.query && { queryOrdinal: indices?.[position] ?? position }) });
  }
  const groups = [...routes.values()];
  if (limit) {
    assert.equal(input.depth, 1);
    const result = (operation === 'one-hop' ? paths : groups).map(path => path.evidence[0]);
    const cap = limit.maxResults;
    if (result.length > cap) return { used: cap, refused: cap + 1, error: 'exhausted' };
    return { used: result.length, refused: null, complete: true, result };
  }
  const reached = new Map();
  for (const { end, contributors } of groups) {
    if (!reached.has(end)) reached.set(end, []);
    for (const { position } of contributors) reached.get(end).push(position);
  }
  return { ...input.coverage, occurrences: supplied.length, distinct: groups.length, reached: reached.size,
    paths: groups.map(({ end, ...group }) => group),
    ends: Array.from(reached, ([end, positions]) => ({ end: address(end), positions })) };
}

// Physical controls use the declared local plan, independently of the
// implementation. All requests here are direct enumeration or one hop.
function lookupWork(input) {
  const { edges, operation, lookupPlan, limit } = input;
  const enumerate = operation === 'enumerate';
  if (!enumerate && input.case === 'G18') assert.equal(input.selector, '$.people.\\alice\\');
  const sources = enumerate ? [null] : input.case === 'G9'
    ? input.repeat.map(i => input.people[i].id) : ['alice'];
  const result = sources.flatMap(source => edges.filter(e => enumerate || e.source === source)
    .map(e => e.id));
  const buckets = lookupPlan === 'scan' ? 0 : sources.length;
  const scans = lookupPlan === 'index' ? 0 : sources.length * edges.length;
  const postings = lookupPlan === 'scan' ? 0 : result.length;
  const cost = { maxIndexLookups: buckets, maxExamined: scans + postings };
  const [unit] = Object.keys(limit);
  assert(Object.hasOwn(cost, unit));
  return cost[unit] > limit[unit] ? { error: 'exhausted' } : { complete: true, result };
}

// G1 is a fixed acyclic contact graph. Calculate prefix work separately
// from the chosen output, including branches that have no completion.
function contactRoutes(input) {
  const { edges, people, lookupPlan, declarationIndices, limit } = input;
  const depth = declarationIndices?.length ?? input.depth;
  const groups = input.declarations ?? [edges.map(e => e.id)];
  const rows = groups.flatMap((ids, declaration) =>
    ids.map(id => ({ ...edges[identity(edges, id)], declaration })));
  let frontier = input.repeat.map((index, start) => ({ start, end: people[index].id, steps: [] }));
  const paths = [], visited = new Set();
  const costs = { maxStarts: frontier.length, maxDepth: depth, maxFrontier: frontier.length, maxRetainedSteps: 0,
    maxIndexLookups: 0, maxExamined: 0 };
  for (let hop = 0; hop < depth; hop++) {
    const next = [];
    for (const prefix of frontier) {
      const hits = rows.filter(row => row.source === prefix.end);
      if (lookupPlan !== 'index') costs.maxExamined += rows.length;
      if (lookupPlan !== 'scan') {
        costs.maxIndexLookups++;
        costs.maxExamined += hits.length;
      }
      for (const edge of hits) {
        if (declarationIndices && edge.declaration !== declarationIndices[hop]) continue;
        visited.add(edge.target);
        const path = { start: prefix.start, end: edge.target,
          steps: [...prefix.steps, [edge.declaration, edge.id]] };
        costs.maxRetainedSteps += path.steps.length;
        if (hop + 1 < depth) next.push(path);
        if (!declarationIndices || hop + 1 === depth) paths.push(path);
      }
    }
    frontier = next;
    costs.maxFrontier = Math.max(costs.maxFrontier, frontier.length);
  }
  costs.maxVisitedNodes = visited.size;
  const routes = paths.map(p => [p.start, p.steps]);
  if (limit) {
    if (Object.hasOwn(limit, 'maxResults')) {
      const cap = limit.maxResults;
      return paths.length > cap ? { error: 'exhausted', used: cap, refused: cap + 1 }
        : { complete: true, used: paths.length, refused: null, result: routes };
    }
    const [unit] = Object.keys(limit);
    assert(Object.hasOwn(costs, unit));
    return costs[unit] > limit[unit] ? { error: 'exhausted' } : { complete: true, result: routes };
  }
  const ends = [], carol = [], nodes = new Set(), reached = new Map(), relationships = new Map();
  function contribute(map, id, position) {
    if (!map.has(id)) map.set(id, []);
    map.get(id).push(position);
  }
  let steps = 0;
  for (const [i, path] of paths.entries()) {
    nodes.add(people[input.repeat[path.start]].id);
    for (const [, id] of path.steps) {
      steps++;
      nodes.add(edges[identity(edges, id)].target);
      contribute(relationships, id, i);
    }
    ends.push(path.end);
    contribute(reached, path.end, i);
    if (people[identity(people, path.end)].name === 'Carol') carol.push(i);
  }
  return { complete: true, paths: routes, ends, reached: [...reached], nodes: [...nodes],
    relationships: [...relationships], carol,
    counts: { paths: paths.length, steps, ends: ends.length, reached: reached.size,
      nodes: nodes.size, relationships: relationships.size, carol: carol.length } };
}

// G11/G12 use acyclic, outgoing contact examples only. Charge candidates
// in physical order and publish only complete, ordered traversal entries.
function boundedContacts(input) {
  const { edges, people, lookupPlan, limit = {} } = input;
  const depth = input.depth ?? 1;
  const maxExamined = limit.maxExamined ?? Infinity;
  const paths = [];
  let examined = 0;
  let frontier = [{ end: people[input.repeat[0]].id, steps: [] }];
  let refused;
  function admit(prefix, row, next, hop) {
    if (hop < depth && next.length === limit.maxFrontier) return 'maxFrontier';
    if (paths.length === limit.maxResults) return 'maxResults';
    const path = { end: row.target, steps: [...prefix.steps, row.id] };
    paths.push(path);
    if (hop < depth) next.push(path);
  }
  traversal: for (let hop = 1; hop <= depth; hop++) {
    const next = [];
    for (const prefix of frontier) {
      if (lookupPlan !== 'index') {
        for (const row of edges) {
          if (++examined > maxExamined) {
            refused = 'maxExamined';
            break traversal;
          }
          if (row.source !== prefix.end) continue;
          refused = admit(prefix, row, next, hop);
          if (refused) break traversal;
        }
      }
      if (lookupPlan === 'scan') continue;
      const postings = edges.filter(row => row.source === prefix.end);
      // Restoring declaration order requires the entire reverse bucket.
      examined += postings.length;
      if (examined > maxExamined) {
        refused = 'maxExamined';
        break traversal;
      }
      if (lookupPlan === 'index') {
        for (const row of postings) {
          refused = admit(prefix, row, next, hop);
          if (refused) break traversal;
        }
      }
    }
    frontier = next;
  }
  if (refused && input.completion === 'strict') {
    return { error: 'exhausted', ...(refused === 'maxResults' &&
      { used: paths.length, refused: paths.length + 1 }) };
  }
  const matched = paths.flatMap(({ end }, i) =>
    people[identity(people, end)].name === input.name ? [i] : []);
  return { complete: !refused, reasons: refused ? ['limited'] : [],
    paths: paths.map(p => p.steps), matched, extracted: matched.map(i => paths[i].steps),
    ends: matched.map(i => paths[i].end), count: matched.length };
}

export function prepare(input) {
  if (input.case === 'G11' || input.case === 'G12') return boundedContacts(input);
  if (input.case === 'G1') return contactRoutes(input);
  if (input.lookupPlan && input.limit && !Object.hasOwn(input.limit, 'maxResults')) return lookupWork(input);
  if (input.case === 'G9') return distinctRoutes(input);
  if (input.case === 'G3' || input.case === 'G18') return assertions(input);
  if (input.case === 'G16') return projections(input);
  if (input.case === 'G7') return projectDepth(input);
  if (input.case === 'G20') return subgraph(input);
  if (input.limit) return boundary(input);
  switch (input.case) {
    case 'N0': return namespace(input);
    case 'V0': return projection(input);
    case 'G0': case 'G0a': case 'G0b':
      return { relationships: input.predicates, paths: [...steps(input)], complete: true };
    case 'G0c': return mixed(input);
    case 'G25': return ordinaryEntries(input);
    case 'G26': return applicability(input);
    case 'G27': return provenance(input);
    case 'S1': return input.queryOrder ? read(input) : reorder(input);
    default: throw new Error('Unknown standalone case');
  }
}
