import { copyFile, mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(fileURLToPath(new URL("..", import.meta.url)));

const assets = [
  ["node_modules/htmx.org/dist/htmx.min.js", "app/web/static/vendor/htmx.min.js"],
  ["node_modules/alpinejs/dist/cdn.min.js", "app/web/static/vendor/alpine.min.js"],
  ["node_modules/lucide/dist/umd/lucide.min.js", "app/web/static/vendor/lucide.min.js"],
];

// Self-hosted brand font (Manrope latin weights used by the UI).
for (const weight of [400, 500, 600, 700, 800]) {
  assets.push([
    `node_modules/@fontsource/manrope/files/manrope-latin-${weight}-normal.woff2`,
    `app/web/static/fonts/manrope-latin-${weight}-normal.woff2`,
  ]);
}

for (const [source, destination] of assets) {
  const from = resolve(root, source);
  const to = resolve(root, destination);
  await mkdir(dirname(to), { recursive: true });
  await copyFile(from, to);
  console.log(`vendor: ${source} -> ${destination}`);
}
