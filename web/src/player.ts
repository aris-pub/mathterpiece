// Plays the movement of a writer (docs/spec/time.md). A movement is an expression: each member of a
// group is evaluated when it starts, and its start is worked out from the lag that it has and the
// duration of the member before it. Time is that of the writer, in seconds, and goes forward only: a
// play that goes back sets a state and starts again from the start of a step.
import { Tagged } from "./builtins.ts";
import type { Expr, GroupParts, Guard, MoveParts, Target, Type } from "./doc.ts";
import { toReal } from "./exact.ts";
import { guarded } from "./guards.ts";
import { type FnValue, Movement, type Placing, type Runtime, itemOf } from "./runtime.ts";
import { same } from "./same.ts";
import { type Moves, along, jumps } from "./transitions.ts";

/**
 * What a player moves in place of the model: a canvas's stand-ins (docs/spec/lifecycle.md, rule
 * stand-ins). A move reads the value of what it moves from here when it starts, ends here at the
 * resting value when it has no to, and hands each value over with how far along it is, so that what
 * it moves can follow values the scene goes on changing.
 */
export interface Stage {
  /** Whether it holds a stand-in that a write to an attribute of the entry moves. */
  moves(id: number): boolean;
  value(id: number, attr: string | null): unknown;
  rest(id: number, attr: string | null): unknown;
  starts(id: number, attr: string | null): void;
  write(id: number, attr: string | null, value: unknown, move: StageMove): void;
}

/** A move's to as read when it started, whether it had one, how far along it is, and the value there
 * on its path between two ends. */
export interface StageMove {
  to: unknown;
  between: (from: unknown, to: unknown) => unknown;
  toGiven: boolean;
  along: number;
  moves: Moves;
}

/** A step's span in time, without its rest, for a play's bars. */
export interface Span {
  start: number;
  end: number;
}

/** The arguments that a group sets for its members (rule movement-defaults). */
type Defaults = GroupParts["defaults"] & { locals: Record<string, unknown> };

/** A move while it runs: its ends, its ease and its path, read when it started. */
interface Running {
  targets: Target[];
  /** For each target, the containers that it stands for and how each is written, or null when every
   * value is written as it is. */
  placed: { h: Target; p: Placing | null }[][] | null;
  start: number;
  duration: number;
  from: unknown;
  to: unknown;
  toGiven: boolean;
  moves: Moves;
  ease: FnValue | null;
  path: FnValue | null;
}

/** A member that starts at a time. Members that start at one time and one stage start together, and
 * one of a later stage starts after them (rule start-order). */
interface Start {
  at: number;
  stage: number;
  top: number;
  run: () => void;
}

/** A move as laid out ahead of time, to work out a state or the spans of the steps. */
interface Laid {
  parts: MoveParts;
  locals: Record<string, unknown>;
  duration: number;
  start: number;
  stage: number;
  top: number;
}

const NO_DEFAULTS: Defaults = { duration: null, ease: null, lag: null, locals: {} };
const NEVER = Number.POSITIVE_INFINITY;

// Two sums of the same durations, added in another order, can differ in their last digit.
const eps = (x: number) => 1e-9 * Math.max(1, Math.abs(x));
const begun = (t: number, start: number) => t >= start - eps(start);

export class Player {
  private at = 0;
  // The members that have not started yet, and the moves that run.
  private starts: Start[] = [];
  private running: Running[] = [];
  // The moves that start together, which all read before any of them writes.
  private together: Running[] | null = null;
  // The members of steps from this one on do not start: a stepper ends at the end of a step.
  private upTo = NEVER;
  // The last step that has started, and when its round did.
  private step = 0;
  private round = 0;
  private known: { duration: number; spans: Span[] } | null = null;
  // What each container held before this player first wrote to it.
  private origins = new Map<string, [Target, unknown]>();

  constructor(
    private rt: Runtime,
    private movement: Expr,
    private guards: Guard[] = [],
    private rest = 0,
    private into: Stage | null = null,
    // The names that the movement reads from around it: that of the pointer, in a listener.
    private names: Record<string, unknown> = {},
  ) {
    this.place(0);
  }

  // What it moves, and when -------------------------------------------------------------------

