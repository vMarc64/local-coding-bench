import fs from "node:fs";
import { refusal } from "./claude_rules.ts";

// Claude Code PreToolUse hook of the bench: answers "allow" or "deny" for every call. Whatever goes wrong
// ends with exit code 2, which blocks the call; the settings written by lib/claude.py add two more nets for a
// hook which cannot even start (`|| exit 2` and `onFailure: block`).
// The bench sets BANC_WORKTREE (the trial folder) and BANC_GUARD_LOG (one line per decision, checked after
// the run: a call which ran without a line here invalidates the run).

try {
  const call = JSON.parse(fs.readFileSync(0, "utf8"));
  const root = process.env.BANC_WORKTREE;
  const log = process.env.BANC_GUARD_LOG;
  if (!root || !log || typeof call.tool_name !== "string") throw new Error("not set up");
  const reason = refusal(call.tool_name, call.tool_input ?? {}, root);
  fs.appendFileSync(log, JSON.stringify({ id: call.tool_use_id, tool: call.tool_name, allowed: !reason }) + "\n");
  process.stdout.write(JSON.stringify({ hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: reason ? "deny" : "allow",
    permissionDecisionReason: reason ?? "bench guard",
  } }));
} catch (error: any) {
  process.stderr.write(`Garde de l'essai en panne, appel refusé : ${error?.message ?? error}\n`);
  process.exit(2);
}
