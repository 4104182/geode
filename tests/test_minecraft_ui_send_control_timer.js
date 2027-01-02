const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const src = fs.readFileSync(
  path.join(__dirname, '..', 'public', 'minecraft-ui', 'js', 'minecraft-ui.js'),
  'utf8'
);

function loadUi() {
  const timeouts = new Map();
  let nextId = 1;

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
    EventSource: function EventSource() {
      this.close = () => {};
    },
    AbortController: function AbortController() {
      this.signal = {};
      this.abort = () => {};
    },
    fetch: async () => ({ ok: true, text: async () => '', json: async () => ({}) }),
    requestAnimationFrame: (cb) => cb(),
    setTimeout: (cb, ms) => {
      const id = nextId++;
      timeouts.set(id, { cb, ms });
      return id;
    },
    clearTimeout: (id) => {
      timeouts.delete(id);
    },
    setInterval: () => nextId++,
    clearInterval: () => {},
  };

  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: 'minecraft-ui.js' });
  sandbox.showToast = () => {};
  sandbox.fetchServerInfo = () => {};

  return { sandbox, timeouts };
}

(async () => {
  // 1. cleanupResources() clears the delayed server info refresh timer
  {
    const { sandbox, timeouts } = loadUi();
    await sandbox.sendControlCommand('restart');
    assert.equal(timeouts.size, 1, 'expected 1 delayed server info refresh timer');
    sandbox.cleanupResources();
    assert.equal(timeouts.size, 0, 'cleanupResources() must clear control refresh timer');
  }

  // 2. repeated sendControlCommand() calls dedupe the delayed refresh timer
  {
    const { sandbox, timeouts } = loadUi();
    await sandbox.sendControlCommand('start');
    await sandbox.sendControlCommand('restart');
    assert.equal(timeouts.size, 1, 'repeated sendControlCommand() calls must not leak duplicate refresh timers');
  }

  console.log('OK (2/2)');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
