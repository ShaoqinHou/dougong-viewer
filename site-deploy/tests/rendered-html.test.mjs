import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import test from "node:test";

async function worker() {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  return (await import(workerUrl.href)).default;
}

const env = {
  ASSETS: {
    fetch: async () => new Response("Not found", { status: 404 }),
  },
};
const ctx = { waitUntil() {}, passThroughOnException() {} };

test("site root redirects into the construction lab", async () => {
  const response = await (await worker()).fetch(
    new Request("http://localhost/", { headers: { accept: "text/html" } }),
    env,
    ctx,
  );
  assert.ok([307, 308].includes(response.status));
  assert.equal(new URL(response.headers.get("location"), "http://localhost").pathname, "/viewer/");
});

test("static hosting advertises the custom generator as offline", async () => {
  const response = await (await worker()).fetch(
    new Request("http://localhost/api/health", { headers: { accept: "application/json" } }),
    env,
    ctx,
  );
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {
    ok: false,
    service: "dougong-static-proof",
    static: true,
    reason: "Live custom generation requires the project Python audit service.",
  });
});

test("audited viewer assets are staged", async () => {
  const [index, main] = await Promise.all([
    readFile(new URL("../public/viewer/index.html", import.meta.url), "utf8"),
    readFile(new URL("../public/viewer/src/main.js", import.meta.url), "utf8"),
  ]);
  assert.match(index, /宋式斗栱构造实验室/);
  assert.match(index, /20260720-motion6/);
  assert.match(index, /贴合 Fit/);
  assert.match(index, /#listRows button\[hidden\] \{ display: none; \}/);
  assert.match(main, /eduReturnState = \{ labelsOn, gridOn \}/);
  assert.match(main, /setLabels\(restore\.labelsOn\)/);
  assert.match(index, /property="og:image" content="\/viewer\/og\.png"/);
  await Promise.all([
    access(new URL("../public/og.png", import.meta.url)),
    access(new URL("../public/viewer/og.png", import.meta.url)),
    access(new URL("../public/viewer/data_puzuo4.js", import.meta.url)),
    access(new URL("../public/viewer/data_puzuo8.js", import.meta.url)),
    access(new URL("../public/viewer/src/motion.js", import.meta.url)),
    access(new URL("../public/viewer/vendor/three/three.module.js", import.meta.url)),
    access(new URL("../public/references/REFERENCES.md", import.meta.url)),
    access(new URL("../public/references/render_mesh_audit.json", import.meta.url)),
    access(new URL("../public/docs/COMPONENT_COMPARISON_MATRIX.md", import.meta.url)),
    access(new URL("../public/docs/PHYSICAL_VALIDATION.md", import.meta.url)),
  ]);
});
