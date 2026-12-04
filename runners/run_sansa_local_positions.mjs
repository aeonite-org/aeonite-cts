import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, realpathSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

const root = fileURLToPath(new URL('..', import.meta.url));
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const stableManifestSha256 = '5371288fa429925026023ff63953b3562cfe8a4cf5e7f7d12fbdc3af28817db9';

function sourceFiles(directory, prefix) {
  return readdirSync(join(directory, prefix), { withFileTypes: true }).flatMap(entry => {
    const file = prefix + '/' + entry.name;
    if (entry.isDirectory()) return sourceFiles(directory, file);
    assert(entry.isFile(), 'Expected regular provider file ' + file);
    return [file];
  });
}

function knownKeys(value, allowed) {
  assert(value && typeof value === 'object' && !Array.isArray(value), 'Expected an object');
  for (const key of Object.keys(value)) assert(allowed.includes(key), 'Unsupported field ' + key);
}

function compare(actual, expected, name) {
  if (expected && typeof expected === 'object' && !Array.isArray(expected)) {
    assert(actual && typeof actual === 'object' && !Array.isArray(actual), name);
    for (const [key, value] of Object.entries(expected)) {
      assert(Object.hasOwn(actual, key), 'Unsupported assertion ' + name + '.' + key);
      compare(actual[key], value, name + '.' + key);
    }
  } else {
    assert.deepEqual(actual, expected, name);
  }
}

