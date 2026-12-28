// Runs the page's runtime for the conformance tests that are written in Python
// (tests/conformance/live.py): each line of the input is a request as JSON, and each line of the
// output is its answer. A page holds one model and one element for each view and each control of it.
import { createInterface } from "node:readline";

import { define, frames, markSeen, runtimeOf } from "../src/elements.ts";
import { Complex, Ref, Tagged } from "../src/builtins.ts";
import { Ratio, readRatio } from "../src/exact.ts";
define();

// An error in a listener or in a frame reaches no request, so it is kept for the next one.
const failures: string[] = [];
window.addEventListener("error", (event: Any) => failures.push(String(event.error?.stack ?? event.message)));

let queued: ((ms: number) => void)[] = [];
let clock = 0;
frames.request = (callback) => {
  queued.push(callback);
};
frames.now = () => clock;

const PAGE_KINDS = "canvas readout display slider range-slider dial number-field text-field toggle select multi-select button play stepper".split(" ");
// biome-ignore lint/suspicious/noExplicitAny: a request and a value are any JSON.
type Any = any;
let rt: Any = null;

/** A value as JSON, with each kind that JSON lacks written as an object of one member. */
function out(v: Any): Any {
  if (v instanceof Tagged) return out((v as Any).value);
  if (v instanceof Complex) return { complex: [v.re, v.im] };
  if (typeof v === "bigint") return { int: String(v) };
  if (typeof v === "number" && !Number.isFinite(v)) return { bad: String(v) };
  if (Object.is(v, -0)) return 0;
  if (v instanceof Ref) return { object: (v as Any).id, name: rt.objects[(v as Any).id]["full-name"] ?? "" };
  if (v instanceof Ratio) return { ratio: [String(v.num), String(v.den)] };
  if (Array.isArray(v)) return v.map(out);
  if (typeof v === "function") return { function: true };
  if (v !== null && typeof v === "object") return { other: v.constructor?.name ?? "?" };
  return v === undefined ? { bad: "undefined" } : v;
}

/** A value that a request holds, as the runtime holds it. */
function back(v: Any): Any {
  if (Array.isArray(v)) return v.map(back);
  if (v === null || typeof v !== "object") return v;
  if ("complex" in v) return new Complex(v.complex[0], v.complex[1]);
  if ("object" in v) return new Ref(v.object);
  if ("int" in v) return BigInt(v.int);
  if ("ratio" in v) return readRatio(v.ratio);
  throw new Error(`no value is ${JSON.stringify(v)}`);
}

/** The entry and the attribute that a name stands for: a variable, an object, or N.A. */
function place(name: string): [number, string | null] {
  const id = rt.find(name);
  if (id !== undefined) return [id, null];
  const dot = name.lastIndexOf(".");
  const holder = dot < 0 ? undefined : rt.find(name.slice(0, dot));
  if (holder === undefined) throw new Error(`no container ${name}`);
  return [holder, name.slice(dot + 1)];
}

const control = (name: string, input: string): Any => {
  const el = document.querySelector(`[name="${name}"] [data-mtp-input="${input}"]`);
  if (!el) throw new Error(`${name} has no input ${input}`);
  return el;
};

