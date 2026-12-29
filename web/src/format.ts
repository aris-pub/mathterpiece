import { Complex } from "./builtins.ts";
import { type Exact, Ratio, isBig, parts, toReal } from "./exact.ts";

// Shows values the way Python does: str() of a float, and the format mini-language of
// f-strings, except that a format rounds halves away from zero on the shortest decimal form, as
// the compiler does (reference.md, "Rounding").

export type Kind = "int" | "ratio" | "real" | "complex" | "str" | "bool" | string;

/** Python's str() of a float: the shortest digits that read back the same. */
export function pyStr(x: number): string {
  if (Number.isNaN(x)) return "nan";
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  const sign = x < 0 ? "-" : "";
  const [mantissa, expText] = Math.abs(x).toExponential().split("e");
  const digits = (mantissa ?? "").replace(".", "");
  const exp = Number(expText);
  if (exp < -4 || exp >= 16) {
    const rest = digits.slice(1);
    const head = rest ? `${digits[0]}.${rest}` : `${digits[0]}`;
    return `${sign}${head}e${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
  }
  return sign + withPoint(digits, exp + 1, true);
}

// Digits with the decimal point after `point` of them (point may be negative or past the end).
function withPoint(digits: string, point: number, keepZero: boolean): string {
  let whole: string;
  let frac: string;
  if (point <= 0) {
    whole = "0";
    frac = "0".repeat(-point) + digits;
  } else if (point >= digits.length) {
    whole = digits + "0".repeat(point - digits.length);
    frac = "";
  } else {
    whole = digits.slice(0, point);
    frac = digits.slice(point);
  }
  frac = frac.replace(/0+$/, "");
  if (!frac) return keepZero ? `${whole}.0` : whole;
  return `${whole}.${frac}`;
}

/** The size of a number, without its sign, as a fraction. A real stands for its shortest decimal, by
 * which it is rounded, and not for its exact binary value (docs/spec/evaluation.md, rule rounding). */
type Size = readonly [bigint, bigint];

const ten = (k: number): bigint => 10n ** BigInt(k);

function sizeOf(x: number): Size {
  const [mantissa = "0", exp] = Math.abs(x).toExponential().split("e");
  const digits = mantissa.replace(".", "");
  const point = digits.length - 1 - Number(exp);
  return point >= 0 ? [BigInt(digits), ten(point)] : [BigInt(digits) * ten(-point), 1n];
}

/** The nearest whole number to s times 10^k, halves up. */
function rounded([n, d]: Size, k: number): bigint {
  const [a, b] = k >= 0 ? [n * ten(k), d] : [n, d * ten(-k)];
  return (2n * a + b) / (2n * b);
}

// A size in fixed notation with `decimals` digits after the point.
function fixed(s: Size, decimals: number): string {
  const digits = String(rounded(s, decimals)).padStart(decimals + 1, "0");
  const whole = digits.length - decimals;
  return decimals > 0 ? `${digits.slice(0, whole)}.${digits.slice(whole)}` : digits;
}

// The first `count` digits of a size once rounded to them, and the power of 10 of the first.
function digitsOf(s: Size, count: number): [string, number] {
  if (s[0] === 0n) return ["0".repeat(count), 0];
  let exp = String(s[0]).length - String(s[1]).length;
  const below = exp >= 0 ? s[0] < s[1] * ten(exp) : s[0] * ten(-exp) < s[1];
  if (below) exp -= 1;
  const digits = String(rounded(s, count - 1 - exp));
  // Rounding up may add a digit, as 9.995 becomes 10.00.
  return digits.length > count ? [digits.slice(0, count), exp + 1] : [digits, exp];
}

// A size in scientific notation with `decimals` digits after the point.
function scientific(s: Size, decimals: number, upper: boolean): string {
  const [digits, exp] = digitsOf(s, decimals + 1);
  const head = decimals > 0 ? `${digits[0]}.${digits.slice(1)}` : digits;
  return `${head}${upper ? "E" : "e"}${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
}

// Python's 'g': fixed or scientific depending on the exponent, trailing zeros removed (kept,
// with the point, under '#'). With no type and a precision (atLeastOne), Python switches to
// scientific one exponent sooner and keeps one digit after the point in fixed notation.
function general(
  s: Size,
  precision: number,
  upper: boolean,
  alternate: boolean,
  atLeastOne: boolean,
): string {
  const p = precision === 0 ? 1 : precision;
  const sci = scientific(s, p - 1, upper);
  const exp = Number(sci.slice(sci.search(/[eE]/) + 1));
  const limit = atLeastOne ? p - 1 : p;
  let out: string;
  if (exp >= -4 && exp < limit) {
    out = fixed(s, p - 1 - exp);
    if (!alternate && out.includes(".")) out = out.replace(/0+$/, "").replace(/\.$/, "");
    if (alternate && !out.includes(".")) out += ".";
    if (atLeastOne && !out.includes(".")) out += ".0";
    else if (atLeastOne && out.endsWith(".")) out += "0";
  } else {
    const [m, rest] = sci.split(/[eE]/);
    let mant = m ?? "";
    if (!alternate && mant.includes(".")) mant = mant.replace(/0+$/, "").replace(/\.$/, "");
    if (alternate && !mant.includes(".")) mant += ".";
    out = `${mant}${upper ? "E" : "e"}${rest}`;
  }
  return out;
}

const SPEC =
  /^(?:(?<fill>[\s\S])?(?<align>[<>=^]))?(?<sign>[-+ ])?(?<z>z)?(?<alt>#)?(?<zero>0)?(?<width>\d+)?(?<group>[,_])?(?:\.(?<precision>\d+))?(?<type>[bcdeEfFgGnosxX%])?$/;

/** The digits before the point in groups. The 0s that pad a number are grouped too, as many as fill the
 * width beside the others characters of the text. */
function grouped(whole: string, sep: string, size: number, zeros: boolean, width: number): string {
  for (;;) {
    let out = "";
    for (let i = 0; i < whole.length; i++) {
      if (i > 0 && (whole.length - i) % size === 0) out += sep;
      out += whole[i];
    }
    if (!zeros || out.length >= width) return out;
    whole = `0${whole}`;
  }
}

/** The parts of a format spec. */
interface Spec {
  fill: string;
  align: string;
  sign: string;
  z: boolean;
  alt: boolean;
  /** Whether the 0s that pad a number stand among its digits. */
  zeros: boolean;
  width: number;
  group: string;
  precision: number | undefined;
  type: string;
}

function read(spec: string): Spec {
  const g = SPEC.exec(spec)?.groups;
  if (!g) throw new Error(`invalid format spec ${JSON.stringify(spec)}`);
  // A 0 before the width is the fill, and with no alignment a number is padded after its sign.
  const fill = g.fill ?? (g.zero ? "0" : " ");
  return {
    fill,
    align: g.align ?? "",
    sign: g.sign ?? "",
    z: Boolean(g.z),
    alt: Boolean(g.alt),
    zeros: fill === "0" && (g.align ? g.align === "=" : Boolean(g.zero)),
    width: g.width ? Number(g.width) : 0,
    group: g.group ?? "",
    precision: g.precision !== undefined ? Number(g.precision) : undefined,
    type: g.type ?? "",
  };
}

/** The types of a format spec that show an int with every digit. */
const INTS = "bcdoxXn";

/** The sign of a real or a ratio, and its digits. plus is the sign of a number that is not below 0. With
 * point, a number with a precision and no type keeps a digit after the point. text is the number with
 * neither. */
function digits(s: Size, negative: boolean, f: Spec, plus: string, point: boolean, text: string): [string, string] {
  const places = f.precision ?? 6;
  const upper = f.type === "E" || f.type === "G";
  let body: string;
  if (f.type === "f" || f.type === "F") body = fixed(s, places);
  else if (f.type === "%") body = `${fixed([s[0] * 100n, s[1]], places)}%`;
  else if (f.type === "e" || f.type === "E") body = scientific(s, places, upper);
  else if (f.type === "" && f.precision === undefined) body = text;
  else body = general(s, places, upper, f.alt, f.type === "" && point);
  if (f.alt && !body.includes(".") && "fFeE%".includes(f.type) && f.type) body = body.replace(/^\d+/, "$&.");
  // z: a number that rounds to zero is shown without its minus sign.
  const zero = f.z && !/[1-9]/.test(body.replace(/[eE][+-]?\d+$/, ""));
  const sign = negative && !zero ? "-" : plus === "-" ? "" : plus;
  if (f.group) {
    const whole = /^\d+/.exec(body)![0];
    const rest = body.slice(whole.length);
    body = grouped(whole, f.group, 3, f.zeros, f.width - sign.length - rest.length) + rest;
  }
  return [sign, body];
}

/** Python's format(value, spec), for a value of the given mtp type. */
export function format(value: unknown, spec: string, kind: Kind): string {
  const f = read(spec);
  if (kind === "str" || typeof value === "string") {
    if ((f.type && f.type !== "s") || f.sign || f.align === "=" || f.alt || f.group) {
      throw new Error(`format spec ${JSON.stringify(spec)} is not for text`);
    }
    // Python counts characters, and a JavaScript string counts some of them as two.
    const text = [...String(value)].slice(0, f.precision).join("");
    return pad(text, "", f.width, f.fill, f.align || "<");
  }
  if (value instanceof Complex) {
    // Its two parts, each as a real, and j. With no type, a real part of 0 is left out, and two parts are
    // in parentheses, as Python's str writes them.
    const alone = f.type === "" && value.re === 0;
    const part = (x: number, plus: string) => digits(sizeOf(x), x < 0, f, plus, false, pyStr(Math.abs(x)).replace(/\.0$/, "")).join("");
    const text = `${alone ? "" : part(value.re, f.sign)}${part(value.im, alone ? f.sign : "+")}j`;
    return pad(f.type === "" && !alone ? `(${text})` : text, "", f.width, f.fill, f.align || ">");
  }
  if (typeof value !== "number" && !isBig(value)) throw new Error(`cannot format ${String(value)}`);
  const negative = value instanceof Ratio ? value.num < 0n : value < 0 || Object.is(value, -0);
  const align = f.align || (f.zeros ? "=" : ">");
  // A ratio that is whole is shown as an int where no precision and no type of a real is given.
  const whole = kind === "int" || (kind === "ratio" && f.precision === undefined && !(value instanceof Ratio) && Number.isInteger(toReal(value)));
  if (whole && (f.type === "" || INTS.includes(f.type))) {
    if (f.precision !== undefined) throw new Error("an int cannot take a precision");
    const n = typeof value === "bigint" ? value : BigInt(Math.round(Number(value)));
    const base = { b: 2, o: 8, x: 16, X: 16 }[f.type as "b"] ?? 10;
    let body = (n < 0n ? -n : n).toString(base);
    if (f.type === "X") body = body.toUpperCase();
    if (f.type === "c") body = String.fromCodePoint(Number(n));
    const prefix = f.alt && base !== 10 ? ({ 2: "0b", 8: "0o", 16: f.type === "X" ? "0X" : "0x" }[base] ?? "") : "";
    const sign = (negative ? "-" : f.sign === "-" ? "" : f.sign) + prefix;
    if (f.group) body = grouped(body, f.group, base === 10 ? 3 : 4, f.zeros, f.width - sign.length);
    return pad(body, sign, f.width, f.fill, align);
  }
  if (f.type !== "" && "bcdoxX".includes(f.type)) throw new Error(`format spec ${JSON.stringify(spec)} needs an int`);
  // An int or a ratio has an exact value where a type is given. With no type, a ratio is shown as a real.
  const exact = kind === "int" || (kind === "ratio" && f.type !== "" && f.type !== "n");
  const x = toReal(value) as number;
  const [n, d] = exact ? parts(value as Exact) : sizeOf(x);
  const [sign, body] = digits([n < 0n ? -n : n, d], negative, f, f.sign, true, pyStr(Math.abs(x)));
  return pad(body, sign, f.width, f.fill, align);
}

function pad(body: string, sign: string, width: number, fill: string, align: string): string {
  const length = sign.length + [...body].length;
  const room = Math.max(width - length, 0);
  if (align === "=") return sign + fill.repeat(room) + body;
  if (align === "<") return sign + body + fill.repeat(room);
  if (align === "^") {
    const left = Math.floor(room / 2);
    return fill.repeat(left) + sign + body + fill.repeat(room - left);
  }
  return fill.repeat(room) + sign + body;
}
