#!/usr/bin/env node
// Verifies that archived elections are unchanged.
//
// Every election in elections/registry.json with an `archive_manifest` lists,
// in that manifest, the files that make up its published forecast, results and
// review, with the SHA-256 of each. This check fails if any listed file is
// changed or deleted, or if a new tracked file appears inside a frozen path.
//
//   node scripts/check-archives.mjs            check every archive (CI)
//   node scripts/check-archives.mjs --write ID rewrite one manifest's hashes
//
// Rewriting a manifest is a deliberate act: it should come with a new review
// version and a note in the PR saying why the archive changed.
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve(new URL("..", import.meta.url).pathname);
const registry = JSON.parse(readFileSync(resolve(root, "elections/registry.json"), "utf8"));

function trackedFiles() {
  const out = execFileSync("git", ["ls-files", "-z"], { cwd: root, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  return out.split("\0").filter(Boolean);
}

function matches(path, patterns) {
  return patterns.some((pattern) => {
    if (pattern.endsWith("/")) return path.startsWith(pattern);
    if (pattern.startsWith("re:")) return new RegExp(pattern.slice(3)).test(path);
    return path === pattern;
  });
}

function sha256(path) {
  return createHash("sha256").update(readFileSync(resolve(root, path))).digest("hex");
}

function frozenSet(manifest, files) {
  return files.filter((path) => matches(path, manifest.include) && !matches(path, manifest.exclude ?? [])).sort();
}

const args = process.argv.slice(2);
const writeIndex = args.indexOf("--write");
const writeId = writeIndex >= 0 ? args[writeIndex + 1] : null;
const archived = registry.elections.filter((election) => election.archive_manifest);
const files = trackedFiles();
let failures = 0;

for (const election of archived) {
  const manifestPath = resolve(root, election.archive_manifest);
  if (!existsSync(manifestPath)) {
    console.error(`${election.id}: manifest ${election.archive_manifest} is missing`);
    failures += 1;
    continue;
  }
  const manifest = JSON.parse(readFileSync(manifestPath, "utf8"));
  const current = frozenSet(manifest, files);

  if (writeId === election.id) {
    manifest.files = Object.fromEntries(current.map((path) => [path, sha256(path)]));
    writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`);
    console.log(`${election.id}: wrote ${current.length} file hashes to ${election.archive_manifest}`);
    continue;
  }

  const versions = manifest.versions ?? [];
  const versionProblems = versions.filter((v) => !v.name || !/^[0-9a-f]{40}$/.test(v.commit ?? ""));
  if (versionProblems.length) {
    failures += versionProblems.length;
    console.error(`${election.id}: every named version needs a name and a full 40-character commit SHA`);
  }

  const listed = Object.keys(manifest.files ?? {});
  const problems = [];
  for (const path of listed) {
    if (!existsSync(resolve(root, path))) problems.push(`deleted  ${path}`);
    else if (sha256(path) !== manifest.files[path]) problems.push(`changed  ${path}`);
  }
  const listedSet = new Set(listed);
  for (const path of current) if (!listedSet.has(path)) problems.push(`added    ${path}`);

  if (problems.length) {
    failures += problems.length;
    console.error(`${election.id}: archive is frozen, but ${problems.length} file(s) differ from ${election.archive_manifest}:`);
    for (const line of problems) console.error(`  ${line}`);
  } else {
    console.log(`${election.id}: ${listed.length} archived files unchanged; versions: ${versions.map((v) => `${v.name}@${v.commit.slice(0, 7)}`).join(", ") || "none"}`);
  }
}

if (failures) {
  console.error("\nArchived elections must not change. Put new work in a new review version or a new election folder.");
  process.exit(1);
}