const OPS: Record<string, (r: Any) => Any> = {
  load({ doc }) {
    queued = [];
    const elements = doc.objects.filter((o: Any) => PAGE_KINDS.includes(o.kind) && o["full-name"] !== null);
    document.body.innerHTML = `<mtp-model id="m"></mtp-model>${elements.map((o: Any) => `<mtp-${o.kind} model="m" name="${o["full-name"]}"></mtp-${o.kind}>`).join("")}`;
    const model = document.querySelector("mtp-model") as Any;
    model.doc = doc;
    rt = runtimeOf(model);
    if (!rt) throw new Error(model.error ?? "the runtime refused the file");
    const wrong = [...document.querySelectorAll("pre.mtp-error")].map((e) => e.textContent);
    return wrong.length ? { errors: wrong } : null;
  },
  get({ name }) {
    const [id, attr] = place(name);
    return out(rt.value(id, attr));
  },
  exists: ({ name }) => rt.exists(place(name)[0]),
  /** The value of each container of the file, or the message of the error that reading it gives,
   * after the writes given, each [entry, attribute, value]. Then the errors that the page shows. */
  containers({ doc, writes }) {
    for (const [i, attr, value] of writes) rt.write(i, attr, back(value));
    const read = (i: number, attr: string | null) => {
      try {
        return { value: out(rt.value(i, attr)) };
      } catch (e) {
        return { error: e instanceof Error ? e.message : String(e) };
      }
    };
    const values = doc.objects.flatMap((o: Any, i: number) => {
      const there = rt.exists(i);
      const own = o.value !== undefined && "type" in Object(o.value) ? [[i, null, there, read(i, null)]] : [];
      return [...own, ...Object.keys(o.attrs ?? {}).map((a) => [i, a, there, read(i, a)])];
    });
    return { values, errors: [...failures.splice(0), ...[...document.querySelectorAll("pre.mtp-error")].map((e) => e.textContent)] };
  },
  write({ name, value }) {
    const [id, attr] = place(name);
    return rt.write(id, attr, back(value));
  },
  press({ name, input }) {
    control(name, input).click();
    return null;
  },
  pointer({ name, input, type, x, y, init }) {
    const el = input === null ? document.querySelector(`[name="${name}"] svg`)! : control(name, input);
    el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, button: 0, ...init }));
    return null;
  },
  pointerOn({ shape, type, x, y, init }) {
    const el = document.querySelector(`mtp-canvas [data-mtp-id="${place(shape)[0]}"]`);
    if (!el) throw new Error(`no canvas draws ${shape}`);
    el.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, button: 0, ...init }));
    return null;
  },
  /** Uses one thing of the page: clicks an input of a control, or presses on a shape, moves and lets
   * go. pick is a number from 0 to 1 that chooses it. Gives what it used. */
  use({ pick, x, y }) {
    const inputs = [...document.querySelectorAll("[data-mtp-input]")].filter((e) => !(e as Any).disabled);
    const shapes = [...document.querySelectorAll("mtp-canvas svg [data-mtp-id], mtp-display [data-mtp-id]")];
    const all = [...inputs, ...shapes];
    if (all.length === 0) return null;
    const el = all[Math.min(Math.floor(pick * all.length), all.length - 1)] as Any;
    const at = (type: string, dx: number, dy: number) =>
      (el.isConnected ? el : document.body).dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: dx, clientY: dy, pointerId: 1, button: 0, pointerType: "mouse" }));
    for (const [type, dx, dy] of [["pointerover", 0, 0], ["pointermove", 0, 0], ["pointerdown", 0, 0], ["pointermove", x, y], ["pointerup", x, y]] as const) at(type, dx, dy);
    if (typeof el.click === "function") el.click();
    return `${el.closest("[name]")?.getAttribute("name")} ${el.getAttribute("data-mtp-input") ?? el.tagName}`;
  },
  pass({ seconds, step }) {
    for (let t = 0; t < seconds - 1e-9; t += step) {
      clock += step * 1000;
      const now = queued;
      queued = [];
      for (const f of now) f(clock);
    }
    return null;
  },
  /** Marks a copy of a view as having come into view, which nothing does where no page scrolls. */
  seen({ name }) {
    markSeen(document.querySelector(`[name="${name}"]`)!);
    return null;
  },
  text: ({ name }) => document.querySelector(`[name="${name}"]`)?.textContent ?? null,
  drawn: ({ shape }) => document.querySelector(`mtp-canvas [data-mtp-id="${place(shape)[0]}"]`) !== null,
};

for await (const line of createInterface({ input: process.stdin })) {
  const request = JSON.parse(line);
  let answer: Any;
  try {
    answer = { ok: OPS[request.op]!(request) };
  } catch (e) {
    answer = { error: e instanceof Error ? e.message : String(e) };
  }
  process.stdout.write(`${JSON.stringify(answer)}\n`);
}
