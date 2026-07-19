import { cp, mkdir, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const source = fileURLToPath(new URL("../../viewer/", import.meta.url));
const destination = fileURLToPath(new URL("../public/viewer/", import.meta.url));
const rootSocialImage = fileURLToPath(new URL("../public/og.png", import.meta.url));

await rm(destination, { recursive: true, force: true });
await mkdir(destination, { recursive: true });
await cp(source, destination, {
  recursive: true,
  filter: (path) => !/[\\/]test(?:[\\/]|$)/.test(path) && !/package\.json$/.test(path),
});
await cp(fileURLToPath(new URL("../../viewer/og.png", import.meta.url)), rootSocialImage);
