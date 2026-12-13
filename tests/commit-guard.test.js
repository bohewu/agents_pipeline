"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const crypto = require("node:crypto");
const { spawnSync } = require("node:child_process");
const { runCli } = require("../tools/commit-guard");
const { detect, detectorContext } = require("../tools/commit-guard/detectors");
const { LIMITS } = require("../tools/commit-guard/common");
const { hooksFor } = require("../tools/commit-guard/hooks");

const ENTRY = path.resolve(__dirname, "../tools/commit-guard.js");
const { Gitleaks } = require("../tools/commit-guard/gitleaks");
const SECRET_A = ["Synthetic", "Only", "A93!"].join("-");
const SECRET_B = ["Synthetic", "Only", "B47!"].join("-");
const credential = value => `${"pass" + "word"} = ${JSON.stringify(value)}\n`;
const ZERO = "0".repeat(40);

function fixture(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "commit-guard-test-"));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const cwd = path.join(directory, "repository");
  fs.mkdirSync(cwd);
  const emptyHooks = path.join(directory, "empty-hooks");
  fs.mkdirSync(emptyHooks);
  function git(args, accepted = [0], hooks = false) {
    const options = ["-c", "user.name=Guard Fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"];
    if (!hooks) options.push("-c", `core.hooksPath=${emptyHooks}`);
    const r = spawnSync("git", [...options, ...args], { cwd, encoding: "utf8", timeout: 15000 });
    assert.equal(r.error, undefined);
    assert.ok(accepted.includes(r.status), `Git fixture operation failed: ${args[0]} (${r.status})`);
    return r.stdout.trim();
  }
  git(["-c", "init.templateDir=", "init", "-q", "--initial-branch=main"]);
  const write = (name, content) => {
    fs.mkdirSync(path.dirname(path.join(cwd, name)), { recursive: true });
    fs.writeFileSync(path.join(cwd, name), content);
  };
  const stage = (...names) => git(["add", "--", ...names]);
  const commit = () => { git(["commit", "-qm", "fixture"]); return git(["rev-parse", "HEAD"]); };
  const clean = () => { write("readme.md", "fixture\n"); stage("readme.md"); return commit(); };
  const cli = (args, input = "") => {
    let output = "";
    const exit = runCli([...args, "--format", "json"], { cwd, stdin: input, stdout: { write(value) { output += value; } } });
    return { exit, result: JSON.parse(output), output };
  };
  const scan = (profile = "strict", extra = []) => cli(["check", "--staged", "--profile", profile, ...extra]);
  return { cwd, directory, git, write, stage, commit, clean, cli, scan };
}
function assertRedacted(report, values = [SECRET_A, SECRET_B]) {
  for (const value of values) assert.equal(report.output.includes(value), false);
  assert.equal(report.output.includes('"identity"'), false);
  assert.equal(report.output.includes('"match"'), false);
}
function rules(report) { return report.result.findings.map(f => f.rule); }

