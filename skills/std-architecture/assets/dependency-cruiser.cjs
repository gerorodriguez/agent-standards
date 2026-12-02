// CHECKED AGAINST DOCS, NOT EXECUTED: rule syntax (`forbidden`, `from.path`, `to.path`,
// `to.dependencyTypes`, `severity`) follows the dependency-cruiser v18 docs (via context7 on
// 2026-12-02). Not yet run in any real repo.
//
// Save as .dependency-cruiser.cjs at the package root, add `dependency-cruiser` as a dev
// dependency, and run: npx dependency-cruiser src
// (add it to a `lint:deps` script so the Stop hook and CI can run it).
//
// Layout assumed: src/<context>/domain, src/<context>/application, src/adapters, src/api.
// Paths are regular expressions matched against the file path from the package root.
module.exports = {
  forbidden: [
    {
      name: "domain-no-outward-imports",
      comment: "Domain must not import application, adapters or api.",
      severity: "error",
      from: { path: "^src/[^/]+/domain/" },
      to: { path: "^src/[^/]+/application/|^src/adapters/|^src/api/" },
    },
    {
      name: "application-no-adapters-or-api",
      comment: "Application depends on ports, never on adapters or api.",
      severity: "error",
      from: { path: "^src/[^/]+/application/" },
      to: { path: "^src/adapters/|^src/api/" },
    },
    {
      name: "adapters-no-api",
      comment: "Adapters must not import the api layer.",
      severity: "error",
      from: { path: "^src/adapters/" },
      to: { path: "^src/api/" },
    },
    {
      name: "domain-no-npm-packages",
      comment: "Domain imports no framework or IO package. Loosen per package only with the user's approval.",
      severity: "error",
      from: { path: "^src/[^/]+/domain/" },
      to: { dependencyTypes: ["npm"] },
    },
  ],
};
