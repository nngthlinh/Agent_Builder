"use strict";

/**
 * Generic headless HTML5 <canvas> VM harness for Agent_Builder Execution Layer.
 *
 * Pure Node.js stdlib (`fs`, `vm`) — no jsdom, no LLM calls, and zero
 * game-specific identifiers. All actions and assertions come strictly from
 * the machine-executable acceptance_spec payload.
 */

const fs = require("fs");
const vm = require("vm");

function createSeededRandom(seedInput) {
  let a = (Number(seedInput) || 42) >>> 0;
  return function seededRandom() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function extractScripts(html) {
  const scripts = [];
  const regex = /<script\b[^>]*>([\s\S]*?)<\/script>/gi;
  let match;
  while ((match = regex.exec(html)) !== null) {
    scripts.push(match[1]);
  }
  return scripts;
}

function parseHtmlElements(html) {
  const elements = new Map();
  const tagRegex = /<([a-zA-Z0-9_-]+)\b([^>]*)>([\s\S]*?)<\/\1>|<([a-zA-Z0-9_-]+)\b([^>]*)\/?>/g;
  let match;
  while ((match = tagRegex.exec(html)) !== null) {
    const tagName = (match[1] || match[4] || "div").toLowerCase();
    const attrText = match[2] || match[5] || "";
    const innerText = (match[3] || "").replace(/<[^>]+>/g, "");
    const idMatch = /\bid\s*=\s*["']([^"']+)["']/i.exec(attrText);
    if (!idMatch) continue;
    const widthMatch = /\bwidth\s*=\s*["']?(\d+)["']?/i.exec(attrText);
    const heightMatch = /\bheight\s*=\s*["']?(\d+)["']?/i.exec(attrText);
    elements.set(idMatch[1], {
      id: idMatch[1],
      tagName: tagName.toUpperCase(),
      width: widthMatch ? Number(widthMatch[1]) : tagName === "canvas" ? 800 : 0,
      height: heightMatch ? Number(heightMatch[1]) : tagName === "canvas" ? 600 : 0,
      textContent: innerText,
    });
  }
  return elements;
}

function createCanvas2DContextStub(canvasEl) {
  const noop = () => {};
  const gradientStub = { addColorStop: noop };
  return {
    canvas: canvasEl,
    fillStyle: "#000000",
    strokeStyle: "#000000",
    lineWidth: 1,
    font: "12px sans-serif",
    textAlign: "start",
    textBaseline: "alphabetic",
    globalAlpha: 1.0,
    shadowBlur: 0,
    shadowColor: "transparent",
    fillRect: noop,
    clearRect: noop,
    strokeRect: noop,
    beginPath: noop,
    closePath: noop,
    moveTo: noop,
    lineTo: noop,
    arc: noop,
    arcTo: noop,
    ellipse: noop,
    rect: noop,
    quadraticCurveTo: noop,
    bezierCurveTo: noop,
    fill: noop,
    stroke: noop,
    clip: noop,
    fillText: noop,
    strokeText: noop,
    measureText: (txt) => ({ width: String(txt || "").length * 8 }),
    save: noop,
    restore: noop,
    translate: noop,
    rotate: noop,
    scale: noop,
    setTransform: noop,
    resetTransform: noop,
    drawImage: noop,
    createLinearGradient: () => gradientStub,
    createRadialGradient: () => gradientStub,
    setLineDash: noop,
    getLineDash: () => [],
    getImageData: (_x, _y, w, h) => ({
      width: w,
      height: h,
      data: new Uint8ClampedArray(Math.max(1, w * h * 4)),
    }),
    putImageData: noop,
  };
}

function createElementStub(spec) {
  const listeners = new Map();
  const el = {
    id: spec.id || "",
    tagName: spec.tagName || "DIV",
    width: spec.width || 0,
    height: spec.height || 0,
    clientWidth: spec.width || 800,
    clientHeight: spec.height || 600,
    textContent: spec.textContent || "",
    innerText: spec.textContent || "",
    innerHTML: spec.textContent || "",
    value: "",
    style: {},
    dataset: {},
    classList: {
      add() {},
      remove() {},
      toggle() {},
      contains() {
        return false;
      },
    },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    removeEventListener(type, fn) {
      if (!listeners.has(type)) return;
      listeners.set(
        type,
        listeners.get(type).filter((f) => f !== fn)
      );
    },
    dispatchEvent(evt) {
      const fns = listeners.get(evt.type) || [];
      for (const fn of [...fns]) fn(evt);
      return true;
    },
    getBoundingClientRect() {
      return {
        x: 0,
        y: 0,
        top: 0,
        left: 0,
        width: el.width || 800,
        height: el.height || 600,
        right: el.width || 800,
        bottom: el.height || 600,
      };
    },
    focus() {},
    blur() {},
  };
  const ctx2d = createCanvas2DContextStub(el);
  el.getContext = () => ctx2d;
  return el;
}

function normalizeKeySpec(step) {
  let key = step.key;
  let code = step.code;
  if (key === undefined && code !== undefined) {
    if (code === "Space") key = " ";
    else if (code.startsWith("Key") && code.length === 4) key = code.slice(3).toLowerCase();
    else if (code.startsWith("Digit") && code.length === 6) key = code.slice(5);
    else key = code;
  }
  if (code === undefined && key !== undefined) {
    if (key === " " || key === "Spacebar") code = "Space";
    else if (/^[a-zA-Z]$/.test(key)) code = "Key" + key.toUpperCase();
    else if (/^[0-9]$/.test(key)) code = "Digit" + key;
    else code = key;
  }
  return {
    key: key !== undefined ? String(key) : "",
    code: code !== undefined ? String(code) : "",
  };
}

function buildSandbox(html, seed) {
  const parsedSpecs = parseHtmlElements(html);
  const elementCache = new Map();
  let firstCanvas = null;
  for (const [id, spec] of parsedSpecs.entries()) {
    const stub = createElementStub(spec);
    elementCache.set(id, stub);
    if (stub.tagName === "CANVAS" && !firstCanvas) firstCanvas = stub;
  }

  const windowListeners = new Map();
  const documentListeners = new Map();

  let nowMs = 0;
  let nextTimerId = 1;
  const intervals = new Map();
  const timeouts = new Map();
  let nextRafId = 1;
  const rafCallbacks = new Map();

  const storageData = new Map();
  const localStorageStub = {
    getItem(k) {
      return storageData.has(String(k)) ? storageData.get(String(k)) : null;
    },
    setItem(k, v) {
      storageData.set(String(k), String(v));
    },
    removeItem(k) {
      storageData.delete(String(k));
    },
    clear() {
      storageData.clear();
    },
  };

  function getOrCreateElement(id, fallbackTag) {
    const key = String(id);
    if (!elementCache.has(key)) {
      const tag = (fallbackTag || (key.toLowerCase().includes("canvas") || key === "c" || key === "game" ? "CANVAS" : "DIV")).toUpperCase();
      const stub = createElementStub({
        id: key,
        tagName: tag,
        width: tag === "CANVAS" ? 800 : 0,
        height: tag === "CANVAS" ? 600 : 0,
        textContent: "",
      });
      elementCache.set(key, stub);
      if (tag === "CANVAS" && !firstCanvas) firstCanvas = stub;
    }
    return elementCache.get(key);
  }

  const bodyEl = createElementStub({ id: "body", tagName: "BODY", width: 800, height: 600 });

  const documentStub = {
    body: bodyEl,
    documentElement: createElementStub({ id: "html", tagName: "HTML", width: 800, height: 600 }),
    getElementById(id) {
      return getOrCreateElement(id);
    },
    querySelector(sel) {
      const s = String(sel || "").trim();
      if (s.startsWith("#")) return getOrCreateElement(s.slice(1));
      if (s.toLowerCase() === "canvas") {
        if (!firstCanvas) firstCanvas = getOrCreateElement("__canvas__", "CANVAS");
        return firstCanvas;
      }
      return getOrCreateElement(s);
    },
    querySelectorAll(sel) {
      return [documentStub.querySelector(sel)];
    },
    createElement(tag) {
      const t = String(tag || "div").toUpperCase();
      return createElementStub({
        id: "",
        tagName: t,
        width: t === "CANVAS" ? 800 : 0,
        height: t === "CANVAS" ? 600 : 0,
      });
    },
    addEventListener(type, fn) {
      if (!documentListeners.has(type)) documentListeners.set(type, []);
      documentListeners.get(type).push(fn);
    },
    removeEventListener(type, fn) {
      if (!documentListeners.has(type)) return;
      documentListeners.set(
        type,
        documentListeners.get(type).filter((f) => f !== fn)
      );
    },
  };

  function setIntervalStub(fn, ms) {
    const id = nextTimerId++;
    intervals.set(id, { id, fn, ms: Math.max(1, Number(ms) || 16), active: true });
    return id;
  }

  function clearIntervalStub(id) {
    const entry = intervals.get(id);
    if (entry) entry.active = false;
    intervals.delete(id);
  }

  function setTimeoutStub(fn, ms) {
    const id = nextTimerId++;
    timeouts.set(id, { id, fn, due: nowMs + Math.max(0, Number(ms) || 0), active: true });
    return id;
  }

  function clearTimeoutStub(id) {
    timeouts.delete(id);
  }

  function requestAnimationFrameStub(fn) {
    const id = nextRafId++;
    rafCallbacks.set(id, fn);
    return id;
  }

  function cancelAnimationFrameStub(id) {
    rafCallbacks.delete(id);
  }

  function dispatchKey(step) {
    const eventType = step.event || "keydown";
    const { key, code } = normalizeKeySpec(step);
    const evt = {
      type: eventType,
      key,
      code,
      keyCode: key.length === 1 ? key.toUpperCase().charCodeAt(0) : 0,
      which: key.length === 1 ? key.toUpperCase().charCodeAt(0) : 0,
      repeat: Boolean(step.repeat),
      preventDefault() {},
      stopPropagation() {},
    };
    const winFns = windowListeners.get(eventType) || [];
    for (const fn of [...winFns]) fn(evt);
    const docFns = documentListeners.get(eventType) || [];
    for (const fn of [...docFns]) fn(evt);
  }

  function stepTicks(count) {
    const n = Math.max(0, Number(count) || 0);
    for (let i = 0; i < n; i++) {
      const activeEntries = [...intervals.values()].filter((e) => e.active);
      if (activeEntries.length === 0) break;
      const minMs = Math.min(...activeEntries.map((e) => e.ms));
      nowMs += minMs;
      for (const entry of activeEntries) {
        if (entry.active && typeof entry.fn === "function") {
          entry.fn();
        }
      }
      for (const [tid, tEntry] of [...timeouts.entries()]) {
        if (tEntry.active && tEntry.due <= nowMs) {
          timeouts.delete(tid);
          if (typeof tEntry.fn === "function") tEntry.fn();
        }
      }
    }
  }

  function stepRaf(frames, dtMs) {
    const n = Math.max(0, Number(frames) || 0);
    const stepMs = Number(dtMs) > 0 ? Number(dtMs) : 16.6667;
    for (let i = 0; i < n; i++) {
      nowMs += stepMs;
      const snapshot = [...rafCallbacks.entries()];
      rafCallbacks.clear();
      for (const [, fn] of snapshot) {
        if (typeof fn === "function") fn(nowMs);
      }
    }
  }

  const mathObj = Object.create(Math);
  mathObj.random = createSeededRandom(seed);

  const harnessApi = {
    dispatchKey,
    stepTicks,
    stepRaf,
    now: () => nowMs,
    activeIntervalCount: () => [...intervals.values()].filter((e) => e.active).length,
    activeIntervalMs: () => {
      const active = [...intervals.values()].filter((e) => e.active);
      return active.length > 0 ? active[0].ms : null;
    },
    pendingRafCount: () => rafCallbacks.size,
    getElementText: (id) => (elementCache.has(id) ? elementCache.get(id).textContent : null),
    notes: {},
  };

  const sandbox = {
    console: { log() {}, warn() {}, error() {}, info() {} },
    Math: mathObj,
    Date,
    JSON,
    Number,
    String,
    Boolean,
    Array,
    Object,
    RegExp,
    Map,
    Set,
    WeakMap,
    WeakSet,
    Error,
    TypeError,
    RangeError,
    SyntaxError,
    Uint8Array,
    Uint8ClampedArray,
    Int32Array,
    Float32Array,
    Float64Array,
    parseInt,
    parseFloat,
    isNaN,
    isFinite,
    Infinity,
    NaN,
    undefined,
    localStorage: localStorageStub,
    sessionStorage: localStorageStub,
    navigator: { userAgent: "AgentBuilderHeadlessVM/1.0" },
    performance: { now: () => nowMs },
    document: documentStub,
    setInterval: setIntervalStub,
    clearInterval: clearIntervalStub,
    setTimeout: setTimeoutStub,
    clearTimeout: clearTimeoutStub,
    requestAnimationFrame: requestAnimationFrameStub,
    cancelAnimationFrame: cancelAnimationFrameStub,
    alert() {},
    confirm() {
      return true;
    },
    __harness: harnessApi,
  };

  const windowStub = sandbox;
  windowStub.window = windowStub;
  windowStub.self = windowStub;
  windowStub.globalThis = windowStub;
  windowStub.innerWidth = 800;
  windowStub.innerHeight = 600;
  windowStub.devicePixelRatio = 1;
  windowStub.addEventListener = function addWindowListener(type, fn) {
    if (!windowListeners.has(type)) windowListeners.set(type, []);
    windowListeners.get(type).push(fn);
  };
  windowStub.removeEventListener = function removeWindowListener(type, fn) {
    if (!windowListeners.has(type)) return;
    windowListeners.set(
      type,
      windowListeners.get(type).filter((f) => f !== fn)
    );
  };

  return { ctx: vm.createContext(sandbox), harness: harnessApi };
}

function safeClone(val) {
  try {
    return JSON.parse(JSON.stringify(val));
  } catch (_e) {
    return String(val);
  }
}

function executeActionStep(step, ctx, harness) {
  if (!step) return;
  if (typeof step === "string") {
    const trimmed = step.trim();
    if (trimmed.startsWith("key:") || trimmed.startsWith("keydown:") || trimmed.startsWith("keyup:")) {
      const [prefix, rawKey] = trimmed.split(":", 2);
      const event = prefix === "keyup" ? "keyup" : "keydown";
      const k = rawKey === "SPACE" || rawKey === "Space" ? " " : rawKey;
      harness.dispatchKey({ event, key: k, code: rawKey === "SPACE" ? "Space" : undefined });
      return;
    }
    const tickMatch = /^ticks?\s*:\s*(\d+)$/i.exec(trimmed);
    if (tickMatch) {
      harness.stepTicks(Number(tickMatch[1]));
      return;
    }
    const rafMatch = /^raf\s*:\s*(\d+)(?:\s*@\s*([\d.]+))?$/i.exec(trimmed);
    if (rafMatch) {
      harness.stepRaf(Number(rafMatch[1]), rafMatch[2] ? Number(rafMatch[2]) : 16.6667);
      return;
    }
    if (trimmed.startsWith("eval:")) {
      vm.runInContext(trimmed.slice(5), ctx, { timeout: 1000 });
      return;
    }
    // Prose documentation step (non-action label) — no-op
    return;
  }

  if (typeof step === "object") {
    const action = step.action || step.type;
    if (action === "key" || action === "keydown" || action === "keyup") {
      harness.dispatchKey({
        event: action === "keyup" ? "keyup" : step.event || "keydown",
        key: step.key,
        code: step.code,
        repeat: step.repeat,
      });
    } else if (action === "tick" || action === "ticks") {
      harness.stepTicks(step.count !== undefined ? step.count : 1);
    } else if (action === "raf") {
      harness.stepRaf(step.frames !== undefined ? step.frames : 1, step.dt_ms);
    } else if (action === "eval") {
      vm.runInContext(String(step.code || ""), ctx, { timeout: 1000 });
    }
  }
}

function inspectIdentifiers(expr, ctx) {
  const reserved = new Set([
    "true",
    "false",
    "null",
    "undefined",
    "typeof",
    "instanceof",
    "return",
    "const",
    "let",
    "var",
    "function",
    "Array",
    "Number",
    "String",
    "Boolean",
    "Math",
    "Object",
    "JSON",
  ]);
  const tokens = expr.match(/\b[a-zA-Z_$][a-zA-Z0-9_$]*\b/g) || [];
  const snapshot = {};
  for (const tok of tokens) {
    if (reserved.has(tok) || Object.prototype.hasOwnProperty.call(snapshot, tok)) continue;
    try {
      const val = vm.runInContext(`typeof ${tok} !== 'undefined' ? ${tok} : '__undefined__'`, ctx, {
        timeout: 250,
      });
      if (val !== "__undefined__" && typeof val !== "function") {
        snapshot[tok] = safeClone(val);
      }
    } catch (_err) {
      // Ignore non-top-level property names (e.g. `.x`, `.length`, arrow params)
    }
  }
  return snapshot;
}

function evaluateAssertion(assertionSpec, ctx) {
  const isObj = typeof assertionSpec === "object" && assertionSpec !== null;
  const expr = isObj ? String(assertionSpec.expr || "") : String(assertionSpec || "");
  const description = isObj ? String(assertionSpec.description || expr) : expr;
  const expected = isObj && Object.prototype.hasOwnProperty.call(assertionSpec, "expected")
    ? assertionSpec.expected
    : true;

  let passed = false;
  let evalError = null;
  try {
    passed = Boolean(vm.runInContext(`Boolean(${expr})`, ctx, { timeout: 1000 }));
  } catch (err) {
    passed = false;
    evalError = `${err.name}: ${err.message}`;
  }

  let actual = passed;
  if (isObj && assertionSpec.actual_expr) {
    try {
      actual = safeClone(vm.runInContext(`(${assertionSpec.actual_expr})`, ctx, { timeout: 1000 }));
    } catch (err) {
      actual = { error: `${err.name}: ${err.message}` };
    }
  } else if (!passed) {
    const vars = inspectIdentifiers(expr, ctx);
    actual = evalError ? { error: evalError, bindings: vars } : vars;
  }

  return {
    passed,
    description,
    expr,
    expected: safeClone(expected),
    actual,
    error: evalError,
  };
}

function runCase(html, scripts, testCase) {
  const caseId = String(testCase.id || testCase.case_id || "unnamed_case");
  const scenario =
    testCase.scenario ||
    []
      .concat(testCase.given || [], testCase.when || [], testCase.then || [])
      .map((x) => (typeof x === "string" ? x : JSON.stringify(x)))
      .join(" -> ");

  const { ctx, harness } = buildSandbox(html, testCase.seed !== undefined ? testCase.seed : 42);

  try {
    for (const code of scripts) {
      vm.runInContext(code, ctx, { timeout: 2000 });
    }
  } catch (err) {
    return {
      id: caseId,
      passed: false,
      scenario,
      expected: "HTML <script> executes cleanly without runtime error",
      actual: `${err.name}: ${err.message}`,
      evidence: { phase: "script_boot", stack: String(err.stack || err) },
    };
  }

  const givenSteps = Array.isArray(testCase.given) ? testCase.given : [];
  const whenSteps = Array.isArray(testCase.when) ? testCase.when : [];
  const assertions = Array.isArray(testCase.assertions) ? testCase.assertions : [];

  try {
    for (const step of givenSteps) executeActionStep(step, ctx, harness);
    for (const step of whenSteps) executeActionStep(step, ctx, harness);
  } catch (err) {
    return {
      id: caseId,
      passed: false,
      scenario,
      expected: "Given/When steps execute without exception",
      actual: `${err.name}: ${err.message}`,
      evidence: { phase: "steps", stack: String(err.stack || err) },
    };
  }

  if (assertions.length === 0) {
    return {
      id: caseId,
      passed: false,
      scenario,
      expected: "At least one executable assertion",
      actual: "0 assertions provided",
      evidence: { phase: "assertions_missing" },
    };
  }

  const assertionResults = [];
  for (const aSpec of assertions) {
    const res = evaluateAssertion(aSpec, ctx);
    assertionResults.push(res);
    if (!res.passed) {
      return {
        id: caseId,
        passed: false,
        scenario,
        expected: res.expected,
        actual: res.actual,
        evidence: {
          failed_assertion: res.description,
          expression: res.expr,
          error: res.error,
          notes: safeClone(harness.notes),
          assertion_results: assertionResults,
        },
      };
    }
  }

  return {
    id: caseId,
    passed: true,
    scenario,
  };
}

function main() {
  const payloadPath = process.argv[2];
  if (!payloadPath) {
    process.stderr.write("Usage: node js_harness.js <payload.json>\n");
    process.exit(2);
  }

  const payload = JSON.parse(fs.readFileSync(payloadPath, "utf8"));
  const htmlPath = payload.html_path;
  const cases = Array.isArray(payload.cases) ? payload.cases : [];

  if (!htmlPath || !fs.existsSync(htmlPath)) {
    process.stdout.write(
      JSON.stringify({
        passed: [],
        failed: [
          {
            id: "harness.html_artifact_missing",
            scenario: "Load HTML5 canvas artifact",
            expected: "Existing HTML file with <canvas> and <script>",
            actual: `Missing file: ${htmlPath}`,
            evidence: { html_path: htmlPath },
          },
        ],
      })
    );
    return;
  }

  const html = fs.readFileSync(htmlPath, "utf8");
  if (!/<canvas\b/i.test(html)) {
    process.stdout.write(
      JSON.stringify({
        passed: [],
        failed: [
          {
            id: "harness.canvas_element_missing",
            scenario: "Verify HTML5 artifact contains a <canvas> element",
            expected: "<canvas> element present",
            actual: "No <canvas> tag found in HTML",
            evidence: { html_path: htmlPath },
          },
        ],
      })
    );
    return;
  }

  const scripts = extractScripts(html);
  if (scripts.length === 0) {
    process.stdout.write(
      JSON.stringify({
        passed: [],
        failed: [
          {
            id: "harness.script_element_missing",
            scenario: "Extract <script> blocks from HTML5 canvas artifact",
            expected: "At least one <script> block",
            actual: "0 <script> blocks found",
            evidence: { html_path: htmlPath },
          },
        ],
      })
    );
    return;
  }

  const passed = [];
  const failed = [];
  for (const tc of cases) {
    const outcome = runCase(html, scripts, tc);
    if (outcome.passed) {
      passed.push(outcome.id);
    } else {
      failed.push({
        id: outcome.id,
        scenario: outcome.scenario,
        expected: outcome.expected,
        actual: outcome.actual,
        evidence: outcome.evidence,
      });
    }
  }

  process.stdout.write(JSON.stringify({ passed, failed }));
}

main();