function namespaceFor(host = {}) {
  knownKeys(host, ['width', 'disabled', 'missingRoot', 'cleanupFault', 'denyLast', 'memberLookup', 'positionLookup', 'exposeHeads']);
  assert(host.width === undefined || [32, 96].includes(host.width), 'Unsupported fixture width');
  for (const [name, value] of Object.entries(host)) {
    if (name !== 'width') assert.equal(typeof value, 'boolean', 'Expected a boolean host option ' + name);
  }
  const calls = {
    roots: 0, facets: 0, legacyViews: 0, views: 0, members: 0, positions: 0,
    offers: 0, valueReads: 0, closes: 0, propertyFacets: 0, scope: 0, kinds: 0, tags: 0,
    types: 0, headReads: 0, headCalls: 0, astReads: 0,
  };
  const handles = new Map();
  const ids = new WeakMap();
  const sale = new Set(['note-a', 'p01', 'p10']);
  function add(id, address, tag, children = [], name, index) {
    const binding = { address, tag, children, name, index };
    handles.set(id, binding);
    ids.set(binding, id);
    return binding;
  }
  let children;
  if (host.width) {
    children = Array.from({ length: host.width }, (_, index) =>
      add('wide-' + index, '$[' + index + ']', 'product', [], undefined, index));
  } else {
    const item = (category, index, id, tag = 'product') =>
      add(id, '$.catalog[' + category + '][' + index + ']', tag, [], undefined, index);
    const a = add('cat-a', '$.catalog[0]', 'category',
      [item(0, 0, 'note-a', 'note'), item(0, 1, 'p00'), item(0, 2, 'p01')], undefined, 0);
    const b = add('cat-b', '$.catalog[1]', 'category',
      [item(1, 0, 'p10'), item(1, 1, 'p11')], undefined, 1);
    const empty = add('cat-empty', '$.catalog[2]', 'category', [item(2, 0, 'note-c', 'note')], undefined, 2);
    children = [
      add('catalog', '$.catalog', undefined, [a, b, empty, a], 'catalog'),
      add('dup-left', '$[0]', undefined, [], 'dup', 0),
      add('dup-right', '$[1]', undefined, [], 'dup', 1),
    ];
  }
  const bindingRoot = add('root', '$', undefined, children);
  const parent = new WeakMap();
  for (const binding of handles.values()) {
    for (const child of binding.children) parent.set(child, binding);
  }
  const facet = {
    ordered: true,
    children(binding) {
      calls.views++;
      let index = 0;
      return {
        [Symbol.iterator]() { return this; },
        next() {
          if (index === binding.children.length) return { done: true };
          const child = binding.children[index++];
          calls.offers++;
          return { done: false, get value() { calls.valueReads++; return child; } };
        },
        return() {
          calls.closes++;
          if (host.cleanupFault) throw new Error('CTS cleanup control');
          return { done: true };
        },
      };
    },
  };
  if (host.memberLookup) {
    const members = new WeakMap();
    for (const binding of handles.values()) {
      const names = new Map();
      for (const child of binding.children) {
        if (child.name !== undefined && !names.has(child.name)) names.set(child.name, child);
      }
      members.set(binding, names);
    }
    facet.member = (binding, name) => {
      calls.members++;
      return members.get(binding).get(name);
    };
  }
  if (host.positionLookup) {
    const positions = new WeakMap();
    for (const binding of handles.values()) {
      const indexes = new Map();
      for (const child of binding.children) {
        if (child.index !== undefined && !indexes.has(child.index)) indexes.set(child.index, child);
      }
      positions.set(binding, indexes);
    }
    facet.position = (binding, index) => {
      calls.positions++;
      return positions.get(binding).get(index) ?? binding.children[index];
    };
  }
  const properties = {
    scope(binding, { scopeRoot }) {
      calls.scope++;
      if (host.denyLast && binding === children.at(-1)) return 'outside';
      if (binding === scopeRoot) return 'root';
      for (let ancestor = parent.get(binding); ancestor; ancestor = parent.get(ancestor)) {
        if (ancestor === scopeRoot) return 'inside';
      }
      return 'outside';
    },
    nodeKind(binding) {
      calls.kinds++;
      return binding.tag === undefined ? 'Other' : (binding.nodeKind ?? 'NodeLiteral');
    },
    nodeTag(binding) { calls.tags++; return binding.tag; },
  };
  if (host.exposeHeads) {
    Object.defineProperty(properties, 'nodeHeads', {
      get() {
        calls.headReads++;
        return () => { calls.headCalls++; return [{ tag: 'product', nodeKind: 'NodeHead' }]; };
      },
    });
  }
  const namespace = {
    root() { calls.roots++; return host.missingRoot ? undefined : bindingRoot; },
    children(binding) { calls.legacyViews++; return binding.children; },
    semanticType(binding) { calls.types++; return sale.has(ids.get(binding)) ? 'Sale' : undefined; },
    get positionTraversal() { calls.facets++; return host.disabled ? undefined : facet; },
    get properties() { calls.propertyFacets++; return properties; },
  };
  return { namespace, ids, calls };
}

function inputOf(test, api, calls) {
  assert.equal(Number(typeof test.source === 'string') + Number(typeof test.astSource === 'string'), 1);
  if (test.source !== undefined) {
    assert.equal(test.astMutation, undefined);
    return test.source;
  }
  const parsed = api.parsePositionalAddress(test.astSource);
  assert.equal(parsed.ok, true);
  const address = parsed.address;
  switch (test.astMutation) {
    case undefined: break;
    case 'forged-flags': Object.assign(address, { isExact: true, canonical: '$' }); break;
    case 'invalid-qualifier': address.qualifierExpression = false; break;
    case 'rank-accessor':
      Object.defineProperty(address.steps.find(step => step.type === 'localRank'), 'rank', {
        get() { calls.astReads++; return 1; },
      });
      break;
    default: assert.fail('Unknown AST mutation ' + test.astMutation);
  }
  return address;
}

