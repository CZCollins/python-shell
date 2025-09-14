#!/usr/bin/env python3
import os
import sys
import shlex
import glob
import signal
import subprocess
from pathlib import Path
from typing import List, Tuple, Optional

PROMPT = "pysh> "

# ---- Builtins ----
def builtin_cd(args: List[str]) -> int:
    try:
        target = args[0] if args else os.path.expanduser("~")
        os.chdir(os.path.expanduser(os.path.expandvars(target)))
        return 0
    except Exception as e:
        print(f"cd: {e}", file=sys.stderr)
        return 1

def builtin_pwd(_: List[str]) -> int:
    print(os.getcwd())
    return 0

def builtin_exit(args: List[str]) -> int:
    code = int(args[0]) if args else 0
    raise SystemExit(code)

BUILTINS = {
    "cd": builtin_cd,
    "pwd": builtin_pwd,
    "exit": builtin_exit,
}

# ---- Parsing helpers ----
def expand_env_and_home(token: str) -> str:
    return os.path.expanduser(os.path.expandvars(token))

def apply_glob(tokens: List[str]) -> List[str]:
    out: List[str] = []
    for t in tokens:
        matches = glob.glob(t)
        out.extend(matches if matches else [t])
    return out

def split_pipeline(cmdline: str) -> List[str]:
    # Split a pipeline into segments while respecting quotes
    # We use shlex to tokenize, then split on literal '|'
    parts: List[List[str]] = [[]]
    for tok in shlex.shlex(cmdline, posix=True):
        shlex_obj = shlex.shlex  # noqa: just to appease linters
    # Simpler: use shlex.split then manually partition by '|'
    toks = shlex.split(cmdline, posix=True)
    segments: List[List[str]] = [[]]
    for t in toks:
        if t == "|":
            segments.append([])
        else:
            segments[-1].append(t)
    return [" ".join(seg) for seg in segments]

def parse_redirections(tokens: List[str]) -> Tuple[List[str], Optional[str], Optional[str], Optional[str]]:
    """
    Returns (argv, stdout_file, stdout_mode, stdin_file)
    stdout_mode: 'w' for '>' or 'a' for '>>'
    """
    argv: List[str] = []
    stdout_file: Optional[str] = None
    stdout_mode: Optional[str] = None
    stdin_file: Optional[str] = None

    it = iter(range(len(tokens)))
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in (">", ">>"):
            if i + 1 >= len(tokens):
                raise ValueError(f"redirection '{t}' missing target")
            stdout_file = expand_env_and_home(tokens[i + 1])
            stdout_mode = "a" if t == ">>" else "w"
            i += 2
            continue
        elif t == "<":
            if i + 1 >= len(tokens):
                raise ValueError("redirection '<' missing source")
            stdin_file = expand_env_and_home(tokens[i + 1])
            i += 2
            continue
        else:
            argv.append(t)
            i += 1

    argv = [expand_env_and_home(a) for a in argv]
    argv = apply_glob(argv)
    return argv, stdout_file, stdout_mode, stdin_file

# ---- Execution ----
def run_command(tokens: List[str], stdin=None, stdout=None) -> int:
    if not tokens:
        return 0

    # Builtin?
    if tokens[0] in BUILTINS:
        return BUILTINS[tokens[0]](tokens[1:])

    # External command
    try:
        proc = subprocess.Popen(tokens, stdin=stdin, stdout=stdout, stderr=subprocess.PIPE)
        _, err = proc.communicate()
        if err:
            # Print stderr only if not redirected by caller
            if stdout is None:
                sys.stderr.buffer.write(err)
        return proc.returncode or 0
    except FileNotFoundError:
        print(f"{tokens[0]}: command not found", file=sys.stderr)
        return 127
    except PermissionError:
        print(f"{tokens[0]}: permission denied", file=sys.stderr)
        return 126
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

def run_pipeline(cmdline: str) -> int:
    stages = split_pipeline(cmdline)
    prev_stdout = None
    procs = []
    rc = 0

    # Build processes with pipes
    for idx, stage in enumerate(stages):
        tokens = shlex.split(stage, posix=True)
        argv, out_file, out_mode, in_file = parse_redirections(tokens)

        # stdin source
        stdin = prev_stdout
        if in_file:
            stdin = open(in_file, "rb")

        # stdout sink
        if idx < len(stages) - 1:
            # pipe to next stage
            p = subprocess.Popen(argv, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE) \
                if argv and argv[0] not in BUILTINS else None
            if p is None:
                # Builtin in middle of pipe: run, capture via pipe emulation
                r, w = os.pipe()
                # run builtin writing into w
                wfh = os.fdopen(w, "wb")
                # emulate stdout for builtin
                saved_stdout = os.dup(1)
                os.dup2(wfh.fileno(), 1)
                rc = run_command(argv)  # will write to fd 1
                os.dup2(saved_stdout, 1)
                os.close(saved_stdout)
                wfh.close()
                prev_stdout = os.fdopen(r, "rb")
            else:
                procs.append(p)
                prev_stdout = p.stdout
        else:
            # last stage: handle redirection/output to terminal or file
            stdout = None
            outf = None
            if out_file:
                outf = open(out_file, out_mode or "w")
                stdout = outf
            # Builtin last
            if argv and argv[0] in BUILTINS:
                # redirect stdout for builtin if needed
                if stdout:
                    saved_stdout = os.dup(1)
                    os.dup2(stdout.fileno(), 1)
                    rc = run_command(argv)
                    os.dup2(saved_stdout, 1)
                    os.close(saved_stdout)
                    stdout.close()
                else:
                    rc = run_command(argv, stdin=stdin)
            else:
                try:
                    p = subprocess.Popen(argv, stdin=stdin, stdout=stdout or None, stderr=subprocess.PIPE)
                    out, err = p.communicate()
                    rc = p.returncode or 0
                    if err and not stdout:
                        sys.stderr.buffer.write(err)
                except FileNotFoundError:
                    print(f"{argv[0]}: command not found", file=sys.stderr)
                    rc = 127
                finally:
                    if stdout:
                        stdout.close()

        # Close any file stdin we opened for this stage
        if in_file and stdin and hasattr(stdin, "close"):
            stdin.close()

    # Wait for all middle-stage processes
    for p in procs:
        p.wait()

    return rc

# ---- Signal handling ----
def handle_sigint(signum, frame):
    # Don’t exit the shell; just print a newline
    print()
signal.signal(signal.SIGINT, handle_sigint)

def repl():
    last_rc = 0
    while True:
        try:
            line = input(PROMPT)
        except EOFError:
            print()  # newline on Ctrl-D
            break
        if not line.strip():
            continue
        rc = run_pipeline(line)
        last_rc = rc
        os.environ["?"] = str(last_rc)

if __name__ == "__main__":
    repl()