// All commits and installed hooks in this suite belong to disposable fixtures.
test("unborn repository and non-ASCII staged filename are supported", t => {
  const f = fixture(t);
  f.write("文件 with space.txt", "ordinary text\n"); f.stage("文件 with space.txt");
  const before = f.git(["write-tree"]);
  const r = f.scan();
  assert.equal(r.exit, 0); assert.equal(r.result.checked_files, 1);
  assert.equal(f.git(["write-tree"]), before);
  assert.equal(r.result.tree_oid, before);
});
test("default audit reports a credential without claiming a clean scan", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A)); f.stage("config.txt");
  const r = f.cli(["check", "--staged"]);
  assert.equal(r.exit, 0); assert.equal(r.result.status, "warn");
  assert.deepEqual(r.result.policy_sources, ["default-audit"]);
  assert.ok(rules(r).includes("SEC_CREDENTIAL_LITERAL")); assertRedacted(r);
});
test("strict blocks a new credential and does not expose its value", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A)); f.stage("config.txt");
  const r = f.scan(); assert.equal(r.exit, 1); assertRedacted(r);
});
test("scanner uses index rather than unstaged working-tree repairs", t => {
  const f = fixture(t); f.clean();
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt");
  f.write("config.txt", "clean working copy\n");
  const before = f.git(["write-tree"]); const h = f.git(["rev-parse", "HEAD"]);
  assert.equal(f.scan().exit, 1);
  assert.equal(f.git(["write-tree"]), before); assert.equal(f.git(["rev-parse", "HEAD"]), h);
});
test("unstaged secrets do not interfere with a clean staged change", t => {
  const f = fixture(t); f.clean();
  f.write("config.txt", "clean\n"); f.stage("config.txt"); f.write("config.txt", credential(SECRET_A));
  assert.equal(f.scan().exit, 0);
});
test("legacy accepts unchanged credentials after CRLF and line shifts", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A).replace(/\n/g, "\r\n")); f.stage("config.txt"); f.commit();
  f.write("config.txt", "# unrelated\n" + credential(SECRET_A) + "setting=2\n"); f.stage("config.txt");
  const r = f.scan("legacy-ratchet");
  assert.equal(r.exit, 0); assert.ok(r.result.findings.some(v => v.action === "allow-existing"));
  assert.equal(f.scan("strict").exit, 1); assertRedacted(r);
});
test("legacy rejects replacement, duplication, and cross-file propagation", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); f.commit();
  f.write("config.txt", credential(SECRET_B)); f.stage("config.txt"); assert.equal(f.scan("legacy-ratchet").exit, 1);
  f.write("config.txt", credential(SECRET_A).repeat(2)); f.stage("config.txt"); assert.equal(f.scan("legacy-ratchet").exit, 1);
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt");
  f.write("copy.txt", credential(SECRET_A)); f.stage("copy.txt"); assert.equal(f.scan("legacy-ratchet").exit, 1);
});
test("legacy removals and file deletions pass", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); f.commit();
  f.write("config.txt", "readFromEnvironment()\n"); f.stage("config.txt"); assert.equal(f.scan("legacy-ratchet").exit, 0);
  fs.unlinkSync(path.join(f.cwd, "config.txt")); f.stage("config.txt"); assert.equal(f.scan().exit, 0);
});
test("renames of secret-bearing files are conservatively treated as new occurrences", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); f.commit();
  f.git(["mv", "config.txt", "renamed.txt"]); assert.equal(f.scan("legacy-ratchet").exit, 1);
});
test(".NET connection strings, URL passwords, and unquoted environment secrets are found", t => {
  const f = fixture(t);
  f.write("settings.xml", `<add connectionString="Server=localhost;Database=db;User Id=sa;Pwd=${SECRET_A};"/>\n`);
  f.write("url.txt", "postgresql://service:" + SECRET_B + "@localhost/db\n");
  f.write("env.txt", "SERVICE_TOKEN=" + SECRET_A + "\n");
  f.stage("settings.xml", "url.txt", "env.txt"); const r = f.scan();
  for (const rule of ["SEC_CONNECTION_PASSWORD", "SEC_URL_PASSWORD", "SEC_ENV_LITERAL"]) assert.ok(rules(r).includes(rule), rule);
  assertRedacted(r);
});
test("only exact placeholders are ignored, not a whole example or test file", t => {
  const f = fixture(t); f.write("tests/example.txt", credential("example")); f.stage("tests/example.txt"); assert.equal(f.scan().exit, 0);
  f.write("tests/example.txt", credential("example-" + SECRET_A)); f.stage("tests/example.txt"); assert.equal(f.scan().exit, 1);
});
test("known-format synthetic tokens and private-key blocks are blocked", t => {
  const f = fixture(t);
  const token = ["gh", "p_", "a".repeat(36)].join("");
  const pem = ["-----BEGIN ", "PRIVATE KEY-----\n", "synthetic-not-a-key\n", "-----END PRIVATE KEY-----"].join("");
  f.write("tokens.txt", token + "\n" + pem); f.stage("tokens.txt"); const r = f.scan();
  assert.ok(rules(r).includes("SEC_KNOWN_TOKEN")); assert.ok(rules(r).includes("SEC_PRIVATE_KEY"));
  assertRedacted(r, [token, pem]);
});
test("finding output redacts a recognized token embedded in the filename", t => {
  const f = fixture(t); const token = ["gh", "p_", "b".repeat(36)].join("");
  const name = `${token}.txt`; f.write(name, token + "\n"); f.stage(name);
  const r = f.scan(); assert.equal(r.exit, 1); assert.equal(r.output.includes(token), false);
  assert.ok(r.result.findings.every(finding => !finding.file.includes(token)));
  let text = ""; assert.equal(runCli(["check", "--staged", "--profile", "strict"], { cwd: f.cwd, stdout: { write(value) { text += value; } } }), 1);
  assert.equal(text.includes(token), false);
});
test("finding output redacts cross-file values discovered after a filename finding", t => {
  const f = fixture(t); const name = `A-${SECRET_A}.log`;
  f.write(name, "ordinary log\n");
  f.write("ordinary.log", "ordinary log\n");
  f.write("z-config.txt", credential(SECRET_A));
  f.stage(name, "ordinary.log", "z-config.txt");
  const r = f.scan();
  assert.equal(r.exit, 1); assertRedacted(r, [SECRET_A]);
  assert.ok(r.result.findings.some(finding => finding.file === "A-[REDACTED].log"));
  assert.ok(r.result.findings.some(finding => finding.file === "ordinary.log"));
  let text = ""; assert.equal(runCli(["check", "--staged", "--profile", "strict"], { cwd: f.cwd, stdout: { write(value) { text += value; } } }), 1);
  assert.equal(text.includes(SECRET_A), false); assert.equal(text.includes("ordinary.log"), true);
});
test("personal paths across Windows, escaped JSON, POSIX, WSL and file URIs are blocked", () => {
  const user = ["fixture", "person"].join("-");
  const paths = [
    ["C:", "Users", user, "repo"].join("\\"),
    ["C:", "Users", user, "repo"].join("\\\\"),
    ["C:", "Users", user, "repo"].join("/"), ["", "home", user, "repo"].join("/"), ["", "Users", user, "repo"].join("/"),
    ["", "mnt", "c", "Users", user, "repo"].join("/"), "file://" + ["", "C:", "Users", user, "repo"].join("/"), "file://" + ["", "home", user, "repo"].join("/")
  ];
  for (const value of paths) {
    const r = detect("doc.txt", { mode: "100644", type: "blob" }, Buffer.from(value), detectorContext("/opt/fixture-root", null));
    assert.ok(r.some(v => v.rule === "PATH_PERSONAL"), "personal-path variant must be detected");
  }
});
test("current workspace root is detected while ordinary deployment paths are not blocked", t => {
  const f = fixture(t); const root = f.git(["rev-parse", "--show-toplevel"]);
  f.write("note.md", `location=${root}/build\n`); f.stage("note.md");
  assert.ok(rules(f.scan()).includes("PATH_CURRENT_MACHINE"));
  f.write("note.md", "/etc/nginx/nginx.conf\n/var/lib/postgresql\n/app/config\nC:/Program Files/dotnet\n"); f.stage("note.md");
  assert.equal(f.scan().exit, 0);
});
test("legacy fingerprints the complete current-machine path", t => {
  const f = fixture(t); const root = f.git(["rev-parse", "--show-toplevel"]);
  const oldPath = `${root}/old-location`; const newPath = `${root}/new-location`;
  f.write("note.md", `location=${oldPath}\n`); f.stage("note.md"); f.commit();
  f.write("note.md", `# shifted\r\nlocation=${oldPath}\r\n`); f.stage("note.md");
  assert.equal(f.scan("legacy-ratchet").exit, 0);
  f.write("note.md", `location=${newPath}\n`); f.stage("note.md");
  assert.equal(f.scan("legacy-ratchet").exit, 1);
});
test("UNC paths produce a warning without disclosing the matched value", () => {
  const value = ["", "", "fixture-host", "share", "file"].join("\\");
  const result = detect("doc.txt", { mode: "100644", type: "blob" }, Buffer.from(value), detectorContext("/opt/fixture-root", null));
  assert.ok(result.some(v => v.rule === "PATH_UNC"));
});
test("source escape and regex literals are not silently reinterpreted as UNC shares", t => {
  const snippets = [
    'assert!(text.contains("\\\\u{1b}[31m\\\\u{9b}\\\\u{202e}"));',
    'const asset = /\\/__yetlet_wasm\\/[0-9]+\\/tasks.js/.exec(entry)?.[0];',
    "const ids = readFile('/proc/123/task/123/children').trim().split(/\\s+/).filter(Boolean);"
  ];
  const ctx = detectorContext("/opt/fixture-root", null);
  for (const snippet of snippets) {
    const result = detect("source.txt", { mode: "100644", type: "blob" }, Buffer.from(snippet), ctx);
    assert.equal(result.some(v => v.rule === "PATH_UNC"), false, "source syntax must not turn into a network path");
  }
  const f = fixture(t);
  f.write("src/snippets.txt", snippets.join("\n") + "\n");
  f.stage("src/snippets.txt");
  const report = f.scan("strict");
  assert.equal(report.exit, 0);
  assert.equal(rules(report).includes("PATH_UNC"), false);
});
test("literal Windows UNC and slash UNC paths retain warnings and redaction", t => {
  const samples = [
    ["", "", "fixture-host", "share", "file"].join("\\"),
    ["", "", "fixture-host", "share", "file"].join("\\\\"),
    ["", "", "fixture-host", "share", "file"].join("/"),
    ["", "", "10.0.4.5", "shared"].join("/"),
    ["", "", "?", "UNC", "fixture-host", "share"].join("\\"),
  ];
  for (const source of samples) {
    const result = detect("source.txt", { mode: "100644", type: "blob" }, Buffer.from(source), detectorContext("/opt/fixture-root", null));
    assert.ok(result.some(v => v.rule === "PATH_UNC"), "genuine UNC reference must remain visible");
  }
  const f = fixture(t);
  f.write("doc.txt", samples[0]);
  f.stage("doc.txt");
  const report = f.scan("strict");
  assert.equal(report.exit, 0);
  assert.ok(rules(report).includes("PATH_UNC"));
  assertRedacted(report, [samples[0]]);
});
test("JSON-escaped forward-slash UNC paths retain warnings and redaction", t => {
  const value = ["", "", "fixture-host", "share", "file"].join("/");
  const source = JSON.stringify({ path: value }).replace(/\//g, "\\/");
  assert.equal(JSON.parse(source).path, value);
  const result = detect("config.json", { mode: "100644", type: "blob" }, Buffer.from(source), detectorContext("/opt/fixture-root", null));
  assert.ok(result.some(v => v.rule === "PATH_UNC" && v.severity === "warning"));
  const f = fixture(t);
  f.write("config.json", source);
  f.stage("config.json");
  const report = f.scan("strict");
  assert.equal(report.exit, 0);
  assert.equal(rules(report).filter(v => v === "PATH_UNC").length, 1);
  assertRedacted(report, [source, value]);
});
test("WebDAV UNC authorities retain warnings and redaction", t => {
  const sources = ["fixture-host@SSL", "fixture-host@SSL@443"].flatMap(authority => {
    const value = ["", "", authority, "DavWWWRoot", "file"].join("\\");
    return [value, JSON.stringify(value)];
  });
  for (const source of sources) {
    const result = detect("paths.txt", { mode: "100644", type: "blob" }, Buffer.from(source), detectorContext("/opt/fixture-root", null));
    assert.ok(result.some(v => v.rule === "PATH_UNC" && v.severity === "warning"));
  }
  const f = fixture(t);
  f.write("paths.txt", sources.join("\n") + "\n");
  f.stage("paths.txt");
  const report = f.scan("strict");
  assert.equal(report.exit, 0);
  assert.equal(rules(report).filter(v => v === "PATH_UNC").length, sources.length);
  assertRedacted(report, sources);
});
test("existing generic drive warnings and blocking personal paths remain distinct", t => {
  const f = fixture(t);
  f.write("README.md", [
    "& $Yetlet new sampleapp --parent C:\\ProtectedApps",
    "& $Yetlet build --manifest-path C:\\ProtectedApps\\sampleapp\\Cargo.toml",
    "& $Yetlet run --manifest-path C:\\ProtectedApps\\sampleapp\\Cargo.toml",
  ].join("\n") + "\n");
  f.stage("README.md");
  const report = f.scan("strict");
  assert.equal(report.exit, 0);
  assert.equal(rules(report).filter(v => v === "PATH_ABSOLUTE_DRIVE").length, 3);
  assert.equal(rules(report).includes("PATH_UNC"), false);
  f.write("source.txt", ["C:", "Users", "fixture-person", "source"].join("\\"));
  f.stage("source.txt");
  const privateReport = f.scan("strict");
  assert.equal(privateReport.exit, 1);
  assert.ok(rules(privateReport).includes("PATH_PERSONAL"));
});

test("sensitive filename policy blocks binary PFX and dotenv but allows empty templates", t => {
  const f = fixture(t); f.write(".env.example", "# no actual values\n"); f.stage(".env.example"); assert.equal(f.scan().exit, 0);
  f.write(".env", "# intentionally empty\n"); f.stage(".env"); assert.equal(f.scan().exit, 1);
  f.write("identity.pfx", Buffer.from([0, 1, 2, 3])); f.stage("identity.pfx");
  const r = f.scan(); assert.ok(rules(r).includes("FILE_PRIVATE_KEY")); assert.equal(r.result.coverage, "partial-first-screen");
});
test("UTF-16 BOM settings are scanned, and unknown binary data has explicit coverage", t => {
  const f = fixture(t); f.write("config.txt", Buffer.concat([Buffer.from([255, 254]), Buffer.from(credential(SECRET_A), "utf16le")])); f.stage("config.txt");
  assert.equal(f.scan().exit, 1);
  f.write("config.txt", Buffer.from([0, 1, 2])); f.stage("config.txt"); const r = f.scan();
  assert.equal(r.exit, 0); assert.equal(r.result.coverage, "partial-first-screen"); assert.equal(r.result.status, "warn");
});
test("legacy preserves coverage warnings for changed existing binary content", t => {
  const f = fixture(t); f.write("payload.dat", Buffer.from([0, 1, 2])); f.stage("payload.dat"); f.commit();
  f.write("payload.dat", Buffer.from([0, 3, 4])); f.stage("payload.dat");
  const r = f.scan("legacy-ratchet"); const finding = r.result.findings.find(v => v.rule === "SKIP_BINARY_OR_ENCODING");
  assert.equal(r.exit, 0); assert.equal(r.result.status, "warn"); assert.equal(finding.severity, "warning"); assert.equal(finding.action, "warn");
});
test("oversized blobs fail closed even under audit", t => {
  const f = fixture(t); f.write("large.txt", Buffer.alloc(LIMITS.blob + 1, 65)); f.stage("large.txt");
  assert.equal(f.scan("audit").exit, 2);
});
test("a symlink is not followed; only its stored target is examined", { skip: process.platform === "win32" }, t => {
  const f = fixture(t); fs.writeFileSync(path.join(f.directory, "outside.txt"), credential(SECRET_A));
  fs.symlinkSync("../outside.txt", path.join(f.cwd, "link.txt")); f.stage("link.txt"); const r = f.scan();
  assert.equal(r.exit, 0); assert.ok(rules(r).includes("SKIP_SYMLINK_TARGET")); assertRedacted(r);
});
test("committed policy is used instead of unstaged or staged weakening", t => {
  const f = fixture(t); f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "strict" })); f.stage(".commit-guard.json"); f.commit();
  f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "audit" }));
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt");
  assert.equal(f.cli(["check", "--staged"]).exit, 1);
  f.stage(".commit-guard.json"); const r = f.cli(["check", "--staged"]);
  assert.equal(r.exit, 1); assert.ok(rules(r).includes("POLICY_CHANGE_REQUIRES_ACK"));
});
test("an explicitly acknowledged policy-only change does not self-activate its new mode", t => {
  const f = fixture(t); f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "strict" })); f.stage(".commit-guard.json"); f.commit();
  f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "audit" })); f.stage(".commit-guard.json");
  assert.equal(f.cli(["check", "--staged"]).exit, 1);
  const r = f.cli(["check", "--staged", "--ack-policy-change"]); assert.equal(r.exit, 0); assert.deepEqual(r.result.profiles, ["strict"]);
});
test("an acknowledged staged policy must still be valid", t => {
  const f = fixture(t); f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "strict" })); f.stage(".commit-guard.json"); f.commit();
  f.write(".commit-guard.json", "{invalid"); f.stage(".commit-guard.json");
  assert.equal(f.cli(["check", "--staged", "--ack-policy-change"]).exit, 3);
});
test("invalid policy values and unexpected CLI arguments are rejected without echoing input", t => {
  const f = fixture(t); const r = f.cli(["check", "--staged", "--profile", SECRET_A]); assert.equal(r.exit, 3); assertRedacted(r);
  assert.equal(f.cli(["check", "--range", "HEAD...HEAD"]).exit, 3);
  assert.equal(f.cli(["check", "--staged", "--policy-source", "cli", "--profile", "strict"]).exit, 3);
});
test("required missing Gitleaks is an operational failure, including an empty audit scope", t => {
  const f = fixture(t); const r = f.scan("audit", ["--engine", "gitleaks-required", "--gitleaks-path", path.join(f.directory, "missing-scanner")]);
  assert.equal(r.exit, 2); assertRedacted(r);
});
test("range and pre-push inspect intermediate add-then-remove commits", t => {
  const f = fixture(t); const base = f.clean();
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); f.commit();
  f.write("config.txt", "clean again\n"); f.stage("config.txt"); const tip = f.commit();
  const r = f.cli(["check", "--range", `${base}..${tip}`, "--profile", "legacy-ratchet"]);
  assert.equal(r.exit, 1); assert.equal(r.result.checked_commits, 2); assertRedacted(r);
  const push = f.cli(["check", "--pre-push", "--profile", "strict"], `refs/heads/main ${tip} refs/heads/main ${base}\n`);
  assert.equal(push.exit, 1); assert.equal(push.result.checked_commits, 2);
});
test("new refs scan all ancestry, deletions scan nothing, unknown remote objects fail", t => {
  const f = fixture(t); const tip = f.clean();
  const r = f.cli(["check", "--pre-push", "--profile", "strict"], `refs/heads/main ${tip} refs/heads/new ${ZERO}\n`);
  assert.equal(r.exit, 0); assert.equal(r.result.checked_commits, 1);
  const deleted = f.cli(["check", "--pre-push"], `(delete) ${ZERO} refs/heads/old ${tip}\n`);
  assert.equal(deleted.exit, 0); assert.equal(deleted.result.checked_commits, 0);
  assert.equal(f.cli(["check", "--pre-push"], `refs/heads/main ${tip} refs/heads/main ${"f".repeat(40)}\n`).exit, 2);
  assert.equal(f.cli(["check", "--pre-push"], "malformed\n").exit, 3);
});
test("new tag at an updated branch tip uses the branch's outgoing boundary", t => {
  const f = fixture(t); const base = f.clean();
  f.write("readme.md", "release\n"); f.stage("readme.md"); const tip = f.commit();
  f.git(["tag", "-a", "v1.0.0", "-m", "release", tip]);
  const tagOid = f.git(["rev-parse", "refs/tags/v1.0.0"]);
  const input = `refs/tags/v1.0.0 ${tagOid} refs/tags/v1.0.0 ${ZERO}\nrefs/heads/main ${tip} refs/heads/main ${base}\n`;
  const r = f.cli(["check", "--pre-push", "--profile", "strict"], input);
  assert.equal(r.exit, 0); assert.equal(r.result.checked_commits, 1);
  assert.equal(r.result.checked_files, 1);
  const tagOnly = f.cli(["check", "--pre-push", "--profile", "strict"], input.split("\n")[0] + "\n");
  assert.equal(tagOnly.exit, 0); assert.equal(tagOnly.result.checked_commits, 2);
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); const unsafe = f.commit();
  const unsafeInput = `refs/tags/v1.0.1 ${unsafe} refs/tags/v1.0.1 ${ZERO}\nrefs/heads/main ${unsafe} refs/heads/main ${tip}\n`;
  const blocked = f.cli(["check", "--pre-push", "--profile", "strict"], unsafeInput);
  assert.equal(blocked.exit, 1); assert.equal(blocked.result.checked_commits, 1);
  assertRedacted(blocked);
});
test("multi-ref outgoing commits are combined and duplicates do not multiply findings", t => {
  const f = fixture(t); const base = f.clean();
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); const tip = f.commit();
  const input = `refs/heads/main ${tip} refs/heads/main ${base}\nrefs/heads/other ${tip} refs/heads/other ${base}\n`;
  const r = f.cli(["check", "--pre-push", "--profile", "strict"], input);
  assert.equal(r.exit, 1); assert.equal(r.result.checked_commits, 1);
  assert.equal(r.result.findings.filter(v => v.rule === "SEC_CREDENTIAL_LITERAL").length, 1);
});
test("range policy is anchored to its accepted base, not candidate policy edits", t => {
  const f = fixture(t); f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "strict" })); f.stage(".commit-guard.json"); const base = f.commit();
  f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "audit" })); f.write("config.txt", credential(SECRET_A));
  f.stage(".commit-guard.json", "config.txt"); const tip = f.commit();
  assert.equal(f.cli(["check", "--range", `${base}..${tip}`]).exit, 1);
  f.git(["config", "--local", "commitguard.profile", "audit"]);
  const r = f.cli(["check", "--range", `${base}..${tip}`, "--policy-source", "cli", "--profile", "strict", "--engine", "builtin"]);
  assert.equal(r.exit, 1); assert.deepEqual(r.result.policy_sources, ["cli"]);
});
test("merge history retains side-branch credential introduction detection", t => {
  const f = fixture(t); const base = f.clean(); f.git(["checkout", "-qb", "side"]);
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); f.commit();
  f.git(["checkout", "-q", "main"]); f.write("main.txt", "main change\n"); f.stage("main.txt"); f.commit();
  f.git(["merge", "--no-ff", "-qm", "fixture merge", "side"]); const tip = f.git(["rev-parse", "HEAD"]);
  assert.equal(f.cli(["check", "--range", `${base}..${tip}`, "--profile", "legacy-ratchet"]).exit, 1);
});
test("merge allowance cannot reintroduce debt removed at the accepted base", t => {
  const f = fixture(t); f.write("config.txt", credential(SECRET_A)); f.stage("config.txt"); const historical = f.commit();
  f.git(["branch", "side", historical]); f.write("config.txt", "clean\n"); f.stage("config.txt"); const base = f.commit();
  f.git(["checkout", "-q", "side"]); f.write("config.txt", "# side change\n" + credential(SECRET_A)); f.stage("config.txt"); f.commit();
  f.git(["checkout", "-q", "main"]); f.git(["merge", "--no-ff", "--no-commit", "side"], [0, 1]);
  f.write("config.txt", "# merge resolution\n" + credential(SECRET_A)); f.stage("config.txt"); const tip = f.commit();
  const r = f.cli(["check", "--range", `${base}..${tip}`, "--profile", "legacy-ratchet"]);
  assert.equal(r.exit, 1); assert.ok(r.result.findings.some(v => v.action === "block"));
});
test("local-only install is idempotent and leaves working tree, index, and Git config alone", t => {
  const f = fixture(t); f.clean(); const before = f.git(["status", "--porcelain"]);
  const config = fs.readFileSync(path.join(f.cwd, ".git/config"));
  const a = f.cli(["install", "--profile", "legacy-ratchet", "--local-only"]);
  assert.equal(a.exit, 0); assert.equal(a.result.changed, true);
  const b = f.cli(["install", "--profile", "legacy-ratchet", "--local-only"]);
  assert.equal(b.exit, 0); assert.equal(b.result.changed, false);
  const d = f.cli(["doctor"]); assert.equal(d.result.status, "pass"); assert.equal(d.result.profile, "legacy-ratchet");
  assert.deepEqual(fs.readFileSync(path.join(f.cwd, ".git/config")), config);
  assert.equal(f.git(["status", "--porcelain"]), before);
});
test("installed pre-commit really blocks Git commit of a new secret", t => {
  const f = fixture(t); f.clean();
  assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 0);
  f.write("config.txt", credential(SECRET_A)); f.stage("config.txt");
  const before = f.git(["rev-parse", "HEAD"]);
  f.git(["commit", "-qm", "must not commit"], [1], true);
  assert.equal(f.git(["rev-parse", "HEAD"]), before);
});
test("installed pre-commit consumes an exact one-time policy acknowledgment", t => {
  const f = fixture(t); f.clean(); assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 0);
  f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "audit" })); f.stage(".commit-guard.json");
  assert.equal(f.cli(["check", "--staged", "--ack-policy-change"]).exit, 0);
  assert.equal(fs.existsSync(path.join(f.cwd, ".git/commit-guard-policy-ack.json")), true);
  f.git(["commit", "-qm", "acknowledged policy"], [0], true);
  assert.equal(fs.existsSync(path.join(f.cwd, ".git/commit-guard-policy-ack.json")), false);
  f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "strict" })); f.stage(".commit-guard.json");
  f.git(["commit", "-qm", "unacknowledged policy"], [1], true);
});
test("a policy acknowledgment cannot authorize a different staged tree", t => {
  const f = fixture(t); f.clean(); assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 0);
  f.write(".commit-guard.json", JSON.stringify({ version: 1, profile: "audit" })); f.stage(".commit-guard.json");
  assert.equal(f.cli(["check", "--staged", "--ack-policy-change"]).exit, 0);
  f.write("other.txt", "different tree\n"); f.stage("other.txt");
  f.git(["commit", "-qm", "stale policy acknowledgment"], [1], true);
  assert.equal(fs.existsSync(path.join(f.cwd, ".git/commit-guard-policy-ack.json")), false);
});
test("foreign hook conflicts are detected before any writes", t => {
  const f = fixture(t); f.clean(); const hooks = path.join(f.cwd, ".git/hooks"); fs.mkdirSync(hooks, { recursive: true });
  const foreign = "#!/bin/sh\nexit 0\n"; fs.writeFileSync(path.join(hooks, "pre-push"), foreign);
  const r = f.cli(["install", "--profile", "strict", "--local-only"]);
  assert.equal(r.exit, 3); assert.equal(fs.readFileSync(path.join(hooks, "pre-push"), "utf8"), foreign);
  assert.equal(fs.existsSync(path.join(hooks, "pre-commit")), false);
  assert.equal(fs.existsSync(path.join(f.cwd, ".git/commit-guard-local.json")), false);
});
test("tampered managed hooks are reported by doctor and never silently overwritten", t => {
  const f = fixture(t); f.clean(); assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 0);
  fs.appendFileSync(path.join(f.cwd, ".git/hooks/pre-commit"), "# changed\n");
  assert.equal(f.cli(["doctor"]).result.status, "warn");
  assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 3);
});
test("doctor warns when the recorded runtime is not executable", { skip: process.platform === "win32" }, t => {
  const f = fixture(t); f.clean(); assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 0);
  const metadata = path.join(f.cwd, ".git/commit-guard-local.json"); const record = JSON.parse(fs.readFileSync(metadata, "utf8"));
  const runtime = path.join(f.directory, "non-executable-node"); fs.writeFileSync(runtime, "not executable\n", { mode: 0o644 });
  record.node = runtime; const scripts = hooksFor(record.node, record.entry);
  for (const [name, content] of Object.entries(scripts)) {
    fs.writeFileSync(path.join(f.cwd, ".git/hooks", name), content, { mode: 0o755 });
    record.hooks[name] = crypto.createHash("sha256").update(content).digest("hex");
  }
  fs.writeFileSync(metadata, JSON.stringify(record, null, 2) + "\n", { mode: 0o600 });
  const r = f.cli(["doctor"]); assert.equal(r.result.runtime_available, false); assert.equal(r.result.status, "warn");
});
test("existing hooksPath and shared worktrees are not overwritten", t => {
  const f = fixture(t); f.clean(); f.git(["config", "--local", "core.hooksPath", "existing-hooks"]);
  assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 3);
  assert.equal(f.git(["config", "--local", "--get", "core.hooksPath"]), "existing-hooks");
  f.git(["config", "--local", "--unset", "core.hooksPath"]);
  f.git(["worktree", "add", "-q", "--detach", path.join(f.directory, "linked")]);
  assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 3);
});
test("hook-directory symlinks are refused", { skip: process.platform === "win32" }, t => {
  const f = fixture(t); f.clean(); const outside = path.join(f.directory, "outside-hooks"); fs.mkdirSync(outside);
  fs.symlinkSync(outside, path.join(f.cwd, ".git/hooks"));
  assert.equal(f.cli(["install", "--profile", "strict", "--local-only"]).exit, 3);
  assert.deepEqual(fs.readdirSync(outside), []);
});
test("required scanner contract suppresses unsafe stderr and rejects malformed report data", { skip: process.platform === "win32" }, t => {
  const f = fixture(t); f.write("source.txt", "ordinary\n"); f.stage("source.txt");
  const scanner = path.join(f.directory, "fake-scanner");
  fs.writeFileSync(scanner, `#!${process.execPath}\nconst fs=require('node:fs');\nif(process.argv[2]==='version'){process.stdout.write('8.24.2');process.exit(0);}\nprocess.stderr.write(${JSON.stringify(SECRET_A)});\nconst p=process.argv[process.argv.indexOf('--report-path')+1];fs.writeFileSync(p,'not-json');process.exit(10);\n`, { mode: 0o755 });
  const r = f.scan("audit", ["--engine", "gitleaks-required", "--gitleaks-path", scanner]);
  assert.equal(r.exit, 2); assertRedacted(r);
});
test("pinned stdin coordinates normalize initial, shifted, Unicode and multiline spans", { skip: process.platform === "win32" }, t => {
  const f = fixture(t);
  const cases = [
    { text: "ordinary\n", row: [0, 0, 1, 8], match: "ordinary", line: 1 },
    { text: "header\nordinary\n", row: [1, 1, 2, 9], match: "ordinary", line: 2 },
    { text: "前綴 ordinary\n", row: [0, 0, 8, 15], match: "ordinary", line: 1 },
    { text: "header\n前綴 ordinary\n", row: [1, 1, 9, 16], match: "ordinary", line: 2 },
    { text: "one\ntwo\n", row: [0, 1, 1, 4], match: "one\ntwo", line: 1 }
  ];
  const records = Object.fromEntries(cases.map(c => [c.text, { RuleID: "synthetic", StartLine: c.row[0], EndLine: c.row[1], StartColumn: c.row[2], EndColumn: c.row[3] }]));
  const scanner = path.join(f.directory, "coordinate-scanner");
  fs.writeFileSync(scanner, `#!${process.execPath}\nconst fs=require('node:fs');\nif(process.argv[2]==='version'){process.stdout.write('8.24.2');process.exit(0);}\nconst records=${JSON.stringify(records)};const row=records[fs.readFileSync(0,'utf8')];\nfs.writeFileSync(process.argv[process.argv.indexOf('--report-path')+1],JSON.stringify([row]));process.exit(10);\n`, { mode: 0o755 });
  const engine = new Gitleaks(scanner);
  const temporary = engine.directory;
  try {
    for (const c of cases) {
      const result = engine.scan(c.text);
      assert.equal(result.length, 1); assert.equal(result[0].line, c.line);
      assert.equal(result[0].match.toString("utf8"), c.match);
    }
  } finally { engine.close(); }
  assert.equal(fs.existsSync(temporary), false);
});

