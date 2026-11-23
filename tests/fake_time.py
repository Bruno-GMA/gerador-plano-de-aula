#!/usr/bin/env python3
"""Falso /usr/bin/time -v -o ARQUIVO CMD...: grava o relatório no arquivo e executa CMD."""
import subprocess
import sys

args = sys.argv[1:]
report = args[args.index("-o") + 1]
cmd = args[args.index("-o") + 2:]
proc = subprocess.run(cmd)
with open(report, "w") as f:
    f.write("\tCommand being timed: \"fake\"\n\tMaximum resident set size (kbytes): 2621440\n\tExit status: %d\n" % proc.returncode)
sys.exit(proc.returncode)
