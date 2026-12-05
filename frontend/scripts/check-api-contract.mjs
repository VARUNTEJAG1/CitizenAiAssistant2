// Verifies every endpoint the frontend calls exists on the running backend (reads its OpenAPI schema).
// Usage: API_URL=http://localhost:8000 npm run check:api
import { readFileSync } from "node:fs";

const base = process.env.API_URL || "http://localhost:8000";
const src = readFileSync(new URL("../src/services/api.js", import.meta.url), "utf8");
const openapi = await (await fetch(`${base}/openapi.json`)).json();
const paths = Object.keys(openapi.paths).map((p) => ({ p, re: new RegExp("^" + p.replace(/\{[^}]+\}/g, "[^/]+") + "$"), methods: Object.keys(openapi.paths[p]) }));

let bad = 0, n = 0;
for (const line of src.split("\n")) {
  const m = line.match(/request\(\s*[`"]([^`"]+)[`"]/);
  if (!m) continue;
  const path = m[1].split("?")[0].replace(/\$\{q\([^)]*\)\}/g, "").replace(/\$\{[^}]+\}/g, "x");
  const method = (line.match(/method:\s*"(\w+)"/)?.[1] || "GET").toLowerCase();
  n++;
  const hit = paths.find((x) => x.re.test(path) && x.methods.includes(method));
  if (!hit) { bad++; console.error(`MISSING ${method.toUpperCase()} ${path}`); }
}
console.log(`${n} frontend calls checked, ${bad} missing`);
process.exit(bad ? 1 : 0);
