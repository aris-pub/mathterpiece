// The page of mtp build fits a phone: nothing in it is wider than the window, and no text stands in a
// column a few letters wide.
import { expect, it } from "vitest";
import { page } from "vitest/browser";
import type { Doc } from "../../src/doc.ts";
import { type MtpModel, define } from "../../src/elements.ts";
import { inventory } from "../../src/inventory.ts";
import { source } from "../helpers.ts";

define();

it.each(["inventory", "every-control"])("the inventory of %s fits a window of 390 pixels", async (name) => {
  await page.viewport(390, 800);
  document.body.innerHTML = `<mtp-model id="m"></mtp-model><div id="inv"></div>`;
  const text = source(name);
  (document.getElementById("m") as MtpModel).doc = JSON.parse(text) as Doc;
  const root = document.getElementById("inv")!;
  inventory(root, text, { model: "m", id: name, file: `${name}.mtpc` });
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  expect(document.documentElement.scrollWidth).toBeLessThanOrEqual(390);
  for (const e of root.querySelectorAll(".mtp-inv-entry, .mtp-inv-live, .mtp-inv-fonts")) expect(e.getBoundingClientRect().right).toBeLessThanOrEqual(390);
  for (const c of root.querySelectorAll(".mtp-inv-fonts td code")) expect(c.getBoundingClientRect().height).toBeLessThan(40);
});
