// CHECKED AGAINST DOCS, NOT EXECUTED: syntax follows the eslint-plugin-boundaries v7.4.4 docs
// (flat config, `boundaries/elements` + `boundaries/dependencies`; the `import/resolver` block
// below was checked against the same v7.4.4 docs; via context7 on 2026-12-02). Not yet run in
// any real repo. Older plugin major versions use a different rule API: check the docs for the
// installed version.
//
// Install: `eslint-plugin-boundaries` and `eslint-import-resolver-typescript`. Your ESLint config
// must already parse `.ts` files (a TypeScript parser such as `typescript-eslint`). Merge this
// block into your eslint.config.mjs and adjust the patterns to the repo's real folders.
//
// WHY THE RESOLVER IS NOT OPTIONAL. The plugin does not resolve imports itself: it delegates to
// `settings["import/resolver"]`. Without a TypeScript resolver:
//   - extension-less relative imports (e.g. `../../helpers/format-message`) are classified as an
//     UNKNOWN element, and are reported only if `boundaries/no-unknown-dependencies` is enabled;
//   - tsconfig path-alias imports (e.g. `@/adapters/db`) are silently reclassified as EXTERNAL, so
//     the `dependencies` rule skips them with NO error.
// A config without the resolver can therefore pass lint while real violations exist.
// `boundaries/no-unknown-dependencies` is worth enabling to surface unclassified imports; its
// option shape is not verified here, so it is deliberately not enabled below.
//
// NEGATIVE PROBE (do this before trusting the config): add one forbidden import, for example a
// file in src/<context>/domain importing from src/adapters, run eslint and confirm it FAILS.
// Then remove the probe. A green run alone proves nothing.
//
// Layout assumed: src/<context>/domain, src/<context>/application, src/adapters, src/api.
// `default: "disallow"` applies to local imports; each policy below allows only inward
// dependencies: domain <- application <- adapters <- api.
import boundaries from "eslint-plugin-boundaries";

export default [
  {
    files: ["src/**/*.ts"],
    plugins: { boundaries },
    settings: {
      "import/resolver": {
        typescript: { alwaysTryTypes: true },
      },
      "boundaries/elements": [
        { type: "domain", pattern: "src/*/domain" },
        { type: "application", pattern: "src/*/application" },
        { type: "adapters", pattern: "src/adapters" },
        { type: "api", pattern: "src/api" },
      ],
    },
    rules: {
      "boundaries/dependencies": [
        2,
        {
          default: "disallow",
          policies: [
            {
              from: { element: { type: "domain" } },
              allow: { to: { element: { types: ["domain"] } } },
            },
            {
              from: { element: { type: "application" } },
              allow: { to: { element: { types: ["domain", "application"] } } },
            },
            {
              from: { element: { type: "adapters" } },
              allow: { to: { element: { types: ["domain", "application", "adapters"] } } },
            },
            {
              from: { element: { type: "api" } },
              allow: {
                to: { element: { types: ["domain", "application", "adapters", "api"] } },
              },
            },
          ],
        },
      ],
    },
  },
];