test("required scanner metadata-only contract detects findings without writing match fields", { skip: process.platform === "win32" }, t => {
  const f = fixture(t); f.write("source.txt", "ordinary\n"); f.stage("source.txt");
  const scanner = path.join(f.directory, "fake-scanner");
  fs.writeFileSync(scanner, `#!${process.execPath}\nconst fs=require('node:fs');\nif(process.argv[2]==='version'){process.stdout.write('8.24.2');process.exit(0);}\nconst args=process.argv;\nconst template=fs.readFileSync(args[args.indexOf('--report-template')+1],'utf8');\nif(template.includes('.Secret')||template.includes('.Match')||!args.includes('--ignore-gitleaks-allow')||args.includes('--timeout')||process.env.GITLEAKS_CONFIG)process.exit(4);\nfs.readFileSync(0);\nfs.writeFileSync(args[args.indexOf('--report-path')+1],JSON.stringify([{RuleID:'synthetic',StartLine:0,EndLine:0,StartColumn:1,EndColumn:8}]));process.exit(10);\n`, { mode: 0o755 });
  const previous = process.env.GITLEAKS_CONFIG; process.env.GITLEAKS_CONFIG = "untrusted";
  try {
    const r = f.scan("strict", ["--engine", "gitleaks-required", "--gitleaks-path", scanner]);
    assert.equal(r.exit, 1); assert.ok(rules(r).includes("GITLEAKS_synthetic")); assertRedacted(r, ["ordinary"]);
  } finally { if (previous === undefined) delete process.env.GITLEAKS_CONFIG; else process.env.GITLEAKS_CONFIG = previous; }
});