  /** The variables and attributes that it may write, as "id:attr". */
  get targets(): string[] {
    const found = new Set<string>();
    const seen = new Set<number>();
    const called = new Set<number>();
    const walk = (e: Expr): void => {
      const [form, , ...parts] = e;
      if (form === "move") for (const [id, attr] of (parts[0] as MoveParts).target ?? []) found.add(`${id}:${attr ?? ""}`);
      else if (form === "with-lag") (parts[0] as GroupParts).members.forEach(walk);
      else if (form === "if") (parts.slice(1) as Expr[]).forEach(walk);
      else if (form === "call" && typeof parts[0] === "number" && !called.has(parts[0])) {
        called.add(parts[0]);
        walk(this.rt.doc.functions[parts[0]]!.body);
      } else if (form === "object" && !seen.has(parts[0] as number)) {
        seen.add(parts[0] as number);
        const named = this.rt.objects[parts[0] as number]!.movementValue;
        if (named) walk(named);
      }
    };
    walk(this.movement);
    return [...found];
  }

  /** The seconds that the movement lasts, as it would play from now on. */
  get duration(): number {
    return this.layout().duration;
  }

  /** The span of each step of one round (docs/spec/controls.md, rule movement-steps). */
  get spans(): Span[] {
    return this.layout().spans;
  }

  private layout(): { duration: number; spans: Span[] } {
    if (!this.known) {
      const spans: Span[] = [];
      const m = this.whole();
      let t = 0;
      this.stepsOf(m).forEach(({ value, defaults }) => {
        const d = this.lay(value, t, 0, 0, defaults, []).end - t;
        spans.push({ start: t, end: t + d });
        t += d + this.rest;
      });
      const round = Math.max(0, ...spans.map((s) => s.end));
      const rounds = m?.form === "with-lag" && this.isStepped(m) ? ((m.parts as GroupParts).rounds ?? NEVER) : 1;
      this.known = { spans, duration: round === 0 ? 0 : round * rounds };
    }
    return this.known;
  }

  private whole(): Movement | null {
    return this.rt.movement(this.movement, this.names);
  }

  /** The members of a group, each with the group's arguments for it, or the one movement. */
  private stepsOf(m: Movement | null): { value: Movement | null; defaults: Defaults }[] {
    if (m === null || !this.isStepped(m)) return [{ value: m, defaults: NO_DEFAULTS }];
    const g = m.parts as GroupParts;
    const defaults = { ...g.defaults, locals: m.locals };
    return g.members.map((e) => ({ value: this.member(e, m), defaults }));
  }

  /** Whether the members of a movement are its steps: every one after the first has the lag 1. */
  private isStepped(m: Movement): boolean {
    if (m.form !== "with-lag") return false;
    const g = m.parts as GroupParts;
    return g.members.length > 0 && g.members.slice(1).every((e) => this.lagOf(this.member(e, m), g) === 1);
  }

  private member(e: Expr, around: Movement): Movement | null {
    return this.rt.asMovement(this.rt.evaluate(e, around.locals));
  }

  private lagOf(m: Movement | null, g: GroupParts): number {
    return m?.parts.lag ?? g.defaults.lag ?? 0.5;
  }

  /** Where the moves of a movement start and end, with every member evaluated now. Each round of a
   * group is like its first one. */
  private lay(m: Movement | null, start: number, stage: number, top: number, defaults: Defaults, out: Laid[]): { end: number; stage: number } {
    if (m === null) return { end: start, stage };
    if (m.form === "move") {
      const parts = m.parts as MoveParts;
      const duration = parts.duration ?? defaults.duration ?? 0;
      out.push({ parts, locals: m.locals, duration, start, stage, top });
      return { end: start + duration, stage };
    }
    const g = m.parts as GroupParts;
    const own = { ...g.defaults, locals: m.locals };
    let [at, end, last, now] = [start, start, stage, stage];
    let before: { end: number; stage: number } | null = null;
    for (const e of g.members) {
      const value = this.member(e, m);
      if (before !== null) {
        const lag = this.lagOf(value, g);
        const lasts = before.end - at;
        at += lasts === NEVER ? (lag === 0 ? 0 : NEVER) : lag * lasts;
        if (at === NEVER) break;
        if (lag >= 1) now = before.stage + 1;
      }
      before = this.lay(value, at, now, top, own, out);
      end = Math.max(end, before.end);
      last = Math.max(last, before.stage);
    }
    const round = end - start;
    if (g.rounds === null) return { end: round > 0 ? NEVER : start, stage: last };
    return { end: start + round * g.rounds, stage: last };
  }

  // Playing -----------------------------------------------------------------------------------

  /** How far in it stands, in seconds. */
  get time(): number {
    return this.at;
  }

