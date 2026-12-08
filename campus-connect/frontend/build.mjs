// Bundles the app with esbuild and compiles Tailwind CSS. Use --watch while developing.
import { createRequire } from "node:module";
import { mkdirSync, readFileSync, writeFileSync, readdirSync, copyFileSync, watch } from "node:fs";
import { join } from "node:path";
const require = createRequire(import.meta.url);
const esbuild = require("esbuild");
const { compile } = require("tailwindcss");
const watching = process.argv.includes("--watch");

const sources = (dir) => readdirSync(dir, { withFileTypes: true }).flatMap((d) =>
  d.isDirectory() ? sources(join(dir, d.name)) : /\.(tsx?|html)$/.test(d.name) ? [join(dir, d.name)] : []);

async function run() {
  mkdirSync("dist/assets", { recursive: true });
  await esbuild.build({ entryPoints: ["src/main.tsx"], bundle: true, outfile: "dist/assets/app.js", jsx: "automatic",
    minify: !watching, nodePaths: (process.env.NODE_PATH || "").split(":").filter(Boolean), define: { "process.env.NODE_ENV": JSON.stringify(watching ? "development" : "production") }, logLevel: "warning" });
  const compiler = await compile(readFileSync("src/styles.css", "utf8"), {
    loadStylesheet: async (id, base) => {
      const path = require.resolve(id === "tailwindcss" ? "tailwindcss/index.css" : id);
      return { path, base, content: readFileSync(path, "utf8") };
    },
  });
  const candidates = new Set(sources("src").flatMap((f) => readFileSync(f, "utf8").split(/[\s"'`{}<>;]+/)));
  writeFileSync("dist/assets/app.css", compiler.build([...candidates]));
  copyFileSync("index.html", "dist/index.html");
  console.log("built dist/");
}

await run();
if (watching) {
  let timer;
  watch("src", { recursive: true }, () => { clearTimeout(timer); timer = setTimeout(() => run().catch(console.error), 150); });
}