// These new cases alone can run with --test-name-pattern='^remote-tag baseline'.
// The PATH-local SSH stub speaks to disposable bare Git repositories only. It
// proves Git/hook integration, never real SSH authentication or peer identity.
function remoteTagFixture(t) {
  const f = fixture(t);
  f.write("old.txt", credential(SECRET_A)); f.stage("old.txt"); f.commit();
  f.git(["rm", "old.txt"]); f.clean();
  const commit = f.git(["rev-parse", "HEAD"]);
  const bare = path.join(f.directory, "remote.git");
  f.git(["-c", "init.templateDir=", "init", "--bare", "-q", bare]);
  f.git(["push", "-q", bare, `${commit}:refs/heads/accepted`]);
  const bin = path.join(f.directory, "bin"); fs.mkdirSync(bin);
  const control = path.join(f.directory, "transport.json");
  const log = path.join(f.directory, "transport.log");
  fs.writeFileSync(control, "{}");
  fs.writeFileSync(path.join(bin, "ssh"), `#!${process.execPath}
const fs=require('node:fs'),cp=require('node:child_process');
const args=process.argv.slice(2), c=JSON.parse(fs.readFileSync(${JSON.stringify(control)},'utf8'));
if(args.includes('-G')) { process.stdout.write('hostname remote.example.test\\nuser git\\nport 22\\nstricthostkeychecking yes\\ncanonicalizehostname false\\n'); process.exit(0); }
const service=args[args.length-1];
fs.appendFileSync(${JSON.stringify(log)},service+'\\n');
if(service.startsWith('git-upload-pack ')) {
 if(c.mutate) { const r=cp.spawnSync('git',c.mutate,{cwd:${JSON.stringify(f.cwd)},encoding:'utf8'}); if(r.status!==0)process.exit(12); }
 if(c.recordWrite) fs.writeFileSync(${JSON.stringify(path.join(f.cwd, ".git", "commit-guard-remote-tag", "acceptance.json"))},c.recordWrite);
 if(c.deny) { process.stderr.write(${JSON.stringify(SECRET_B)}); process.exit(1); }
 if(c.output!==undefined) { process.stdout.write(c.output); process.exit(0); }
} else if(!service.startsWith('git-receive-pack ')) process.exit(11);
const r=cp.spawnSync(service.startsWith('git-upload-pack ')?'git-upload-pack':'git-receive-pack',[${JSON.stringify(bare)}],{stdio:'inherit'});
process.exit(r.status===null?1:r.status);
`, { mode: 0o755 });
  const oldPath = process.env.PATH;
  process.env.PATH = bin + path.delimiter + oldPath;
  t.after(() => { process.env.PATH = oldPath; });
  const remote = "accepted-fixture";
  const endpoint = "ssh://git@remote.example.test/fixture/repo.git";
  const tag = "refs/tags/fixture-source";
  f.git(["remote", "add", remote, endpoint]);
  f.git(["config", "commitguard.profile", "strict"]);
  f.git(["config", "commitguard.engine", "builtin"]);
  const recordPath = path.join(f.cwd, ".git", "commit-guard-remote-tag", "acceptance.json");
  const planArgs = ["prepare-remote-tag", "--remote", remote, "--endpoint", endpoint, "--accepted-ref", "refs/heads/accepted", "--commit", commit, "--tag", tag];
  const prepare = (arm = false, extra = []) => f.cli([...planArgs, ...(arm ? ["--accept-existing-history"] : []), ...extra]);
  const hookArgs = ["check", "--pre-push", "--native-pre-push", "--remote-name", remote, "--remote-location", endpoint];
  const row = `${tag} ${commit} ${tag} ${ZERO}\n`;
  const hook = (input = row, args = hookArgs) => f.cli(args, input);
  const tagLocal = () => f.git(["update-ref", tag, commit]);
  const mode = value => fs.writeFileSync(control, JSON.stringify(value));
  const record = () => JSON.parse(fs.readFileSync(recordPath, "utf8"));
  return { ...f, commit, bare, remote, endpoint, tag, recordPath, planArgs, prepare, hookArgs, row, hook, tagLocal, mode, record, log };
}

