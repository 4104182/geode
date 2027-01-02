const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const src = fs.readFileSync(
  path.join(__dirname, '..', 'public', 'minecraft-ui', 'js', 'minecraft-ui.js'),
  'utf8'
);

function loadUi(fetchImpl) {
  let fetchCalls = 0;
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    document: {
      querySelector: () => null,
      getElementById: () => null,
      addEventListener() {},
      createElement: () => ({ classList: { add() {}, remove() {} }, appendChild() {}, addEventListener() {} }),
      createDocumentFragment: () => ({ appendChild() {}, childNodes: [] }),
    },
    window: { addEventListener() {}, uptimeInterval: null },
    EventSource: function EventSource() { this.close = () => {}; },
    AbortController: function AbortController() { this.signal = {}; this.abort = () => {}; },
    fetch: async (...args) => {
      fetchCalls++;
      return fetchImpl(...args);
    },
    requestAnimationFrame: (cb) => cb(),
    setTimeout: (cb) => { cb(); return 1; },
    clearTimeout: () => {},
    setInterval: () => 1,
    clearInterval: () => {},
  };
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: 'minecraft-ui.js' });
  return { sandbox, getFetchCalls: () => fetchCalls };
}

(async () => {
  for (const badUrl of [null, undefined, '', '   ', 123]) {
    const { sandbox, getFetchCalls } = loadUi(async () => ({ ok: true, json: async () => ({}) }));
    const res = await sandbox.fetchWithRetry(badUrl, 3, 0);
    assert.equal(res.success, false, `expected failure for ${String(badUrl)}`);
    assert.equal(res.error.name, 'TypeError', `expected TypeError for ${String(badUrl)}`);
    assert.equal(getFetchCalls(), 0, `must not call fetch for invalid url ${String(badUrl)}`);
  }

  const { sandbox, getFetchCalls } = loadUi(async () => ({ ok: true, json: async () => ({ status: 'running' }) }));
  const okRes = await sandbox.fetchWithRetry('/info/', 3, 0);
  assert.equal(okRes.success, true);
  assert.equal(okRes.data.status, 'running');
  assert.equal(getFetchCalls(), 1);

  console.log('OK (6/6)');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
