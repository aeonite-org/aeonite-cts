import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const runner = fileURLToPath(new URL('./run_sansa_local_positions.mjs', import.meta.url));
const manifest = new URL('../cts/sansa/v1/sansa-local-position-resolve-cts.v1.next.json', import.meta.url);
const { SANSA_POSITION_SPECS_ROOT: specs, SANSA_POSITION_PROVIDER_ROOT: provider } = process.env;
assert(specs && provider, 'Set SANSA_POSITION_SPECS_ROOT and SANSA_POSITION_PROVIDER_ROOT');

function execute(path) {
  const args = [runner, '--specs-root', specs, '--sansa-root', provider];
  if (path) args.push('--manifest', path);
  const child = spawnSync(process.execPath, args, { encoding: 'utf8', timeout: 10000 });
  assert.ifError(child.error);
  assert.equal(child.signal, null);
  return { status: child.status, report: JSON.parse(child.stdout) };
}

test('all authored local positional cases pass against the pinned provider', () => {
  const { status, report } = execute();
  assert.equal(status, 0, JSON.stringify(report.failures));
  assert.deepEqual([report.status, report.passed, report.failed], ['passed', 46, 0]);
});

const corruptions = [
  ['parser-first-alias', 'expect.canonical', expected => { expected.canonical = '$&last'; }],
  ['catalog-last', 'expect.bindings', expected => { expected.bindings.reverse().shift(); }],
  ['catalog-last-native', 'expect.addresses', expected => { expected.addresses[0] = '$'; }],
  ['missing-root-first', 'expect.diagnostic.code', expected => { expected.diagnostic.code = 'SANSA_RESOLVE_UNSUPPORTED_POSITION'; }],
  ['offer-cap-32', 'expect.diagnostic.observed', expected => { expected.diagnostic.observed++; }],
  ['offer-cap-96', 'expect.calls.valueReads', expected => { expected.calls.valueReads++; }],
  ['denied-query', 'Unsupported assertion expect.calls.ignoredField', expected => { expected.calls.ignoredField = 0; }],
  ['root-singleton', 'Missing addresses assertion', expected => { delete expected.addresses; }],
];

for (const [suffix, message, corrupt] of corruptions) {
  test('rejects corrupted expectations for ' + suffix, () => {
    const folder = mkdtempSync(join(tmpdir(), 'sansa-position-assertions-'));
    try {
      const draft = JSON.parse(readFileSync(manifest, 'utf8'));
      const id = 'sansa-position-' + suffix;
      const affected = draft.suites.flatMap(suite => suite.tests).find(entry => entry.id === id);
      assert(affected, 'Missing corruption control ' + id);
      corrupt(affected.expect);
      const altered = join(folder, 'altered.json');
      writeFileSync(altered, JSON.stringify(draft));
      const { status, report } = execute(altered);
      assert.equal(status, 1);
      assert.deepEqual([report.status, report.passed, report.failed], ['failed', 45, 1]);
      assert.equal(report.failures[0].id, id);
      assert(report.failures[0].message.includes(message), report.failures[0].message);
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });
}