test("remote-tag baseline read-only planning, explicit arming and default historical debt", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  const p = f.prepare(); assert.equal(p.exit, 0, p.output);
  assert.equal(p.result.scope, "new-tag-plan"); assert.equal(p.result.outgoing_commits, 0);
  assert.equal(p.result.binding_state, "unarmed"); assert.equal(p.result.binding_written, false);
  assert.equal(fs.existsSync(f.recordPath), false); assert.equal(f.git(["tag", "--list"]), "");
  const defaultCheck = f.cli(["check", "--pre-push", "--profile", "strict", "--engine", "builtin"], f.row);
  assert.equal(defaultCheck.exit, 1); assert.equal(defaultCheck.result.checked_commits, 2);
  assert.ok(rules(defaultCheck).includes("SEC_CREDENTIAL_LITERAL"));
  assert.equal(f.prepare(true).result.binding_written, true);
  assert.equal(f.record().state, "pending");
  assert.equal(fs.statSync(f.recordPath).mode & 0o777, 0o600);
  assert.equal(f.prepare().result.binding_state, "pending");
  assert.notEqual(f.prepare(true).exit, 0);
  assert.notEqual(f.cli(["check", "--pre-push"], f.row).exit, 0);
  assert.equal(f.record().state, "pending");
});

test("remote-tag baseline native Git push forwards destination, refreshes and consumes once", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.equal(f.cli(["install", "--profile", "strict", "--engine", "builtin", "--local-only"]).exit, 0);
  assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  const before = fs.readFileSync(f.log, "utf8").split("\n").length;
  f.git(["-c", "push.gpgSign=false", "push", f.remote, `${f.tag}:${f.tag}`], [0], true);
  assert.equal(f.record().state, "used");
  assert.ok(fs.readFileSync(f.log, "utf8").split("\n").length >= before + 2);
  assert.equal(f.git(["--git-dir", f.bare, "rev-parse", f.tag]), f.commit);
  assert.notEqual(f.hook().exit, 0); assert.notEqual(f.prepare(true).exit, 0);
});

