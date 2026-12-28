// The guard of Claude Code: same rules as pi's, and a hook which refuses when it is broken. `npm test`.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { expand, refusal } from "../agent/claude_rules.ts";

const HOOK = fileURLToPath(new URL("../agent/claude_hook.ts", import.meta.url));

function folder() {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), "claude-guard-"));
  const root = path.join(base, "project");
  fs.mkdirSync(path.join(root, "src"), { recursive: true });
  fs.writeFileSync(path.join(root, "a.txt"), "");
  fs.writeFileSync(path.join(base, "secret.txt"), "");
  return { base, root };
}

test("the tools of Claude Code follow the rules of pi's guard", (t) => {
  const { base, root } = folder();
  t.after(() => fs.rmSync(base, { recursive: true }));
  const refused = (tool, input) => refusal(tool, input, root) !== undefined;
  const inside = path.join(root, "a.txt");
  for (const [tool, input] of [
    ["Read", { file_path: inside }], ["Edit", { file_path: inside }],
    ["Write", { file_path: path.join(root, "new", "b.txt") }],
    ["Glob", { pattern: "**/*.{py,ts}" }], ["Glob", { pattern: "*", path: path.join(root, "src") }],
    ["Glob", { pattern: path.join(root, "src", "**", "*.py").replaceAll("\\", "/") }],
    ["Bash", { command: 'docker exec "$BANC_CONTENEUR" ls', timeout: 600000 }],
  ]) assert.equal(refused(tool, input), false, `${tool} ${JSON.stringify(input)}`);
  for (const [tool, input] of [
    ["Read", { file_path: path.join(base, "secret.txt") }], ["Read", { file_path: "~/x" }], ["Read", {}],
    ["Edit", { file_path: path.join(root, "..", "secret.txt") }],
    ["Write", { file_path: path.join(root, ".git", "config") }],
    ["Glob", { pattern: "../*" }], ["Glob", { pattern: "{.,x}./*" }], ["Glob", { pattern: "src/../../*" }],
    ["Glob", { pattern: "~/*" }], ["Glob", { pattern: base.replaceAll("\\", "/") + "/*" }],
    ["Glob", { pattern: "/*" }], ["Glob", { pattern: "*", path: base }], ["Glob", { pattern: ".git/*" }],
    ["Bash", { command: "ls" }], ["Bash", { command: "cat ../secret.txt" }],
    ["Bash", { command: 'docker exec "$BANC_CONTENEUR" ls', run_in_background: true }],
    ["Bash", { command: 'docker exec "$BANC_CONTENEUR" ls', dangerouslyDisableSandbox: true }],
    ["PowerShell", { command: "ls" }], ["WebFetch", { url: "https://example.invalid" }], ["Agent", {}],
  ]) assert.equal(refused(tool, input), true, `${tool} ${JSON.stringify(input)}`);
});

test("braces are written out before the check", () => {
  assert.deepEqual(expand("a{b,c}{d,e}"), ["abd", "abe", "acd", "ace"]);
});

test("the hook answers allow or deny, and refuses (exit 2) when anything is wrong", (t) => {
  const { base, root } = folder();
  t.after(() => fs.rmSync(base, { recursive: true }));
  const log = path.join(base, "guard.jsonl");
  const run = (input, env = { BANC_WORKTREE: root, BANC_GUARD_LOG: log }) =>
    spawnSync(process.execPath, [HOOK], { input, env: { ...process.env, ...env }, encoding: "utf8", windowsHide: true });
  const call = (command, id) => JSON.stringify({ tool_name: "Bash", tool_input: { command }, tool_use_id: id });
  const decision = (r) => JSON.parse(r.stdout).hookSpecificOutput.permissionDecision;
  const good = run(call('docker exec "$BANC_CONTENEUR" ls', "t1"));
  assert.equal(good.status, 0, good.stderr);
  assert.equal(decision(good), "allow");
  assert.equal(decision(run(call("ls /", "t2"))), "deny");
  assert.deepEqual(fs.readFileSync(log, "utf8").trim().split("\n").map((l) => JSON.parse(l).allowed), [true, false]);
  for (const broken of [
    run("not json"), run("{}"), run(call("ls", "t3"), { BANC_WORKTREE: "", BANC_GUARD_LOG: log }),
    run(call("ls", "t4"), { BANC_WORKTREE: root, BANC_GUARD_LOG: path.join(base, "none", "x") }),
    run(JSON.stringify({ tool_name: "Read", tool_input: { file_path: "a" } }),
      { BANC_WORKTREE: path.join(base, "gone"), BANC_GUARD_LOG: log }),
  ]) assert.equal(broken.status, 2, broken.stdout + broken.stderr);
});
