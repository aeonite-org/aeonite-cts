import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { runCase } from './run_sansa_local_positions.mjs';

const runner = fileURLToPath(new URL('./run_sansa_local_positions.mjs', import.meta.url));
const manifest = new URL('../cts/sansa/v1/sansa-local-position-resolve-cts.v1.next.json', import.meta.url);
const { SANSA_POSITION_SPECS_ROOT: specs, SANSA_POSITION_PROVIDER_ROOT: provider } = process.env;
assert(specs && provider, 'Set SANSA_POSITION_SPECS_ROOT and SANSA_POSITION_PROVIDER_ROOT');

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
function invoke(path) {
  const args = [runner, '--specs-root', specs, '--sansa-root', provider];
  if (path) args.push('--manifest', path);
  const child = spawnSync(process.execPath, args, { encoding: 'utf8', timeout: 10000 });
  assert.ifError(child.error);
  assert.equal(child.signal, null);
  return child;
}
function execute(path) {
  const child = invoke(path);
  return { status: child.status, report: JSON.parse(child.stdout) };
}

test('all authored local positional cases pass against the pinned provider', () => {
  const { status, report } = execute();
  assert.equal(status, 0, JSON.stringify(report.failures));
  assert.deepEqual([report.status, report.passed, report.failed], ['passed', 59, 0]);
  assert.deepEqual(report.manifest, { selection: 'default', sha256: digest(readFileSync(manifest)) });
});

test('rejects a truthy or falsy non-boolean parser outcome', () => {
  for (const ok of ['yes', 0]) {
    const api = { parsePositionalAddress: () => ({ ok }) };
    const fixture = {
      id: 'non-boolean', mode: 'parse', source: '$&first',
      expect: { ok: true, type: 'SansaPositionalAddress', canonical: '$&first',
        rendered: '$&first', exact: false, ranks: [['first', 1]] },
    };
    assert.throws(() => runCase(api, fixture), /Expected a boolean parser outcome/);
  }
});

test('direct Resolve conformance exercises the ordinary entry point', () => {
  const fixture = { id: 'direct-rank', mode: 'resolve', source: '$.*&last', expect: { ok: true, bindings: [], addresses: [] } };
  const api = {
    resolveAddress(source, namespace) {
      assert.equal(source, fixture.source);
      return { ok: true, bindings: [namespace.root()] };
    },
    resolvePositionalAddress() { assert.fail('Expected the ordinary Resolve entry point'); },
  };
  assert.deepEqual(runCase(api, fixture, true).bindings, ['root']);
  assert.throws(() => runCase(api, { ...fixture, mode: 'legacy-resolve' }, true), /does not belong/);
});

const corruptions = [
  ['parser-first-alias', 'expect.canonical', test => { test.expect.canonical = '$&last'; }],
  ['catalog-last', 'expect.bindings', test => { test.expect.bindings.shift(); }],
  ['catalog-last-native', 'expect.addresses', test => { test.expect.addresses[0] = '$'; }],
  ['missing-root-first', 'expect.diagnostic.code', test => { test.expect.diagnostic.code = 'SANSA_RESOLVE_UNSUPPORTED_POSITION'; }],
  ['offer-cap-32', 'expect.diagnostic.observed', test => { test.expect.diagnostic.observed++; }],
  ['live-stage-buffer-cap', 'expect.diagnostic.selectorIndex', test => { test.expect.diagnostic.selectorIndex++; }],
  ['offer-cap-96', 'expect.calls.valueReads', test => { test.expect.calls.valueReads++; }],
  ['denied-query', 'Unsupported assertion expect.calls.ignoredField', test => { test.expect.calls.ignoredField = 0; }],
  ['root-singleton', 'Missing addresses assertion', test => { delete test.expect.addresses; }],
  ['singleton-member-rank-one', 'expect.bindings', test => { test.expect.bindings = []; }],
  ['type-before-tag', 'expect.calls.types', test => { test.source = '$.catalog.*&tag("category").*&tag("product")#Sale&first'; }],
  ['ordered-adjacent-tags', 'expect.calls.scope', test => { test.source = '$.*&tag("product")&tag("missing")&first'; }],
  ['denied-mutate', 'expect.ok', test => { test.source = '$.catalog'; }],
  ['denied-query', 'expect.results', test => { test.expect.results = [{}]; }],
  ['denied-mutate', 'expect.planExposed', test => { test.expect.planExposed = true; }],
  ['parser-first-alias', 'Missing parser assertion canonical', test => { delete test.expect.canonical; }],
];

for (const [suffix, message, corrupt] of corruptions) {
  test('rejects corrupted expectations for ' + suffix, () => {
    const folder = mkdtempSync(join(tmpdir(), 'sansa-position-assertions-'));
    try {
      const draft = JSON.parse(readFileSync(manifest, 'utf8'));
      const id = 'sansa-position-' + suffix;
      const affected = draft.suites.flatMap(suite => suite.tests).find(entry => entry.id === id);
      assert(affected, 'Missing corruption control ' + id);
      corrupt(affected);
      const altered = join(folder, 'altered.json');
      writeFileSync(altered, JSON.stringify(draft));
      const { status, report } = execute(altered);
      assert.equal(status, 1);
      assert.deepEqual(report.manifest, { selection: 'override', sha256: digest(readFileSync(altered)) });
      assert.deepEqual([report.status, report.passed, report.failed], ['failed', 58, 1]);
      assert.equal(report.failures[0].id, id);
      assert(report.failures[0].message.includes(message), report.failures[0].message);
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });
}

test('distinguishes an otherwise passing manifest override in the receipt', () => {
  const folder = mkdtempSync(join(tmpdir(), 'sansa-position-receipt-'));
  try {
    const draft = JSON.parse(readFileSync(manifest, 'utf8'));
    draft.suites[0].tests.pop();
    const altered = join(folder, 'subset.json');
    writeFileSync(altered, JSON.stringify(draft));
    const { status, report } = execute(altered);
    assert.equal(status, 0);
    assert.equal(report.passed, 58);
    assert.deepEqual(report.manifest, { selection: 'override', sha256: digest(readFileSync(altered)) });
    assert.notEqual(report.manifest.sha256, digest(readFileSync(manifest)));
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});

test('rejects an invalid pin before reporting executed cases', () => {
  const folder = mkdtempSync(join(tmpdir(), 'sansa-position-pin-'));
  try {
    const draft = JSON.parse(readFileSync(manifest, 'utf8'));
    draft.specification.content_sha256 = '0'.repeat(64);
    const altered = join(folder, 'invalid-pin.json');
    writeFileSync(altered, JSON.stringify(draft));
    const child = invoke(altered);
    assert.equal(child.status, 1);
    assert.equal(child.stdout, '');
    assert.match(child.stderr, /Wrong specification source/);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});

test('imports the case helper from standard input without running the CLI', () => {
  const source = 'import { runCase } from ' + JSON.stringify(pathToFileURL(runner).href) + ';';
  const child = spawnSync(process.execPath, ['--input-type=module', '-'], { input: source, encoding: 'utf8' });
  assert.ifError(child.error);
  assert.equal(child.status, 0, child.stderr);
  assert.equal(child.stdout, '');
});