export function runCase(api, test, directResolve = false) {
  knownKeys(test, ['id', 'mode', 'source', 'astSource', 'astMutation', 'host', 'options', 'cancelAfterOffers', 'expect']);
  assert.equal(typeof test.expect.ok, 'boolean', 'An outcome assertion is required');
  if (directResolve) assert.notEqual(test.mode, 'legacy-resolve', 'Legacy denial does not belong in direct Resolve conformance');
  if (test.mode === 'parse') {
    assert.equal(typeof test.source, 'string');
    for (const field of ['astSource', 'astMutation', 'host', 'cancelAfterOffers']) assert.equal(test[field], undefined);
    knownKeys(test.options ?? {}, ['maxPositionIndex']);
    if (!test.expect.ok) assert.equal(typeof test.expect.diagnostic?.code, 'string', 'Missing parser diagnostic code');
    if (test.expect.ok) {
      for (const field of ['type', 'canonical', 'rendered', 'exact', 'ranks']) {
        assert(Object.hasOwn(test.expect, field), 'Missing parser assertion ' + field);
      }
    }
    const result = api.parsePositionalAddress(test.source, test.options);
    assert.equal(typeof result.ok, 'boolean', 'Expected a boolean parser outcome');
    if (!result.ok) return { ok: result.ok, diagnostic: result.errors[0] };
    return {
      ok: result.ok,
      type: result.address.type,
      canonical: result.address.canonical,
      rendered: api.renderPositionalAddress(result.address, test.options),
      exact: result.address.isExact,
      ranks: result.address.steps.filter(step => step.type === 'localRank')
        .map(step => [step.direction, step.rank]),
    };
  }

  const resolving = test.mode === 'resolve' || test.mode === 'legacy-resolve';
  if (!test.expect.ok) assert.equal(typeof test.expect.diagnostic?.code, 'string', 'Missing diagnostic code');
  if (resolving) {
    for (const key of ['bindings', 'addresses']) assert(Array.isArray(test.expect[key]), 'Missing ' + key + ' assertion');
  }
  if (test.mode === 'query') assert(Array.isArray(test.expect.results), 'Missing results assertion');
  if (test.mode === 'mutate') assert.equal(typeof test.expect.planExposed, 'boolean', 'Missing planExposed assertion');
  const { namespace, ids, calls } = namespaceFor(test.host);
  const input = inputOf(test, api, calls);
  knownKeys(test.options ?? {}, ['parse', 'maxBindings', 'maxPropertyInspections', 'maxPositionCandidates',
    'maxPositionGroups', 'maxPositionBufferedBindings', 'shouldCancel']);
  const options = { ...test.options };
  if (options.parse !== undefined) knownKeys(options.parse, ['maxPositionIndex']);
  if (test.cancelAfterOffers !== undefined) {
    assert(!Object.hasOwn(options, 'shouldCancel'), 'Conflicting cancellation inputs');
    assert(Number.isInteger(test.cancelAfterOffers) && test.cancelAfterOffers >= 0);
    options.shouldCancel = () => calls.offers >= test.cancelAfterOffers;
  }
  let result;
  switch (test.mode) {
    case 'resolve':
      result = directResolve ? api.resolveAddress(input, namespace, options) : api.resolvePositionalAddress(input, namespace, options);
      break;
    case 'legacy-resolve': result = api.resolveAddress(input, namespace, options); break;
    case 'query':
    case 'mutate':
      assert.equal(typeof input, 'string');
      assert.deepEqual(options, {});
      result = test.mode === 'query'
        ? api.evaluateQuery('from ' + input + '\nselect .', namespace)
        : api.planMutation({ op: 'remove', target: input }, namespace);
      break;
    default: assert.fail('Unknown CTS mode ' + test.mode);
  }
  assert.equal(typeof result.ok, 'boolean', 'Expected a boolean operation outcome');
  if (resolving) assert(Array.isArray(result.bindings), 'Resolver must expose the binding set');
  const bindings = (result.bindings ?? []).map(binding => {
    const id = ids.get(binding);
    assert.notEqual(id, undefined, 'Expected the original host binding');
    return id;
  });
  return {
    ok: result.ok, bindings, addresses: (result.bindings ?? []).map(binding => binding.address),
    diagnostic: result.errors?.[0], calls,
    ...(test.mode === 'query' ? { results: result.results } : {}),
    ...(test.mode === 'mutate' ? { planExposed: result.plan != null } : {}),
  };
}

