#!/usr/bin/env python3

import os
import subprocess
import sys
import shlex
import platform
from pathlib import Path
from types import FunctionType
from typing import List, Tuple, Dict, Optional

USER = os.environ["USER"]
DEVICE = platform.node()

# Color codes

class Color:
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    RESET = '\033[0m'

# Builtin functions

def builtin_exit(args: List[str]) -> None:
    code = args[0] if args else 0
    raise SystemExit(code)

def builtin_cd(args: List[str]) -> int:
    try:
        target = args[0] if args else os.path.expanduser("~")
        os.chdir(os.path.expanduser(os.path.expandvars(target)))
        return 0
    except Exception as e:
        print(f"cd: {e}", file=sys.stderr)
        return 1

def builtin_pwd(_: List[str]) -> int:
    try:
        print(os.getcwd(), file=sys.stdout)
        return 0
    except Exception as e:
        print(f"pwd: {e}", file=sys.stderr)
        return 1

# Dispatch table (similar to Bash)

builtins: Dict[str, FunctionType] = {
    "exit": builtin_exit,
    "pwd": builtin_pwd,
    "cd": builtin_cd
}

# Core logic

def lexical_analysis(shell_input: str):
    if len(shell_input) == 0:
        return 0
    tokens: List[str] = shlex.split(shell_input)

    cmd_segments = split_pipeline(tokens)

    return run_pipeline(cmd_segments)

def split_pipeline(tokens: List[str]) -> List[List[str]]:
    segments: List[List[str]] = [[]]

    for t in tokens:
        if t == "|":
            segments.append([])
        else:
            segments[-1].append(t)
    return segments

def run_pipeline(cmd_segments: List[List[str]]):
    N = len(cmd_segments)
    P = N - 1

    if cmd_segments[0][0] in builtins:
        return run_command(cmd_segments[0], builtin=True)
    else:
        stdout, stderr, args, return_code = run_command(cmd_segments[0])
        if stderr:
            print(f"'{args}: {stderr}'")
            return return_code
        if len(cmd_segments) == 1:
            if stdout:
                print(stdout)
            return 0
            
    
def run_command(args: List[str], stdin=None, stdout=None, builtin: bool=False):

        if builtin:
            return builtins[args[0]](args[1:])
        else:
            ps = subprocess.Popen(args, stdin=stdin, stdout=stdout)
            out, err = ps.communicate()
            return (out, err, ps.args, ps.returncode)

def main():    

    last_rc = 0
    while True:
        try:
            PROMPT = f"(pysh){Color.MAGENTA}{USER}@{DEVICE}{Color.RESET}:{Color.CYAN}{os.getcwd()}{Color.RESET}$ "
            shell_input = input(PROMPT)
        except EOFError:
            print()  # newline on Ctrl-D
            break
        if not shell_input.strip():
            continue
        rc = lexical_analysis(shell_input)
        last_rc = rc
        os.environ["?"] = str(last_rc)

if __name__ == "__main__":
    main()