test("remote-tag baseline rejects wrong rows, destinations, raw types and changed local refs", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t); assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  for (const row of [f.row + f.row, f.row.replace(f.commit, "a".repeat(40)), f.row.replace(ZERO, f.commit), f.row.replace(f.tag, "refs/tags/other"), f.row.replaceAll(f.tag, "refs/heads/fixture")]) assert.notEqual(f.hook(row).exit, 0);
  assert.notEqual(f.hook(f.row, [...f.hookArgs.slice(0, -1), "ssh://git@other.example.test/fixture/repo.git"]).exit, 0);
  f.git(["update-ref", "-d", f.tag]);
  f.git(["-c", "tag.gpgSign=false", "tag", "-a", "fixture-source", "-m", "fixture annotation", f.commit]);
  assert.notEqual(f.hook().exit, 0);
  f.git(["update-ref", f.tag, f.git(["rev-parse", `${f.commit}^`])]);
  assert.notEqual(f.hook().exit, 0); assert.equal(f.record().state, "pending");
});

test("remote-tag baseline remote reads fail closed and suppress unsafe diagnostics", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  for (const mode of [{ deny: true }, { output: "" }, { output: `broken ${SECRET_B}\n` },
    { output: `${"a".repeat(40)}\trefs/heads/accepted\n` },
    { output: `${f.commit}\trefs/heads/accepted\n${f.commit}\t${f.tag}\n` },
    { output: `${f.commit}\trefs/heads/accepted\n${f.commit}\trefs/heads/accepted\n` },
    { output: `${f.commit}\trefs/heads/accepted` }]) {
    f.mode(mode); const r = f.prepare(true); assert.notEqual(r.exit, 0); assertRedacted(r);
    assert.equal(fs.existsSync(f.recordPath), false);
  }
  f.mode({}); assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  f.mode({ deny: true }); assert.notEqual(f.hook().exit, 0); assert.equal(f.record().state, "pending");
});

test("remote-tag baseline effective push identity, unsafe endpoint and multiple push URLs", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  f.git(["remote", "set-url", f.remote, "https://fetch.example.test/another/repo.git"]);
  f.git(["config", `remote.${f.remote}.pushurl`, f.endpoint]);
  assert.equal(f.prepare().exit, 0);
  f.git(["config", "--add", `remote.${f.remote}.pushurl`, f.endpoint]);
  assert.notEqual(f.prepare(true).exit, 0);
  f.git(["config", "--unset-all", `remote.${f.remote}.pushurl`]);
  assert.notEqual(f.prepare(true).exit, 0);
  for (const value of [`https://user:${SECRET_A}@remote.example.test/repo.git`, "file:///tmp/fixture.git", "git@remote.example.test:fixture/repo.git", "ssh://git@remote.example.test/fixture/../repo.git"]) {
    const args = [...f.planArgs]; args[args.indexOf("--endpoint") + 1] = value;
    const r = f.cli(args); assert.notEqual(r.exit, 0); assertRedacted(r);
  }
  assert.equal(fs.existsSync(f.recordPath), false);
});

test("remote-tag baseline policy and complete raw local history are required with zero commits", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  for (const [key, value] of [["commitguard.profile", "audit"], ["commitguard.engine", "gitleaks-required"]]) {
    f.git(["config", key, value]); assert.notEqual(f.prepare(true).exit, 0);
    f.git(["config", key, key.endsWith("profile") ? "strict" : "builtin"]);
  }
  f.git(["replace", f.commit, `${f.commit}^`]); assert.notEqual(f.prepare(true).exit, 0);
  f.git(["replace", "-d", f.commit]);
  fs.writeFileSync(path.join(f.cwd, ".git", "shallow"), f.commit + "\n");
  assert.notEqual(f.prepare(true).exit, 0); fs.unlinkSync(path.join(f.cwd, ".git", "shallow"));
  assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  f.git(["config", "commitguard.engine", "gitleaks-required"]);
  assert.notEqual(f.hook().exit, 0); assert.equal(f.record().state, "pending");
});

test("remote-tag baseline missing, changed, symlink and copied records cannot grant", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t); assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  const original = fs.readFileSync(f.recordPath, "utf8");
  fs.unlinkSync(f.recordPath); assert.notEqual(f.hook().exit, 0);
  fs.writeFileSync(f.recordPath, original, { mode: 0o600 });
  const r = f.record(); r.extra = true; fs.writeFileSync(f.recordPath, JSON.stringify(r)); assert.notEqual(f.hook().exit, 0);
  delete r.extra; r.repository = "a".repeat(64); fs.writeFileSync(f.recordPath, JSON.stringify(r)); assert.notEqual(f.hook().exit, 0);
  const other = path.join(f.directory, "other-record"); fs.writeFileSync(other, original, { mode: 0o600 });
  fs.unlinkSync(f.recordPath); fs.symlinkSync(other, f.recordPath); assert.notEqual(f.hook().exit, 0);
  fs.unlinkSync(f.recordPath); fs.writeFileSync(f.recordPath, original, { mode: 0o600 });
  f.mode({ recordWrite: JSON.stringify({ ...JSON.parse(original), state: "used" }) });
  assert.notEqual(f.hook().exit, 0);
});

test("remote-tag baseline changes during the live query stop before consumption", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t); assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  f.mode({ mutate: ["update-ref", f.tag, `${f.commit}^`] });
  assert.notEqual(f.hook().exit, 0); assert.equal(f.record().state, "pending");
  f.tagLocal(); f.mode({ mutate: ["config", "commitguard.profile", "audit"] });
  assert.notEqual(f.hook().exit, 0); assert.equal(f.record().state, "pending");
});

test("remote-tag baseline concurrent hook assessments consume at most once", { skip: process.platform === "win32" }, async t => {
  const f = remoteTagFixture(t); assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  const { spawn } = require("node:child_process");
  const run = () => new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [ENTRY, ...f.hookArgs, "--format", "json"], { cwd: f.cwd, stdio: ["pipe", "pipe", "pipe"], timeout: 15000 });
    let output = ""; child.stdout.on("data", v => { output += v; });
    child.on("error", reject); child.on("close", code => resolve({ code, output })); child.stdin.end(f.row);
  });
  const results = await Promise.all([run(), run()]);
  assert.equal(results.filter(r => r.code === 0).length, 1, JSON.stringify(results));
  assert.equal(f.record().state, "used");
});

test("remote-tag baseline full hook PASS stays used after remote transport rejection", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.equal(f.cli(["install", "--profile", "strict", "--engine", "builtin", "--local-only"]).exit, 0);
  fs.mkdirSync(path.join(f.bare, "hooks"), { recursive: true });
  fs.writeFileSync(path.join(f.bare, "hooks", "pre-receive"), "#!/bin/sh\nexit 1\n", { mode: 0o755 });
  assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  f.git(["-c", "push.gpgSign=false", "push", f.remote, `${f.tag}:${f.tag}`], [1], true);
  assert.equal(f.record().state, "used");
  assert.equal(f.git(["--git-dir", f.bare, "tag", "--list"]), "");
  assert.notEqual(f.hook().exit, 0); assert.notEqual(f.prepare(true).exit, 0);
});


test("remote-tag baseline broken local ref cannot establish tag absence", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  fs.writeFileSync(path.join(f.cwd, ".git", f.tag), "not-an-object\n");
  const r = f.prepare(true);
  assert.notEqual(r.exit, 0); assert.equal(fs.existsSync(f.recordPath), false);
});

