import { cp, mkdir, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

const source = fileURLToPath(new URL("../../viewer/", import.meta.url));
const destination = fileURLToPath(new URL("../public/viewer/", import.meta.url));
const rootSocialImage = fileURLToPath(new URL("../public/og.png", import.meta.url));
const referenceSource = fileURLToPath(new URL("../../references/", import.meta.url));
const referenceDestination = fileURLToPath(new URL("../public/references/", import.meta.url));
const docsSource = fileURLToPath(new URL("../../docs/", import.meta.url));
const docsDestination = fileURLToPath(new URL("../public/docs/", import.meta.url));

await rm(destination, { recursive: true, force: true });
await mkdir(destination, { recursive: true });
await cp(source, destination, {
  recursive: true,
  filter: (path) => !/[\\/]test(?:[\\/]|$)/.test(path) && !/package\.json$/.test(path),
});
await cp(fileURLToPath(new URL("../../viewer/og.png", import.meta.url)), rootSocialImage);

// The viewer links evidence beside every claim. Ship those ledgers with the
// site so “About”, per-part sources, the competitor audit, and the independent
// render report never lead to a deployment-only 404.
await rm(referenceDestination, { recursive: true, force: true });
await cp(referenceSource, referenceDestination, { recursive: true });
await rm(docsDestination, { recursive: true, force: true });
await mkdir(docsDestination, { recursive: true });
for (const name of [
  "COMPETITOR_AUDIT.md",
  "COMPONENT_COMPARISON_MATRIX.md",
  "EDU_REVIEW.md",
  "PHYSICAL_VALIDATION.md",
  "VIEWER.md",
]) {
  await cp(resolve(docsSource, name), resolve(docsDestination, name));
}