  get done(): boolean {
    return this.starts.every((s) => s.top >= this.upTo) && this.running.length === 0;
  }

  /** Where it stands in its round. */
  get position(): number {
    return this.at - this.round;
  }

  /** The step that has started last, counted from 0. */
  get stepNow(): number {
    return this.step;
  }

  /** Holds the members of the steps from the kth on from starting. */
  holdFrom(k: number): void {
    this.upTo = k;
  }

  /** The step that a time of the first round is in: the last one that has started by then. */
  stepAt(time: number): number {
    const later = this.spans.findIndex((s) => !begun(time, s.start));
    return later < 0 ? this.spans.length - 1 : Math.max(later - 1, 0);
  }

  /** Stands at the start of the step k of the first round, without writing anything. The moves of the
   * steps before it are left out. */
  place(k: number): void {
    this.clear();
    this.at = this.spans[k]?.start ?? 0;
    this.step = k;
    const from = this.at;
    this.starts.push({
      at: from,
      stage: 0,
      top: k,
      run: () => {
        const m = this.whole();
        if (m !== null && this.isStepped(m)) this.playRounds(m, from, 0, k, () => {}, 1, true);
        else this.begin(m, from, 0, 0, NO_DEFAULTS, () => {});
      },
    });
  }

  /** Works out the states with what the containers held before another player of the same writer wrote
   * to them, since a frame that a step moves may hold a container that an earlier step moved. */
  follow(player: Player): Player {
    this.origins = player.origins;
    return player;
  }

  /** Forgets all that it has played, so that the next run starts from the values of that moment. */
  release(): void {
    this.clear();
    this.origins.clear();
  }

  private clear(): void {
    this.starts = [];
    this.running = [];
    this.round = 0;
    this.known = null;
  }

  /** Writes every move as it stands t seconds in. */
  seek(time: number): void {
    // The page hears of a frame's writes once, at its end: a round may write many times.
    this.rt.together(() => {
      this.advance(time);
      this.at = time;
    });
  }

  /** Stands at a time of the first round as a drag of the bars does (rule play-scrub): it sets the
   * state before the step that the time is in, and plays that step up to the time. A container that the
   * state does not hold first gets back what it held before the drag, so that the step starts from
   * the same values wherever the pointer has been. */
  scrub(time: number): void {
    const k = this.stepAt(time);
    this.rt.together(() => {
      // The last one first, since a list may hold what an earlier write put into an item of it.
      for (const [[id, attr], v] of [...this.origins.values()].reverse()) this.rt.write(id, attr, v);
      this.setState(k);
      this.place(k);
      this.seek(time);
    });
  }

  private advance(time: number): void {
    for (;;) {
      const next = this.next();
      if (next === null || !begun(time, next.at)) break;
      // The moves under way are first brought to the instant at which others start, so that those
      // read what the ones before them have written by then, however late the frame comes (rule
      // ends-read-at-start).
      this.write(next.at);
      const batch: Running[] = [];
      this.together = batch;
      try {
        // Starting a group adds the starts of its first members, which start together with it.
        for (let s = this.next(); s !== null && Math.abs(s.at - next.at) <= eps(next.at) && s.stage === next.stage; s = this.next()) {
          this.starts.splice(this.starts.indexOf(s), 1);
          s.run();
        }
      } finally {
        this.together = null;
      }
      this.running.push(...batch);
      this.write(next.at, batch);
    }
    this.write(time);
  }

  private next(): Start | null {
    let best: Start | null = null;
    for (const s of this.starts) {
      if (s.top >= this.upTo) continue;
      if (best === null || s.at < best.at - eps(best.at) || (Math.abs(s.at - best.at) <= eps(best.at) && s.stage < best.stage)) best = s;
    }
    return best;
  }

  /** Writes the moves given, or all that run, as they stand at a time, and drops those that have
   * ended. */
  private write(time: number, moves = this.running): void {
    for (const r of [...moves]) {
      const u = r.duration > 0 ? (time - r.start) / r.duration : 1;
      const p = u >= 1 - 1e-9 ? 1 : Math.max(u, 0);
      this.writeMove(r, p);
      if (p === 1) this.running = this.running.filter((x) => x !== r);
    }
  }

  private schedule(at: number, stage: number, top: number, run: () => void): void {
    if (at !== NEVER) this.starts.push({ at, stage, top, run });
  }

