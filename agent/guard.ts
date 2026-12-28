import fs from "node:fs";
import path from "node:path";
import { allowed } from "./shell.ts";

// pi extension used by the bench: file tools stay inside the trial folder, and the only shell command
// allowed is `docker exec` on the trial's own container (shell.ts). It filters what the model asks for; it is not a
// sandbox, and pi itself runs with your rights. The messages the model sees are in French,
// like the task prompts.

function contains(root: string, target: string) {
  const relative = path.relative(root, target);
  return relative !== ".." && !relative.startsWith(".." + path.sep) && !path.isAbsolute(relative);
}

export default function (pi: any) {
  pi.on("tool_call", (event: any, ctx: any) => {
    if (event.toolName === "bash") {
      if (!allowed(String(event.input.command ?? ""))) {
        return { block: true, reason: 'Seule la commande docker exec "$BANC_CONTENEUR" … est permise.' };
      }
      return;
    }
    const root = fs.realpathSync(ctx.cwd);
    for (const value of [event.input.path, ...(Array.isArray(event.input.paths) ? event.input.paths : [])]) {
      if (typeof value !== "string") continue;
      const asked = path.resolve(root, value);
      // pi reads "~", "@" and "file://" at the start of a path its own way.
      if (/^\s*(~|@|file:)/i.test(value) || !contains(root, asked) || path.relative(root, asked).split(path.sep).includes(".git")) {
        return { block: true, reason: "Chemin hors du périmètre de l’essai." };
      }
      let ancestor = asked;
      while (!fs.existsSync(ancestor)) ancestor = path.dirname(ancestor);
      if (!contains(root, fs.realpathSync(ancestor))) {
        return { block: true, reason: "Lien hors du périmètre de l’essai." };
      }
    }
  });
}
