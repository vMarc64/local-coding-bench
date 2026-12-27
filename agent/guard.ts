import fs from "node:fs";
import path from "node:path";

// pi extension used by the bench: file tools stay inside the trial folder, and the only shell command
// allowed is `docker exec` on the trial's own container. The messages the model sees are in French,
// like the task prompts.

function contains(root: string, target: string) {
  const relative = path.relative(root, target);
  return relative !== ".." && !relative.startsWith(".." + path.sep) && !path.isAbsolute(relative);
}

// Only `docker exec` on the trial container, optionally piped through tail/head/grep/wc.
function allowed(command: string) {
  if (/[\r\n`]|\$\(/.test(command)) return false;
  const segments: string[] = [];
  let current = "";
  let quote: string | null = null;
  for (let i = 0; i < command.length; i++) {
    const c = command[i];
    if (quote) {
      if (c === quote) quote = null;
      current += c;
    } else if (c === "'" || c === '"') {
      quote = c;
      current += c;
    } else if (c === "|") {
      segments.push(current);
      current = "";
    } else if (";&<>".includes(c)) {
      if (c === "&" && /2>$/.test(current) && command[i + 1] === "1") {
        current += "&";
        continue;
      }
      if (c === ">" && /2$/.test(current) && command[i + 1] === "&") {
        current += ">";
        continue;
      }
      return false;
    } else {
      current += c;
    }
  }
  if (quote) return false;
  segments.push(current);
  if (!/^\s*docker exec\s/.test(segments[0])) return false;
  if (!/BANC_CONTENEUR/.test(segments[0])) return false;
  return segments.slice(1).every((s) => /^\s*(tail|head|grep|wc)(\s|$)/.test(s));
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
      if (!contains(root, asked) || path.relative(root, asked).split(path.sep).includes(".git")) {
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