  /** Starts a movement. ended is called once, as soon as its end is known, with that end and the
   * stage after which what follows it starts. */
  private begin(m: Movement | null, at: number, stage: number, top: number, defaults: Defaults, ended: (end: number, stage: number) => void): void {
    if (m === null) {
      ended(at, stage);
    } else if (m.form === "with-lag") {
      this.playRounds(m, at, stage, top, ended, 1, false);
    } else {
      const parts = m.parts as MoveParts;
      const duration = parts.duration ?? defaults.duration ?? 0;
      this.start(m, parts, at, duration, defaults);
      ended(at + duration, stage);
    }
  }

  /** Plays the rounds of a group from the nth on. first is the member that the first round begins
   * with, for the group whose members are the steps, and the step of every member for another. */
  private playRounds(m: Movement, at: number, stage: number, first: number, ended: (end: number, stage: number) => void, n: number, steps: boolean): void {
    const g = m.parts as GroupParts;
    const own = { ...g.defaults, locals: m.locals };
    const from = steps ? first : 0;
    if (steps) this.round = at - (this.spans[from]?.start ?? 0);
    let left = g.members.length - from;
    let [end, last] = [at, stage];
    const roundEnds = () => {
      if (g.rounds !== null && n >= g.rounds) return ended(end, last);
      // A round that lasts 0 seconds is a compile error, and here it would never let go of the page.
      if (end <= at) return ended(end, last);
      this.schedule(end, last + 1, steps ? 0 : first, () => this.playRounds(m, end, last + 1, steps ? 0 : first, ended, n + 1, steps));
    };
    if (left <= 0) return ended(at, stage);
    const play = (k: number, t: number, s: number): void => {
      const top = steps ? k : first;
      if (steps) this.step = k;
      const value = this.member(g.members[k]!, m);
      const follow = (lag: number, lasts: number, after: number) => {
        const rest = steps ? this.rest : 0;
        const then = t + (lasts === NEVER && lag === 0 ? 0 : lag * lasts) + rest;
        this.schedule(then, lag >= 1 ? after + 1 : s, steps ? k + 1 : first, () => play(k + 1, then, lag >= 1 ? after + 1 : s));
      };
      const next = k + 1 < g.members.length ? this.lagOf(this.member(g.members[k + 1]!, m), g) : null;
      if (next !== null && next < 1) {
        // The member after this one may start before the end of this one is known, so it starts by
        // the duration that this one has as its members would evaluate now.
        follow(next, this.lay(value, 0, 0, 0, own, []).end, s);
      }
      this.begin(value, t, s, top, own, (e, after) => {
        end = Math.max(end, e);
        last = Math.max(last, after);
        if (next !== null && next >= 1) follow(next, e - t, after);
        if (--left === 0) roundEnds();
      });
    };
    play(from, at, stage);
  }

  // One move ----------------------------------------------------------------------------------

  /** Reads the ends, the ease and the path of a move that starts now (rule movement-value). */
  private start(m: Movement, parts: MoveParts, at: number, duration: number, defaults: Defaults): void {
    const { rt, into } = this;
    // A move to an attribute of a shape that does not exist writes nothing for its whole duration
    // (rule absent-target). An on-show and an on-hide move only the stand-ins of the shapes for which
    // they are triggered (docs/spec/lifecycle.md, rule show-and-hide).
    const targets = (parts.target ?? []).filter(([id]) => (into !== null ? into.moves(id) : rt.exists(id)));
    if (targets.length === 0) {
      // A wait still takes its time.
      this.together!.push({ targets: [], placed: null, start: at, duration, from: null, to: null, toGiven: false, moves: "jump", ease: null, path: null });
      return;
    }
    // A move to a spread starts at the value of the first container (rule group-target-start).
    const [id, attr] = targets[0]!;
    // The frames are read when the movement starts, as its ends are (rule point-writes).
    const placed = targets.map((target) => this.holdersOf(target).map((h) => ({ h, p: rt.placing(...h) })));
    const first = placed[0]![0]?.p ?? null;
    const here = into ? into.value(id, attr) : first === null ? rt.value(id, attr) : rt.outside(...placed[0]![0]!.h, first);
    if (into) for (const [i, a] of targets) into.starts(i, a);
    else targets.forEach((target) => this.remember(target));
    const given = parts.to ? rt.evaluate(parts.to, m.locals) : null;
    // A stand-in is moved in the coordinates of its shape.
    const to = parts.to ? (into && first !== null ? (rt.inside(id, attr, given, { ...first, turned: false })[0]?.[1] ?? here) : given) : into ? into.rest(id, attr) : here;
    const ease = parts.ease ? rt.evaluate(parts.ease, m.locals) : defaults.ease ? rt.evaluate(defaults.ease, defaults.locals) : null;
    this.together!.push({
      targets,
      placed: placed.some((hs) => hs.some(({ p }) => p !== null)) ? placed : null,
      start: at,
      duration,
      from: here,
      to,
      toGiven: parts.to !== null,
      moves: this.movesAs(id, attr, here),
      ease: ease as FnValue | null,
      path: parts.path ? (rt.evaluate(parts.path, m.locals) as FnValue) : null,
    });
  }

