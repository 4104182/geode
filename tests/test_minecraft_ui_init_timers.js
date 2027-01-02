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
  const intervals = new Map();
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
    setInterval: (cb, ms) => {
      const id = nextId++;
      intervals.set(id, { cb, ms });
      return id;
    },
    clearInterval: (id) => {
      intervals.delete(id);
    },
  };

  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: 'minecraft-ui.js' });
  // Stub helpers invoked inside init() that depend on DOM nodes
  sandbox.setupEventListeners = () => {};
  sandbox.fetchServerInfo = () => {};
  sandbox.fetchTasks = () => {};
  sandbox.fetchBackups = () => {};
  sandbox.setupLogStream = () => {};

  return { sandbox, timeouts, intervals };
}

// 1. cleanupResources() clears staggered initial fetches scheduled by init()
{
  const { sandbox, timeouts, intervals } = loadUi();
  sandbox.init();
  assert.equal(timeouts.size, 2, 'expected 2 staggered initial fetch timers');
  assert.equal(intervals.size, 2, 'expected 2 recurring intervals');

  sandbox.cleanupResources();
  assert.equal(timeouts.size, 0, 'cleanupResources() must clear staggered initial fetch timers');
  assert.equal(intervals.size, 0, 'cleanupResources() must clear recurring intervals');
}

// 2. re-running init() replaces prior staggered initial fetch timers instead of leaking
{
  const { sandbox, timeouts } = loadUi();
  sandbox.init();
  sandbox.init();
  assert.equal(timeouts.size, 2, 're-invoking init() must not leak duplicate staggered timers');
}

console.log('OK (2/2)');
