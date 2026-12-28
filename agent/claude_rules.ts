import path from "node:path";
import { pathRefusal, shellRefusal } from "./guard.ts";

// The rules of guard.ts applied to the tools of Claude Code. Claude Code has no `ls`: Glob lists the files.

const OUTSIDE = "Chemin hors du périmètre de l’essai.";

// Every "{a,b}" group written out, as the file search would read the pattern.
export function expand(pattern: string): string[] {
  const group = /\{([^{}]*)\}/.exec(pattern);
  if (!group) return [pattern];
  const before = pattern.slice(0, group.index);
  const after = pattern.slice(group.index + group[0].length);
  return group[1].split(",").flatMap((choice) => expand(before + choice + after));
}

function globRefusal(root: string, pattern: string, folder: string): string | undefined {
  for (const one of expand(pattern)) {
    const parts = one.split(/[/\\]/);
    if (one.includes("..") || parts.includes(".git") || /^\s*(~|@|file:)/i.test(one)) return OUTSIDE;
    // The part before the first wildcard says where the search starts.
    const magic = parts.findIndex((x) => /[*?[{]/.test(x));
    const start = parts.slice(0, magic < 0 ? parts.length : magic).join("/") || (/^[/\\]/.test(one) ? "/" : ".");
    const refused = pathRefusal(root, [folder, path.resolve(root, folder, start)]);
    if (refused) return refused;
  }
}

export function refusal(tool: string, input: any, root: string): string | undefined {
  if (tool === "Bash") {
    if (input.run_in_background || input.dangerouslyDisableSandbox) return "Option non permise dans cet essai.";
    return shellRefusal(String(input.command ?? ""));
  }
  if ((tool === "Read" || tool === "Edit" || tool === "Write") && typeof input.file_path === "string") {
    return pathRefusal(root, [input.file_path]);
  }
  if (tool === "Glob" && typeof input.pattern === "string") {
    return globRefusal(root, input.pattern, typeof input.path === "string" ? input.path : ".");
  }
  return "Outil non permis dans cet essai.";
}
