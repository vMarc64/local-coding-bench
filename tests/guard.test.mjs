// The agent's guard: `npm test` (no model, no container).
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import guard from "../agent/guard.ts";
import { allowed } from "../agent/shell.ts";

const C = '"$BANC_CONTENEUR"';

for (const command of [
  `docker exec ${C} bun run release`,
  "docker exec $BANC_CONTENEUR ls -la /app",
  'docker exec "${BANC_CONTENEUR}" ls',
  `docker exec -w /testbed ${C} python -m pytest -q tests/cli 2>&1 | tail -5`,
  `docker exec -i -w /testbed -e A=1 --env=B=2 ${C} env`,
  `docker exec ${C} sh -c 'cat /etc/passwd; ls ~ > /tmp/x && echo $HOME | wc -l'`,
  `docker exec ${C} grep -rn "a|b;c" src --include=*.py`,
  `docker exec ${C} sh -c "echo \\"x\\" ; ls"`,
  `docker exec ${C} git diff HEAD~1`,
  `docker exec ${C} ls | grep -v -E "a|b" | head -n 20 | wc -l`,
  `docker exec ${C} ls | grep -A 3 -e x | tail -c +10`,
]) test(`allowed: ${command}`, () => assert.equal(allowed(command), true));

for (const command of [
  "ls /",
  "docker ps",
  "docker run x # BANC_CONTENEUR",
  "docker exec other ls",
  'docker exec "$BANC_CONTENEURS" ls',
  `docker exec ${C}`,
  // files of the host given to the filters
  `docker exec ${C} true | head -5 /c/Windows/win.ini`,
  `docker exec ${C} true | head -n 5 -- ../../notes.txt`,
  `docker exec ${C} true | tail -n 5 ../../../../x`,
  `docker exec ${C} true | tail -f x`,
  `docker exec ${C} true | grep -r x C:/Users`,
  `docker exec ${C} true | grep -r x`,
  `docker exec ${C} true | grep "" notes.txt`,
  `docker exec ${C} true | grep -e x notes.txt`,
  `docker exec ${C} true | grep -f notes.txt`,
  `docker exec ${C} true | grep --file=notes.txt`,
  `docker exec ${C} true | grep {x,/etc/passwd}`,
  `docker exec ${C} true | grep *`,
  `docker exec ${C} true | grep x ~/notes.txt`,
  `docker exec ${C} true | wc -c notes.txt`,
  `docker exec ${C} true | wc --files0-from=notes.txt`,
  `docker exec ${C} true | cat notes.txt`,
  `docker exec ${C} true | "head" notes.txt`,
  // files, variables and rights of the host given to docker exec
  `docker exec --env-file C:/Users/x/notes.txt ${C} env`,
  `docker exec --env-file=notes.txt ${C} env`,
  `docker exec {--env-file,notes.txt} ${C} env`,
  `docker exec -w /x --env-file notes.txt ${C} env`,
  `docker exec -e USERNAME ${C} env`,
  `docker exec --env USERNAME ${C} env`,
  `docker exec --env=USERNAME ${C} env`,
  `docker exec --privileged ${C} sh`,
  `docker exec -w ~ ${C} ls`,
  // what bash expands on the host before docker starts
  `docker exec ${C} echo $USERNAME`,
  `docker exec ${C} echo "\${PATH}"`,
  `docker exec ${C} echo ~`,
  `docker exec ${C} echo {~,x}`,
  `docker exec ${C} echo a=~/x`,
  `docker exec ${C} echo /c/Users/*`,
  `docker exec ${C} echo ../*`,
  `docker exec ${C} echo .*/*`,
  `docker exec ${C} echo .[.]/*`,
  `docker exec ${C} echo {.,x}./*`,
  `docker exec ${C} echo C:/*`,
  `docker exec ${C} echo $(cat notes.txt)`,
  `docker exec ${C} echo "$(cat notes.txt)"`,
  `docker exec ${C} echo \`cat notes.txt\``,
  `docker exec ${C} echo $'x'`,
  // a second command
  `docker exec ${C} ls ; ls`,
  `docker exec ${C} ls && ls`,
  `docker exec ${C} ls || ls`,
  `docker exec ${C} ls & ls`,
  `docker exec ${C} ls |& cat`,
  `docker exec ${C} ls\nls`,
  `docker exec ${C} cat < notes.txt`,
  `docker exec ${C} ls > notes.txt`,
  `docker exec ${C} cat <(ls)`,
  `docker exec ${C} echo \\" ; cat notes.txt \\"`,
  `docker exec ${C} echo 'a\\' ; cat notes.txt '`,
  `docker exec ${C} echo "a`,
]) test(`refused: ${JSON.stringify(command)}`, () => assert.equal(allowed(command), false));

test("file tools stay in the trial folder", () => {
  let handler;
  guard({ on: (_, f) => (handler = f) });
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), "guard-"));
  try {
    fs.writeFileSync(path.join(cwd, "a.txt"), "");
    const blocked = (p) => !!handler({ toolName: "read", input: { path: p } }, { cwd })?.block;
    for (const p of ["a.txt", "./new/b.txt", path.join(cwd, "a.txt")]) assert.equal(blocked(p), false, p);
    for (const p of ["../x", "/etc/passwd", "C:/Windows/win.ini", "~", "~/notes.txt", "~\\notes.txt", "@~/notes.txt",
      "@/etc/passwd", "@../x", "file:///etc/passwd", ".git/config"]) {
      if (p[1] === ":" && process.platform !== "win32") continue;
      assert.equal(blocked(p), true, p);
    }
  } finally {
    fs.rmSync(cwd, { recursive: true });
  }
});
