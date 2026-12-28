// Starts live-worker.ts with the page's own build settings, and with the document of happy-dom.
import { Window } from "happy-dom";
import { createServer } from "vite";

const window = new Window({ url: "http://localhost/" });
for (const key of Object.getOwnPropertyNames(window)) {
  if (key in globalThis && !/^(Event|CustomEvent|EventTarget|navigator)$/.test(key)) continue;
  Object.defineProperty(globalThis, key, { value: window[key], configurable: true, writable: true });
}
globalThis.window = window;
globalThis.document = window.document;
for (const name of ["getComputedStyle", "requestAnimationFrame", "matchMedia"]) globalThis[name] = window[name].bind(window);

const server = await createServer({
  root: new URL("..", import.meta.url).pathname,
  server: { middlewareMode: true, hmr: false, watch: null, ws: false },
  appType: "custom",
  logLevel: "error",
  optimizeDeps: { noDiscovery: true, include: [] },
});
await server.ssrLoadModule("/test/live-worker.ts");
await server.close();
process.exit(0);
