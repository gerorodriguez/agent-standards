// CHECKED AGAINST DOCS, NOT EXECUTED: syntax follows the eslint-plugin-boundaries v7.4.4 docs
// (flat config, `boundaries/elements` + `boundaries/dependencies`; via context7 on 2026-12-02).
// Not yet run in any real repo. Install `eslint-plugin-boundaries`, merge this block into your
// eslint.config.mjs, and adjust the patterns to the repo's real folders. Older plugin major
// versions use a different rule API: check the docs for the installed version.
//
// Layout assumed: src/<context>/domain, src/<context>/application, src/adapters, src/api.
// For TypeScript path aliases, also configure the plugin's import resolver (see its
// TypeScript guide) so imports resolve to the files they point at.
//
// `default: "disallow"` applies to local imports; each policy below allows only inward
// dependencies: domain <- application <- adapters <- api.
import boundaries from "eslint-plugin-boundaries";

export default [
  {
    files: ["src/**/*.ts"],
    plugins: { boundaries },
    settings: {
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
