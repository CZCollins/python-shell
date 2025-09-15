#!/usr/bin/env python3

import os
import subprocess as sp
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
        print(f"pwd: {e}", file=sys.stderr)
        return 1

def builtin_pwd(_: List[str]) -> int:
    try:
        print(os.getcwd())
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

def lexical_analysis(shell_input: str) -> List[List[str]]:
    tokens: List[str] = shlex.split(shell_input)

    cmd_segments: List[List[str]] = split_pipeline(tokens)

    return cmd_segments

def split_pipeline(tokens: List[str]) -> List[List[str]]:
    segments: List[List[str]] = [[]]

    for t in tokens:
        if t == "|":
            segments.append([])
        else:
            segments[-1].append(t)
    return segments

def run_pipeline(shell_input: str):
    if len(shell_input) == 0:
        return 0

    processes = []
    prev_process = None

    cmd_segments: List[List[str]] = lexical_analysis(shell_input)

    for i, argv in enumerate(cmd_segments):
        try:
            if argv[0] in builtins and len(cmd_segments) > 1:
                print(f"{Color.RED}[ERROR]{Color.RESET} {argv}: Piping with built-in commands is currently not supported.")
                return 1
            elif argv[0] in builtins and len(cmd_segments) == 1:
                return builtins[argv[0]](argv[1:])
            
            # Open process
            process = sp.Popen(
                argv, # Supplying args
                stdin=prev_process.stdout if prev_process else None, # Pipe in previous processes stdout if exists
                stdout=sp.PIPE if i < len(cmd_segments) - 1 else None, # Pipe stdout if not the last process
            )

            if prev_process and prev_process.stdout: # Check if prev exists and has stdout
                prev_process.stdout.close() # Close the stdout
            processes.append(process) # Append to list of processes in pipeline
            prev_process = process # Assign this new process as previous
        except Exception as e:
            print(f"{argv}: {e}")
            return 1
    out, err = processes[-1].communicate() # Get stdout of last process

    for p in processes[:-1]: # Wait the previous children to prevent zombies in process table
        p.wait()
    
    if err:
        print(f"'{processes[-1].args}: {err}'", file=sys.stderr)
        return processes[-1].returncode
    
    if out:
        print(out)
        return 0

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
        rc = run_pipeline(shell_input)
        last_rc = rc
        os.environ["?"] = str(last_rc)

if __name__ == "__main__":
    main()