  private writeMove(r: Running, p: number): void {
    if (r.targets.length === 0) return;
    const kindOf = (a: unknown, b: unknown) => (a instanceof Tagged && b instanceof Tagged && a.kind === b.kind ? a.kind : null);
    const bare = (v: unknown) => (v instanceof Tagged ? v.value : v);
    // A movement of duration 0 writes its end once, without its path or its ease.
    const jumping = (a: unknown, b: unknown) =>
      r.duration === 0 || r.moves === "jump" || (kindOf(a, b) === null && (a instanceof Tagged || b instanceof Tagged)) || jumps(bare(a), bare(b));
    const jump = jumping(r.from, r.to);
    const u = r.duration === 0 || r.ease === null ? p : ((r.ease([p], null) as number | null) ?? p);
    const between = (a: unknown, b: unknown): unknown => {
      if (jumping(a, b)) return b;
      const plain = r.path === null ? along(bare(a), bare(b), toReal(u) as number, r.moves) : r.path([bare(a), bare(b), u], null);
      const kind = kindOf(a, b);
      return kind === null || plain === null ? plain : new Tagged(kind, plain);
    };
    const v = between(r.from, r.to);
    for (const [i, [id, attr]] of r.targets.entries()) {
      const kept = guarded(this.rt, this.guards, id, attr, v, this.names);
      if (this.into) this.into.write(id, attr, kept, { to: r.to, between, toGiven: r.toGiven, along: jump ? 1 : (toReal(u) as number), moves: jump ? "jump" : r.moves });
      else if (r.placed === null) this.rt.write(id, attr, kept);
      else for (const { h, p } of r.placed[i]!) this.rt.writeOutside(...h, kept, p);
    }
  }

  private holdersOf([id, attr]: Target): Target[] {
    return this.rt.holders(id, attr).map((h): Target => [h, attr]);
  }

  /** Keeps what a target held before this player first wrote to it. */
  private remember(target: Target): void {
    for (const { part } of this.coordinates(target)) {
      const key = `${part[0]}:${part[1] ?? ""}`;
      if (!this.origins.has(key)) this.origins.set(key, [part, this.rt.value(...part)]);
    }
  }

  private movesAs(id: number, attr: string | null, here: unknown): Moves {
    // pos and shift are not kept apart from their two coordinates: each is a point.
    if (attr === "pos" || attr === "shift") return "point";
    const t = this.rt.typeOf(id, attr);
    return t === undefined ? "number" : this.movesOfType(t, here);
  }

  private movesOfType(t: Type, here: unknown): Moves {
    let core = this.rt.core(t);
    if (typeof core === "object" && "tagged" in core) {
      const member = here instanceof Tagged ? core.tagged.find((m) => this.rt.kindOf(m) === here.kind) : undefined;
      if (member === undefined) return typeof here === "number" ? "number" : "jump";
      core = this.rt.core(member);
    }
    if (core === "real" || core === "int" || core === "ratio") return "number";
    if (core === "point") return "point";
    if (core === "color") return "color";
    if (typeof core === "object" && "list" in core) {
      const item = this.rt.core(core.list);
      if (["real", "int", "ratio", "point", "color"].includes(item as string)) return "list";
    }
    return "jump";
  }

  // States ------------------------------------------------------------------------------------

  /** Sets state j of a play or a stepper (rule step-states). */
  setState(j: number): void {
    this.rt.jump(() => {
      const state = this.stateOf(j);
      for (const [target] of state) this.remember(target);
      for (const [[id, attr], v] of state) this.rt.write(id, attr, v);
    });
  }

  /** Whether each container of state k holds a value that matches its value there. */
  inState(k: number): boolean {
    const rt = this.rt;
    return this.stateOf(k).every(([[id, attr], v]) => {
      const want = rt.fitted(id, attr, v);
      return rt.holders(id, attr).every((h) => same(rt.value(h, attr), want));
    });
  }

