import { defineConfig } from "tsdown";

export default defineConfig({
  entry: ["src/index.ts"],
  format: ["esm"],
  dts: true,
  platform: "neutral",
  exports: true,
  plugins: [
    {
      // src/core/instance.ts loads `../locales/<lang>/<ns>.json`, which is right from
      // src/core. Bundled into dist/index.js the same string points at a missing
      // packages/i18n/locales, so the apps' bundler globs no locale files and every
      // string renders as its raw key. Point the bundled import back at src/locales.
      name: "locale-import-from-dist",
      renderChunk(code) {
        if (!code.includes("import(`../locales/")) return null;
        return code.replaceAll("import(`../locales/", "import(`../src/locales/");
      },
    },
  ],
});
