# Roadmap (lean + powerful)

## Milestone 1 — MVP (single file)

-   REPL prompt (e.g., `pysh> `)
-   Builtins: `cd`, `pwd`, `exit`
-   Run external programs (`ls`, `grep`, etc.)
-   Quoting-aware tokenization (`shlex`)
-   Piping: `cmd1 | cmd2 | cmd3`
-   Redirection: `>`, `>>`, `<`
-   Env + home expansion: `$HOME`, `~`

## Milestone 2 — Robustness & UX

-   `2>` (stderr) and `2>&1` redirection
-   Globbing (`*.py`) with `glob`
-   Ctrl-C handling (don’t kill the shell; just stop the current job)
-   Return codes in `$?`
-   Basic errors with helpful messages (command not found, permission denied, etc.)

## Milestone 3 — Nice-to-haves

-   Background jobs: `&`, list/kill jobs
-   Command history + arrow keys (`readline`)
-   `which` builtin; maybe `alias`/`unalias`
-   Config file `~/.pyshrc` (set env vars, prompt, aliases)
-   Tests for parser/executor (pytest)

### What this MVP supports

-   `cd`, `pwd`, `exit`
-   External commands (`ls`, `grep`, `cat`…)
-   Piping: `cat file | grep foo | wc -l`
-   Redirection: `ls > out.txt`, `echo hi >> out.txt`, `wc -l < out.txt`
-   Env/home expansion: `echo $HOME`, `cd ~/projects`
-   Basic Ctrl-C handling (doesn’t kill the shell)

_(It keeps things readable; there are cleaner ways to handle “builtin in middle of pipeline,” but this is good for learning.)_

---

# Next upgrades (quick wins)

-   **stderr redirection**: add `2>` and `2>&1` support in `parse_redirections`.
-   **globbing**: already on — extend with `glob.escape` for safety when needed.
-   **history & completion**:

    ```python
    import readline
    readline.parse_and_bind('tab: complete')
    ```

-   **tests**: Write tests for `split_pipeline`, `parse_redirections`, and a few end-to-end runs via `subprocess` invoking `pysh.py -c "cmd"` (add a `-c` flag).

---
