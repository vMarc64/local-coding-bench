import fs from "node:fs";
import path from "node:path";
import { allowed } from "./shell.ts";

// The rules of the bench: file tools stay inside the trial folder, and the only shell command allowed is
// `docker exec` on the trial's own container (shell.ts). They filter what the model asks for; they are not a
// sandbox, and the agent itself runs with your rights. pi loads this file as an extension; Claude Code calls
// the same rules through claude_hook.ts. The messages the model sees are in French, like the task prompts.

function contains(root: string, target: string) {
  const relative = path.relative(root, target);
  return relative !== ".." && !relative.startsWith(".." + path.sep) && !path.isAbsolute(relative);
}

export function shellRefusal(command: string): string | undefined {
  if (!allowed(command)) return 'Seule la commande docker exec "$BANC_CONTENEUR" … est permise.';
}

export function pathRefusal(cwd: string, values: unknown[]): string | undefined {
  const root = fs.realpathSync(cwd);
  for (const value of values) {
    if (typeof value !== "string") continue;
    const asked = path.resolve(root, value);
    // Agents read "~", "@" and "file://" at the start of a path their own way.
    if (/^\s*(~|@|file:)/i.test(value) || !contains(root, asked) || path.relative(root, asked).split(path.sep).includes(".git")) {
      return "Chemin hors du périmètre de l’essai.";
    }
    let ancestor = asked;
    while (!fs.existsSync(ancestor)) ancestor = path.dirname(ancestor);
    if (!contains(root, fs.realpathSync(ancestor))) return "Lien hors du périmètre de l’essai.";
  }
}

export default function (pi: any) {
  pi.on("tool_call", (event: any, ctx: any) => {
    const reason = event.toolName === "bash"
      ? shellRefusal(String(event.input.command ?? ""))
      : pathRefusal(ctx.cwd, [event.input.path, ...(Array.isArray(event.input.paths) ? event.input.paths : [])]);
    if (reason) return { block: true, reason };
  });
}
