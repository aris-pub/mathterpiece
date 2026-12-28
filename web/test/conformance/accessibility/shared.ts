// What the conformance tests of docs/spec/accessibility.md share: what a screen reader reads of an
// element, worked out from its attributes.
import type { MtpModel } from "../../../src/elements.ts";
import { runtimeOf } from "../../../src/elements.ts";
import { compile } from "../compile.ts";
import { page, pass } from "../controls/shared.ts";

export { input, key, pass, pointer, press, typeInto, valueOf } from "../controls/shared.ts";
export { markSeen } from "../../../src/elements.ts";

/** A page with one element for each component given, as "mtp-slider s", over the model of a source. */
export function open(source: string, ...elements: string[]): { model: MtpModel; write: (name: string, v: unknown) => void; value: (name: string) => unknown } {
  const body = elements.map((e) => {
    const [tag, name] = e.split(" ");
    return `<${tag} model="m" name="${name}"></${tag}>`;
  });
  const model = page(body.join(""), compile(source));
  const rt = runtimeOf(model)!;
  return {
    model,
    write: (name, v) => {
      rt.write(rt.id(name), null, v);
      pass(0.05);
    },
    value: (name) => rt.value(rt.id(name), null),
  };
}

export function el(selector: string): HTMLElement {
  const found = document.querySelector(selector);
  if (found === null) throw new Error(`the page has no ${selector}`);
  return found as HTMLElement;
}

export const all = (selector: string): HTMLElement[] => [...document.querySelectorAll(selector)] as HTMLElement[];

/** The role of an element: its role attribute, or that of its tag. */
export function role(e: Element): string | null {
  const given = e.getAttribute("role");
  if (given !== null) return given;
  if (e.tagName === "BUTTON") return "button";
  if (e.tagName !== "INPUT") return null;
  const type = (e as HTMLInputElement).type;
  return { checkbox: "checkbox", radio: "radio", text: "textbox", number: "spinbutton" }[type] ?? null;
}

const shownText = (e: Element): string => {
  if (e.getAttribute("aria-hidden") === "true") return "";
  if (e.childNodes.length === 0) return "";
  return [...e.childNodes].map((n) => (n.nodeType === 3 ? n.textContent! : n.nodeType === 1 ? shownText(n as Element) : "")).join("");
};

/** The name that a screen reader reads: the elements that aria-labelledby names, aria-label, the
 * label element around it or for it, or its own text. */
export function nameOf(e: Element): string {
  const by = e.getAttribute("aria-labelledby");
  const clean = (s: string) => s.replace(/\s+/g, " ").trim();
  if (by !== null) return clean(by.split(/\s+/).map((id) => shownText(document.getElementById(id)!)).join(" "));
  const label = e.getAttribute("aria-label");
  if (label !== null) return clean(label);
  const around = (e as HTMLInputElement).labels?.[0] ?? e.closest("label");
  return clean(shownText(around ?? e));
}

/** Whether an element, or one around it, is hidden from a screen reader. */
export const hidden = (e: Element): boolean => e.closest("[aria-hidden=true]") !== null;

/** Whether an element is turned off, as a screen reader reads it. */
export const isOff = (e: Element): boolean => (e as HTMLButtonElement).disabled === true || e.getAttribute("aria-disabled") === "true";

/** Whether the Tab key reaches an element. */
export function tabbable(e: Element): boolean {
  if ((e as HTMLButtonElement).disabled || hidden(e) || e.closest("[hidden]")) return false;
  return (e as HTMLElement).tabIndex >= 0;
}

/** The parts of a control that the runtime marks as inputs, by their names. */
export function inputs(control: string): Map<string, HTMLElement> {
  return new Map(all(`${control} [data-mtp-input]`).map((e) => [e.dataset.mtpInput!, e]));
}