test("remote-tag baseline text output identifies accepted boundary and binding transitions", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.equal(f.cli(["install", "--profile", "strict", "--engine", "builtin", "--local-only"]).exit, 0);
  const textPlan = arm => {
    let output = "";
    const exit = runCli([...f.planArgs, ...(arm ? ["--accept-existing-history"] : [])], {
      cwd: f.cwd, stdout: { write(value) { output += value; } }
    });
    assert.equal(exit, 0, output);
    return output;
  };
  const unarmed = textPlan(false);
  assert.equal(fs.existsSync(f.recordPath), false);
  const pending = textPlan(true);
  assert.equal(f.record().state, "pending");
  f.tagLocal();
  const used = f.git(["-c", "push.gpgSign=false", "push", f.remote, `${f.tag}:${f.tag}`], [0], true);
  assert.equal(f.record().state, "used");
  assert.equal(f.git(["--git-dir", f.bare, "rev-parse", f.tag]), f.commit);
  for (const output of [unarmed, pending, used]) {
    assert.ok(output.includes(`Accepted remote history: refs/heads/accepted ${f.commit}`), output);
    assert.ok(output.includes(`Tag: ${f.tag} ${f.commit}`), output);
    assert.match(output, /Outgoing commits: 0/);
    assert.match(output, /profiles=strict; engines=builtin/);
    assertRedacted({ output }, [SECRET_A, SECRET_B, f.endpoint, f.cwd]);
  }
  assert.match(unarmed, /Binding: unarmed; written: false/);
  assert.match(pending, /Binding: pending; written: true/);
  assert.match(used, /Binding: used; written: false/);
  assert.equal(new Set([unarmed, pending, used]).size, 3);
});

// Focused lifecycle verification: --test-name-pattern='^remote-tag retirement'.
function retirementArgs(bytes) {
  return ["retire-remote-tag", "--binding-sha256", crypto.createHash("sha256").update(bytes).digest("hex"), "--ack-retire-used"];
}

test("remote-tag retirement preserves consumed bytes and restores native strict screening", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.equal(f.cli(["install", "--profile", "strict", "--engine", "builtin", "--local-only"]).exit, 0);
  assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  f.git(["-c", "push.gpgSign=false", "push", f.remote, `${f.tag}:${f.tag}`], [0], true);
  const original = fs.readFileSync(f.recordPath);
  const args = retirementArgs(original);
  f.write("next.txt", "clean new commit\n"); f.stage("next.txt");
  f.git(["commit", "-qm", "fixture"]);
  const cleanTip = f.git(["rev-parse", "HEAD"]);
  f.git(["push", f.remote, "HEAD:refs/heads/accepted"], [1], true);
  assert.deepEqual(fs.readFileSync(f.recordPath), original);
  assert.notEqual(f.prepare(true).exit, 0);
  const refs = f.git(["show-ref"]), index = f.git(["write-tree"]), transport = fs.readFileSync(f.log);
  const retired = f.cli(args);
  assert.equal(retired.exit, 0, retired.output);
  assert.equal(retired.result.binding_state, "retired"); assert.equal(retired.result.archived_state, "used");
  assert.equal(retired.result.coverage, "metadata-only-no-push-approval");
  assertRedacted(retired, [f.endpoint, f.cwd, JSON.parse(original).repository]);
  const archive = path.join(f.cwd, ".git", "commit-guard-remote-tag-retired", args[2], "binding", "acceptance.json");
  assert.deepEqual(fs.readFileSync(archive), original);
  assert.equal(fs.statSync(archive).mode & 0o777, 0o600);
  assert.equal(fs.statSync(path.dirname(path.dirname(archive))).mode & 0o777, 0o700);
  assert.equal(fs.existsSync(path.dirname(f.recordPath)), false);
  assert.deepEqual(fs.readFileSync(f.log), transport);
  assert.equal(f.git(["show-ref"]), refs); assert.equal(f.git(["write-tree"]), index);
  assert.notEqual(f.cli(args).exit, 0); // No replay, reset or automatic rearm.
  f.git(["push", f.remote, "HEAD:refs/heads/accepted"], [0], true);
  assert.equal(f.git(["--git-dir", f.bare, "rev-parse", "refs/heads/accepted"]), cleanTip);
  f.write("new.txt", credential(SECRET_B)); f.stage("new.txt");
  f.git(["commit", "-qm", "fixture"]);
  const secretTip = f.git(["rev-parse", "HEAD"]);
  const blocked = f.hook(`refs/heads/main ${secretTip} refs/heads/accepted ${cleanTip}\n`);
  assert.equal(blocked.exit, 1); assert.equal(blocked.result.checked_commits, 1);
  assert.deepEqual(blocked.result.profiles, ["strict"]); assert.deepEqual(blocked.result.engines, ["builtin"]);
  assert.ok(rules(blocked).includes("SEC_CREDENTIAL_LITERAL")); assertRedacted(blocked);
  f.git(["push", f.remote, "HEAD:refs/heads/accepted"], [1], true);
  assert.equal(f.git(["--git-dir", f.bare, "rev-parse", "refs/heads/accepted"]), cleanTip);
  // A separate new plan still requires separate explicit history acceptance.
  const fresh = f.planArgs.map(v => v === f.commit ? cleanTip : v === f.tag ? "refs/tags/fresh-fixture" : v);
  assert.equal(f.cli(fresh).result.binding_state, "unarmed");
  assert.equal(fs.existsSync(f.recordPath), false);
  assert.equal(f.cli([...fresh, "--accept-existing-history"]).result.binding_state, "pending");
  assert.notEqual(f.hook().exit, 0);
  assert.deepEqual(fs.readFileSync(archive), original);
});

test("remote-tag retirement requires intent, exact fingerprint and a valid consumed binding", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.notEqual(f.cli(retirementArgs(Buffer.from("missing"))).exit, 0);
  assert.equal(f.prepare(true).exit, 0); f.tagLocal();
  const pending = fs.readFileSync(f.recordPath);
  assert.notEqual(f.cli(retirementArgs(pending)).exit, 0);
  assert.deepEqual(fs.readFileSync(f.recordPath), pending);
  assert.equal(f.hook().exit, 0);
  const original = fs.readFileSync(f.recordPath), args = retirementArgs(original);
  for (const bad of [args.slice(0, -1), [args[0], args[3]], [args[0], args[1], "a".repeat(64), args[3]],
    [...args, "--profile", "strict"], [...args, "--engine", "builtin"], [...args, "--policy-source", "auto"],
    [...args, "--ack-retire-used"], [...args, "--accept-existing-history"], ["doctor", ...args.slice(1)]]) {
    assert.notEqual(f.cli(bad).exit, 0);
    assert.deepEqual(fs.readFileSync(f.recordPath), original);
  }
  const record = JSON.parse(original);
  for (const changed of [Buffer.from("broken"), Buffer.from(JSON.stringify({ ...record, repository: "b".repeat(64) })),
    Buffer.from(JSON.stringify({ ...record, commit: "short" })), Buffer.from(JSON.stringify({ ...record, extra: true })),
    Buffer.from(JSON.stringify({ ...record, tag: "refs/tags/tampered" }))]) {
    fs.writeFileSync(f.recordPath, changed);
    assert.notEqual(f.cli(args).exit, 0);
    assert.deepEqual(fs.readFileSync(f.recordPath), changed);
    assert.notEqual(f.hook().exit, 0); // Selected corruption never falls back.
  }
  fs.writeFileSync(f.recordPath, JSON.stringify({ ...record, commit: "short" }));
  assert.notEqual(f.cli(retirementArgs(fs.readFileSync(f.recordPath))).exit, 0);
  fs.unlinkSync(f.recordPath);
  assert.notEqual(f.cli(args).exit, 0); assert.notEqual(f.hook().exit, 0);
  assert.equal(fs.existsSync(path.dirname(f.recordPath)), true);
  assert.equal(fs.existsSync(f.recordPath), false);
});

