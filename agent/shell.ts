// Which shell commands the agent may run: `docker exec` on the trial container, optionally piped through
// tail/head/grep/wc reading only the pipe. The command is read the way bash reads it, and whatever bash would
// expand on the host (variables, ~, wildcards leaving the project) is refused.
// This is a filter, not a sandbox: see "Safety" in the README.

type Word = { text: string; glob: boolean; brace: boolean; tilde: boolean };

const CONTAINER = "\0"; // stands for $BANC_CONTENEUR in a word

// The pipeline as lists of words, or null when it holds anything else than words, pipes and 2>&1.
function parse(command: string): Word[][] | null {
  if (/[\r\n\0]/.test(command)) return null;
  const pipeline: Word[][] = [[]];
  let word: Word | null = null;
  let quote = "";
  const add = (text: string) => {
    word ??= { text: "", glob: false, brace: false, tilde: false };
    word.text += text;
    return word;
  };
  const end = () => {
    if (word) pipeline[pipeline.length - 1].push(word);
    word = null;
  };
  for (let i = 0; i < command.length; i++) {
    const c = command[i];
    if (quote === "'") {
      if (c === "'") quote = "";
      else add(c);
    } else if (c === "\\") {
      const next = command[++i];
      if (next === undefined) return null;
      add(quote && !'$`"\\'.includes(next) ? c + next : next);
    } else if (c === "`") {
      return null;
    } else if (c === "$") {
      const name = /^\$(?:BANC_CONTENEUR(?![A-Za-z0-9_])|\{BANC_CONTENEUR\})/.exec(command.slice(i));
      if (name) {
        add(CONTAINER);
        i += name[0].length - 1;
      } else if (/[A-Za-z0-9_{([*@#?$!-]/.test(command[i + 1] ?? "") || (!quote && /["']/.test(command[i + 1] ?? ""))) {
        return null;
      } else add(c);
    } else if (quote) {
      if (c === '"') quote = "";
      else add(c);
    } else if (c === "'" || c === '"') {
      quote = c;
      add("");
    } else if (c === " " || c === "\t") {
      end();
    } else if (c === "|") {
      end();
      pipeline.push([]);
    } else if (!word && /^2>&1(?=[ \t|]|$)/.test(command.slice(i))) {
      i += 3;
    } else if (";&<>()".includes(c)) {
      return null;
    } else {
      if (c === "~" && (!word || /[=:,{]$/.test((word as Word).text))) add("").tilde = true;
      if ("*?[".includes(c)) add("").glob = true;
      if (c === "{") add("").brace = true;
      add(c);
    }
  }
  if (quote) return null;
  end();
  return pipeline;
}

const plain = (w: Word) => !w.glob && !w.brace && !w.tilde;

// docker exec [-i] [-t] [-w folder] [-e NAME=value] [-u user] "$BANC_CONTENEUR" command...
// Not --env-file (reads a host file), -e NAME (host variable) or --privileged.
function dockerExec(words: Word[]): boolean {
  if (words[0]?.text !== "docker" || words[1]?.text !== "exec") return false;
  let i = 2;
  for (; words[i]?.text.startsWith("-"); i++) {
    const option = words[i].text;
    if (!plain(words[i])) return false;
    if (/^(-i|-t|-it|-ti|--interactive|--tty)$/.test(option)) continue;
    if (/^--(workdir|user)=./.test(option) || /^--env=\w+=/.test(option)) continue;
    const value = words[++i];
    if (!value || !plain(value)) return false;
    if (/^(-w|--workdir|-u|--user)$/.test(option)) continue;
    if (/^(-e|--env)$/.test(option) && /^\w+=/.test(value.text)) continue;
    return false;
  }
  if (words[i]?.text !== CONTAINER || !words[i + 1]) return false;
  // The container's own command: free, except what bash would first look up on the host.
  return words.slice(i + 1).every((w) => {
    if (w.tilde || (w.glob && w.brace)) return false;
    // A wildcard may only list the project: no absolute path, no "..", no ".*" (which matches "..").
    const parts = w.text.split(/[/\\=]/);
    return !w.glob || !(/^[/\\]|:/.test(w.text) || parts.some((x) => x === ".." || /^\.+[*?[]/.test(x)));
  });
}

// tail, head, grep and wc with options and, for grep, one pattern: never a file name.
function filter(words: Word[]): boolean {
  if (!words.length || !words.every(plain)) return false;
  const [name, ...args] = words.map((w) => w.text);
  if (name === "wc") return args.every((a) => /^(-[clmwL]+|--(bytes|chars|lines|words|max-line-length))$/.test(a));
  if (name === "head" || name === "tail") {
    for (let i = 0; i < args.length; i++) {
      if (/^(-\d+|-[nc][+-]?\d+|--(lines|bytes)=[+-]?\d+|-q)$/.test(args[i])) continue;
      if (/^(-n|-c|--lines|--bytes)$/.test(args[i]) && /^[+-]?\d+$/.test(args[++i] ?? "")) continue;
      return false;
    }
    return true;
  }
  if (name !== "grep") return false;
  let patterns = 0;
  let positional = 0;
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === "--") {
      positional += args.length - i - 1;
      break;
    }
    if (!a.startsWith("-")) positional++;
    else if (/^-[abchHilnoqsvwxEFGPyz]*e$/.test(a) || a === "--regexp") {
      if (args[++i] === undefined) return false;
      patterns++;
    } else if (/^--regexp=/.test(a)) patterns++;
    else if (/^-[abchHilnoqsvwxEFGPyz]*[ABCm]$/.test(a)) {
      if (!/^\d+$/.test(args[++i] ?? "")) return false;
    } else if (
      !/^-[abchHilnoqsvwxEFGPyz]+([ABCm]?\d+)?$|^-([ABCm]?\d+)$/.test(a) &&
      !/^--(colou?r(=\w+)?|ignore-case|line-number|invert-match|count|extended-regexp|fixed-strings|perl-regexp|only-matching|word-regexp|line-regexp|line-buffered|(after-|before-)?context=\d+|max-count=\d+)$/.test(a)
    ) return false;
  }
  return patterns + positional >= 1 && positional <= (patterns ? 0 : 1);
}

export function allowed(command: string): boolean {
  const pipeline = parse(command);
  return !!pipeline && dockerExec(pipeline[0]) && pipeline.slice(1).every(filter);
}