  /** The highest step k from 1 whose state the scene is in, or 0 when it is in none. */
  stepNowIn(): number {
    for (let k = this.spans.length; k >= 1; k--) if (this.inState(k)) return k;
    return 0;
  }

  /** Each container of state j and the value that it stores there, in the order in which the moves
   * start. */
  private stateOf(j: number): [Target, unknown][] {
    const laid: Laid[] = [];
    let at = 0;
    this.stepsOf(this.whole()).forEach(({ value, defaults }, top) => {
      if (top >= Math.max(j, 1)) return;
      at = this.lay(value, at, 0, top, defaults, laid).end;
    });
    const order = laid
      .map((l, i) => ({ l, i }))
      .sort((a, b) => a.l.top - b.l.top || a.l.start - b.l.start || a.l.stage - b.l.stage || a.i - b.i)
      .map(({ l }) => l)
      .flatMap((l) => (l.parts.target ?? []).flatMap((target) => this.coordinates(target).map(({ part, axis }) => ({ l, target, part, axis, key: `${part[0]}:${part[1] ?? ""}` }))));
    const out = new Map<string, [Target, unknown]>();
    order.forEach(({ l, target, part, axis, key }, i) => {
      // A move with no to ends where it started, so it fixes no value of its own.
      if (l.parts.to === null) return;
      if (j === 0) {
        if (l.duration !== 0 || out.has(key)) return;
        const later = order.slice(i + 1).some((n) => n.key === key && Math.abs(n.l.start - l.start) <= eps(l.start) && n.l.stage > l.stage);
        if (!later) return;
      }
      const to = guarded(this.rt, this.guards, ...target, this.rt.evaluate(l.parts.to, l.locals), this.names);
      const put = (at: Target, v: unknown) => {
        const k = `${at[0]}:${at[1] ?? ""}`;
        for (const [other, [covered]] of [...out]) if (other === k || this.covers(at, covered)) out.delete(other);
        // The state is written in the order in which the last moves start.
        out.set(k, [at, v]);
      };
      const holders = this.holdersOf(target);
      if (holders.every((h) => this.rt.pointOf(...h) === null)) return put(part, axis !== null && Array.isArray(to) ? to[axis] : to);
      // The frames around the container hold what they held when this movement started: what the
      // movements before it left there, or what was there before the first of them.
      const seen = this.rt.holding(new Map([...this.origins, ...out].map(([k, [, v]]) => [k, v])));
      for (const h of holders) {
        for (const [at, w] of seen.inside(...h, to)) {
          for (const c of this.coordinates(at)) put(c.part, c.axis !== null && Array.isArray(w) ? w[c.axis] : w);
        }
      }
    });
    return [...out.values()];
  }

  /** A target that holds a point as its two coordinates, which are two containers
   * (docs/spec/concurrency.md, rule target-containers), and any other target as it is. axis is the
   * coordinate of the point. */
  private coordinates([id, attr]: Target): { part: Target; axis: 0 | 1 | null }[] {
    const two = (x: string, y: string): { part: Target; axis: 0 | 1 | null }[] => [
      { part: [id, x], axis: 0 },
      { part: [id, y], axis: 1 },
    ];
    if (attr === "pos") return two("x", "y");
    if (attr === "shift") return two("shift-x", "shift-y");
    const isPoint = (a: string | null) => {
      const t = this.rt.typeOf(id, a);
      return t !== undefined && this.rt.core(t) === "point";
    };
    const item = itemOf(attr);
    if (item === null) return isPoint(attr) ? two(`${attr ?? ""}[0]`, `${attr ?? ""}[1]`) : [{ part: [id, attr], axis: null }];
    const [held, keys] = item;
    // The indexes -2 and -1 of a point are its x and its y.
    const k = keys.length === 1 && typeof keys[0] === "number" && isPoint(held) ? (keys[0] + 2) % 2 : null;
    return [{ part: [id, k === null ? attr : `${held ?? ""}[${k}]`], axis: null }];
  }

  /** Whether a write to a whole list replaces what a write to another target wrote: to an item of
   * it, or to the position of the polyline or the polygon whose points it holds. */
  private covers([id, attr]: Target, [other, part]: Target): boolean {
    if (id !== other || itemOf(attr) !== null) return false;
    const item = itemOf(part);
    if (item !== null) return item[0] === attr;
    const kind = this.rt.objects[id]!.kind;
    return attr === "points" && (kind === "polyline" || kind === "polygon") && (part === "x" || part === "y");
  }
}
