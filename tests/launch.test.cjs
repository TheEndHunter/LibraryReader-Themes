const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const script = fs.readFileSync(path.join(__dirname, "../site/launch.js"), "utf8");

function setup() {
  const listeners = (obj = {}) => Object.assign(obj, {
    handlers: {},
    addEventListener(name, fn) { this.handlers[name] = fn; },
    fire(name, event = {}) { this.handlers[name]?.(event); }
  });
  let clicks = 0;
  const status = { textContent: "" };
  const download = listeners({
    getAttribute: () => "packages/test/1.0.0.lrthemepack",
    click() { clicks++; this.fire("click"); }
  });
  const article = { querySelector: selector => selector.includes("launch-status") ? status : download };
  const link = listeners({ closest: () => article, dataset: { download: download.getAttribute() } });
  const document = listeners({
    visibilityState: "visible", focused: true,
    hasFocus() { return this.focused; },
    querySelectorAll: selector => selector.includes("app-link") ? [link] : [download],
    getElementById: () => null
  });
  const window = listeners();
  const timers = new Map();
  let id = 0;
  vm.runInNewContext(script, {
    document, window, navigator: {},
    setTimeout(fn) { timers.set(++id, fn); return id; },
    clearTimeout(n) { timers.delete(n); }
  });
  return {
    document, window, link, download, status, count: () => clicks,
    open: (extra = {}) => link.fire("click", { button: 0, ...extra }),
    run: () => { for (const [n, fn] of [...timers]) { timers.delete(n); fn(); } }
  };
}

test("visible focused page requests one fallback download", () => {
  const env = setup();
  env.open(); env.run(); env.run();
  assert.equal(env.count(), 1);
});
test("blur or hidden page cancels automatic fallback", () => {
  for (const event of ["blur", "pagehide", "visibilitychange"]) {
    const env = setup();
    env.open();
    if (event === "visibilitychange") {
      env.document.visibilityState = "hidden";
      env.document.fire(event);
    } else env.window.fire(event);
    env.run();
    assert.equal(env.count(), 0);
  }
});
test("unfocused page never auto-downloads", () => {
  const env = setup(); env.open(); env.document.focused = false; env.run();
  assert.equal(env.count(), 0);
});
test("manual download cancels the pending fallback", () => {
  const env = setup(); env.open(); env.download.click(); env.run();
  assert.equal(env.count(), 1);
});
test("repeated click replaces timer; modified click does not start one", () => {
  const env = setup(); env.open({ctrlKey: true}); env.run();
  assert.equal(env.count(), 0);
  env.open(); env.open(); env.run();
  assert.equal(env.count(), 1);
});