test("remote-tag retirement refuses unsafe paths, shared layouts, locks and archive collisions", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.equal(f.prepare(true).exit, 0); f.tagLocal(); assert.equal(f.hook().exit, 0);
  const original = fs.readFileSync(f.recordPath), args = retirementArgs(original);
  const active = path.dirname(f.recordPath), archive = active + "-retired", lock = path.join(active, "consume.lock");
  const refuse = () => {
    const result = f.cli(args); assert.notEqual(result.exit, 0, result.output);
    assert.deepEqual(fs.readFileSync(f.recordPath), original); assert.equal(fs.existsSync(active), true);
    assertRedacted(result, [f.cwd, f.endpoint]);
  };
  fs.writeFileSync(lock, "held\n", { mode: 0o600 }); refuse();
  assert.equal(fs.readFileSync(lock, "utf8"), "held\n"); fs.unlinkSync(lock);
  fs.chmodSync(f.recordPath, 0o644); refuse(); fs.chmodSync(f.recordPath, 0o600);
  fs.chmodSync(active, 0o755); refuse(); fs.chmodSync(active, 0o700);
  const saved = path.join(f.directory, "saved-record"); fs.renameSync(f.recordPath, saved);
  fs.symlinkSync(saved, f.recordPath); refuse(); fs.unlinkSync(f.recordPath);
  fs.linkSync(saved, f.recordPath); refuse(); fs.unlinkSync(f.recordPath); fs.renameSync(saved, f.recordPath);
  const savedActive = path.join(f.directory, "saved-active"); fs.renameSync(active, savedActive);
  fs.symlinkSync(savedActive, active); refuse(); fs.unlinkSync(active); fs.renameSync(savedActive, active);
  fs.symlinkSync(path.join(f.directory, "absent"), archive); refuse(); fs.unlinkSync(archive);
  fs.mkdirSync(archive, { mode: 0o755 }); refuse(); fs.chmodSync(archive, 0o700);
  const collision = path.join(archive, args[2]); fs.mkdirSync(collision, { mode: 0o700 });
  refuse(); assert.deepEqual(fs.readdirSync(collision), []); fs.rmdirSync(collision);
  const extra = path.join(active, "used.tmp"); fs.writeFileSync(extra, "interrupted", { mode: 0o600 });
  refuse(); assert.equal(fs.readFileSync(extra, "utf8"), "interrupted"); fs.unlinkSync(extra);
  const worktree = path.join(f.directory, "linked"); f.git(["worktree", "add", "--detach", worktree, "HEAD"]);
  refuse(); f.git(["worktree", "remove", worktree]);
  assert.equal(f.cli(args).exit, 0);
});

test("remote-tag retirement requires automatic strict builtin policy and engine initialization", { skip: process.platform === "win32" }, t => {
  const f = remoteTagFixture(t);
  assert.equal(f.prepare(true).exit, 0); f.tagLocal(); assert.equal(f.hook().exit, 0);
  const original = fs.readFileSync(f.recordPath), args = retirementArgs(original);
  for (const [key, value, restore] of [["commitguard.profile", "audit", "strict"], ["commitguard.engine", "gitleaks-required", "builtin"]]) {
    f.git(["config", key, value]);
    assert.notEqual(f.cli(args).exit, 0); assert.deepEqual(fs.readFileSync(f.recordPath), original);
    f.git(["config", key, restore]);
  }
  const randomBytes = crypto.randomBytes;
  try {
    crypto.randomBytes = () => { throw new Error("fixture engine initialization failure"); };
    assert.equal(f.cli(args).exit, 2); assert.deepEqual(fs.readFileSync(f.recordPath), original);
  } finally { crypto.randomBytes = randomBytes; }
  assert.equal(f.cli(args).exit, 0);
});

function syntheticGlb({ size = 3 * 1024 * 1024, extra = {}, json } = {}) {
  const raw = Buffer.from(json ?? JSON.stringify({
    asset: { version: "2.0" }, buffers: [{ byteLength: size }], ...extra
  }));
  const padded = Math.ceil(raw.length / 4) * 4;
  const bytes = Buffer.alloc(28 + padded + size);
  bytes.write("glTF", 0); bytes.writeUInt32LE(2, 4); bytes.writeUInt32LE(bytes.length, 8);
  bytes.writeUInt32LE(padded, 12); bytes.write("JSON", 16);
  bytes.fill(0x20, 20, 20 + padded); raw.copy(bytes, 20);
  bytes.writeUInt32LE(size, 20 + padded); bytes.write("BIN\0", 24 + padded);
  return bytes;
}
const glbPolicy = { version: 1, profile: "strict", engine: "builtin",
  glb: { directories: ["assets/models"], maxBytes: 8 * 1024 * 1024 } };
function acceptGlbPolicy(f) {
  f.write(".commit-guard.json", JSON.stringify(glbPolicy));
  f.stage(".commit-guard.json");
  return f.commit();
}
test("trusted GLB policy allows a bounded asset and accurately reports partial binary coverage", t => {
  const f = fixture(t); const base = acceptGlbPolicy(f);
  const file = "assets/models/nested/display.glb"; f.write(file, syntheticGlb()); f.stage(file);
  const r = f.scan();
  assert.equal(r.exit, 0); assert.equal(r.result.status, "warn");
  assert.equal(r.result.coverage, "partial-first-screen");
  assert.ok(rules(r).includes("GLB_BINARY_UNSCANNED"));
  assert.equal(r.result.tree_oid, f.git(["write-tree"]));
  const tip = f.commit();
  const args = ["check", "--range", base + ".." + tip, "--profile", "strict", "--engine", "builtin"];
  assert.equal(f.cli([...args, "--policy-source", "auto"]).exit, 0);
  assert.equal(f.cli([...args, "--policy-source", "cli"]).exit, 2);
  assert.equal(f.cli(["check", "--pre-push", "--profile", "strict"],
    "refs/heads/main " + tip + " refs/heads/main " + base + "\n").exit, 0);
});
test("GLB policy does not authorize its own incoming assets or widen ordinary file limits", t => {
  const f = fixture(t); const base = f.clean();
  const file = "assets/models/display.glb";
  f.write(".commit-guard.json", JSON.stringify(glbPolicy));
  f.write(file, syntheticGlb()); f.stage(".commit-guard.json", file);
  assert.equal(f.scan("strict", ["--ack-policy-change"]).exit, 2);
  const tip = f.commit();
  assert.equal(f.cli(["check", "--range", base + ".." + tip, "--profile", "strict"]).exit, 2);
  for (const outside of ["assets/models-other/display.glb", "assets/models/large.txt"]) {
    f.write(outside, syntheticGlb()); f.stage(outside);
    assert.equal(f.scan().exit, 2);
    f.git(["reset", "HEAD", "--", outside]);
  }
});
test("GLB scanner rejects malformed or oversized assets and external references", t => {
  const f = fixture(t); acceptGlbPolicy(f);
  const file = "assets/models/display.glb";
  const wrongHeader = syntheticGlb({ size: 4 }); wrongHeader.writeUInt32LE(0, 8);
  for (const data of [wrongHeader, syntheticGlb({ size: 8 * 1024 * 1024 }),
    syntheticGlb({ extra: { images: [{ uri: "texture.png" }] } })]) {
    f.write(file, data); f.stage(file);
    assert.equal(f.scan().exit, 2);
  }
});
test("GLB JSON uses strict secret screening alongside ordinary tracked text", t => {
  const f = fixture(t); acceptGlbPolicy(f);
  const file = "assets/models/display.glb";
  const token = ["gh", "p_", "x".repeat(36)].join("");
  const escaped = "\\u0067" + token.slice(1);
  const json = '{"asset":{"version":"2.0"},"buffers":[{"byteLength":4}],"extras":{"description":"' + escaped + '"}}';
  f.write(file, syntheticGlb({ size: 4, json })); f.stage(file);
  let r = f.scan();
  assert.equal(r.exit, 1); assert.ok(rules(r).includes("SEC_KNOWN_TOKEN")); assertRedacted(r, [token, escaped]);
  f.write(file, syntheticGlb({ size: 4 })); f.write("config.txt", credential(SECRET_A)); f.stage(file, "config.txt");
  r = f.scan();
  assert.equal(r.exit, 1); assert.ok(rules(r).includes("SEC_CREDENTIAL_LITERAL")); assertRedacted(r);
});
test("GLB policy rejects a noncanonical directory or an excessive limit", t => {
  const f = fixture(t); f.clean();
  for (const glb of [{ ...glbPolicy.glb, directories: ["assets/../models"] },
    { ...glbPolicy.glb, maxBytes: 8 * 1024 * 1024 + 1 }]) {
    f.write(".commit-guard.json", JSON.stringify({ ...glbPolicy, glb })); f.stage(".commit-guard.json");
    assert.equal(f.scan().exit, 3);
  }
});
test("pre-push keeps GLB authority separate for different accepted bases", t => {
  const f = fixture(t); const without = f.clean(); const withPolicy = acceptGlbPolicy(f);
  const file = "assets/models/display.glb";
  f.write(file, syntheticGlb()); f.stage(file); const tip = f.commit();
  const input = "refs/heads/main " + tip + " refs/heads/with-policy " + withPolicy + "\n" +
    "refs/heads/main " + tip + " refs/heads/without-policy " + without + "\n";
  assert.equal(f.cli(["check", "--pre-push", "--profile", "strict"], input).exit, 2);
});
