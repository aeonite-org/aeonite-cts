import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

const root = fileURLToPath(new URL('..', import.meta.url));
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const read = path => JSON.parse(readFileSync(path, 'utf8'));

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
  knownKeys(host, ['width', 'disabled', 'missingRoot', 'cleanupFault', 'denyLast', 'memberLookup']);
  assert(host.width === undefined || [32, 96].includes(host.width), 'Unsupported fixture width');
  const calls = {
    roots: 0, facets: 0, legacyViews: 0, views: 0, members: 0,
    offers: 0, valueReads: 0, closes: 0, scope: 0, tags: 0, astReads: 0,
  };
  const handles = new Map();
  const ids = new WeakMap();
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
    facet.member = (binding, name) => {
      calls.members++;
      return binding.children.find(child => child.name === name);
    };
  }
  const namespace = {
    root() { calls.roots++; return host.missingRoot ? undefined : bindingRoot; },
    children(binding) { calls.legacyViews++; return binding.children; },
    get positionTraversal() { calls.facets++; return host.disabled ? undefined : facet; },
    properties: {
      scope(binding, { scopeRoot }) {
        calls.scope++;
        if (host.denyLast && binding === children.at(-1)) return 'outside';
        if (binding === scopeRoot) return 'root';
        for (let ancestor = parent.get(binding); ancestor; ancestor = parent.get(ancestor)) {
          if (ancestor === scopeRoot) return 'inside';
        }
        return 'outside';
      },
      nodeKind: binding => binding.tag === undefined ? 'Other' : 'NodeLiteral',
      nodeTag(binding) { calls.tags++; return binding.tag; },
    },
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

function run(api, test) {
  knownKeys(test, ['id', 'mode', 'source', 'astSource', 'astMutation', 'host', 'options', 'cancelAfterOffers', 'expect']);
  assert.equal(typeof test.expect.ok, 'boolean', 'An outcome assertion is required');
  if (test.mode === 'parse') {
    assert.equal(typeof test.source, 'string');
    for (const field of ['astSource', 'astMutation', 'host', 'cancelAfterOffers']) assert.equal(test[field], undefined);
    knownKeys(test.options ?? {}, ['maxPositionIndex']);
    const result = api.parsePositionalAddress(test.source, test.options);
    if (!result.ok) return { ok: false, diagnostic: result.errors[0] };
    return {
      ok: true,
      type: result.address.type,
      canonical: result.address.canonical,
      rendered: api.renderPositionalAddress(result.address, test.options),
      exact: result.address.isExact,
      ranks: result.address.steps.filter(step => step.type === 'localRank')
        .map(step => [step.direction, step.rank]),
    };
  }

  const { namespace, ids, calls } = namespaceFor(test.host);
  const input = inputOf(test, api, calls);
  const options = { ...test.options };
  knownKeys(options, ['parse', 'maxBindings', 'maxPropertyInspections', 'maxPositionCandidates',
    'maxPositionGroups', 'maxPositionBufferedBindings', 'shouldCancel']);
  if (options.parse) knownKeys(options.parse, ['maxPositionIndex']);
  if (test.cancelAfterOffers !== undefined) {
    assert(Number.isInteger(test.cancelAfterOffers) && test.cancelAfterOffers >= 0);
    options.shouldCancel = () => calls.offers >= test.cancelAfterOffers;
  }
  let result;
  switch (test.mode) {
    case 'resolve': result = api.resolvePositionalAddress(input, namespace, options); break;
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
  if (test.mode.endsWith('resolve')) {
    assert(Array.isArray(result.bindings), 'Resolver must expose the binding set');
    for (const key of ['bindings', 'addresses']) assert(Array.isArray(test.expect[key]), 'Missing ' + key + ' assertion');
  }
  const bindings = (result.bindings ?? []).map(binding => {
    const id = ids.get(binding);
    assert.notEqual(id, undefined, 'Expected the original host binding');
    return id;
  });
  return {
    ok: result.ok, bindings, addresses: (result.bindings ?? []).map(binding => binding.address),
    diagnostic: result.errors?.[0], calls,
  };
}

const { values } = parseArgs({
  options: {
    'specs-root': { type: 'string' },
    'sansa-root': { type: 'string' },
    manifest: { type: 'string' },
  },
});
assert(values['specs-root'] && values['sansa-root'], 'Supply --specs-root and --sansa-root with pinned source trees');
const manifest = read(values.manifest ?? join(root, 'cts/sansa/v1/sansa-local-position-resolve-cts.v1.next.json'));
assert.equal(manifest.meta.conformance.surface, 'experimental');
assert.equal(manifest.meta.conformance.experimental_default, 'exclude');
assert.equal(manifest.meta.sut_protocol, 'sansa-local-position-direct-v0.1');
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
      compare(run(api, test), test.expect, 'expect');
      passed++;
    } catch (error) {
      failures.push({ id: test.id, message: error.message });
    }
  }
}
assert(seen.size > 0, 'The CTS manifest contains no tests');
console.log(JSON.stringify({ status: failures.length ? 'failed' : 'passed', passed, failed: failures.length, failures }, null, 2));
if (failures.length) process.exitCode = 1;