async function main() {
  const { values } = parseArgs({
    options: {
      'specs-root': { type: 'string' },
      'sansa-root': { type: 'string' },
      manifest: { type: 'string' },
    },
  });
  assert(values['specs-root'] && values['sansa-root'], 'Supply --specs-root and --sansa-root with pinned source trees');
  const manifestBytes = readFileSync(values.manifest ?? join(root, 'cts/sansa/v1/sansa-local-position-resolve-cts.v1.next.json'));
  const manifest = JSON.parse(manifestBytes);
  assert.equal(manifest.meta.lane, 'sansa-local-position');
  const directResolve = manifest.meta.sut_protocol === 'sansa-local-rank-resolve-v1';
  const manifestSha256 = digest(manifestBytes);
  const immutableMatch = directResolve && manifestSha256 === stableManifestSha256;
  if (directResolve) {
    assert.equal(manifest.meta.profile, 'sansa-local-rank-read-only-js');
    assert.equal(manifest.meta.conformance.surface, 'stable');
    assert(Number.isSafeInteger(manifest.meta.expected_test_count) && manifest.meta.expected_test_count > 0);
    assert.equal(manifest.suites.reduce((count, suite) => count + suite.tests.length, 0), manifest.meta.expected_test_count);
  } else {
    assert.equal(manifest.meta.conformance.surface, 'experimental');
    assert.equal(manifest.meta.conformance.experimental_default, 'exclude');
    assert.equal(manifest.meta.sut_protocol, 'sansa-local-position-direct-v0.1');
  }
  for (const revision of [manifest.meta.specification_revision, manifest.provider.revision]) {
    assert.match(revision, /^[0-9a-f]{40}$/, 'Expected a full pinned revision');
  }
  assert.equal(digest(readFileSync(join(values['specs-root'], manifest.specification.file))),
    manifest.specification.content_sha256, 'Wrong specification source');
  const provider = resolve(values['sansa-root']);
  const files = ['package.json', 'tools/query-web/runtime.mjs', ...sourceFiles(provider, 'src')].sort();
  const hash = files.map(file => [file, digest(readFileSync(join(provider, file)))]);
  assert.equal(digest(JSON.stringify(hash)), manifest.provider.content_sha256, 'Wrong provider source');
  const api = await import(pathToFileURL(join(provider, 'src/index.js')).href);

  let passed = 0;
  const failures = [];
  const seen = new Set();
  for (const suite of manifest.suites) {
    for (const test of suite.tests) {
      assert.equal(typeof test.id, 'string');
      assert(!seen.has(test.id), 'Duplicate CTS case ' + test.id);
      seen.add(test.id);
      try {
        compare(runCase(api, test, directResolve), test.expect, 'expect');
        passed++;
      } catch (error) {
        failures.push({ id: test.id, message: error.message });
      }
    }
  }
  assert(seen.size > 0, 'The CTS manifest contains no tests');
  console.log(JSON.stringify({
    status: failures.length ? 'failed' : 'passed',
    manifest: { selection: values.manifest === undefined ? 'default' : 'override', sha256: manifestSha256 },
    ...(directResolve ? { conformance: { snapshotId: immutableMatch ? manifest.meta.snapshot_id : null,
      stable: immutableMatch && failures.length === 0 } } : {}),
    specificationRevision: manifest.meta.specification_revision,
    providerRevision: manifest.provider.revision,
    passed, failed: failures.length, failures,
  }, null, 2));
  if (failures.length) process.exitCode = 1;
}

function isLegacyMain() {
  const entry = process.argv[1];
  if (!entry) return false;
  try {
    return realpathSync(entry) === fileURLToPath(import.meta.url);
  } catch (error) {
    if (error.code === 'ENOENT' || error.code === 'ENOTDIR') return false;
    throw error;
  }
}

if (import.meta.main ?? isLegacyMain()) await main();
