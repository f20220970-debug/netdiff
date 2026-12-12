# netdiff

Semantic diff and bisect for SPICE netlists. `git diff` on a netlist shows every reformatted line as a change, and a renamed net turns into twenty edited lines. netdiff reports what changed in the circuit:

```
$ netdiff amp_v1.cir amp_v2.cir
  net vout renamed to out
  C1 renamed to Cload
  R1: 10k -> 4.7k
  M1: w 2u -> 4u
  + R9 out 0 100k
  + .tran 1n 1u
  - .op
```

Reformatting, comments, case, element order and number spelling (`10k` or `10000`, `180n` or `0.18u`) report no change.

## Change detection

The order matters (`netdiff/diff.py`):

1. **Net renames.** A net counts as renamed when every terminal that was on net `a` is now on net `b`, `a` is gone, and `b` is new. That's reported once, instead of as a rewire of each element on the net. If `a` still exists, a moved terminal is reported as a rewire.
2. **Element renames.** A removed and an added element with the same type, nodes, value and parameters are the same part under a new name.
3. **Element by element:** value changes with SI units, parameter changes (`W`, `L`, `IS`), rewired terminals and type changes.
4. Additions, removals and dot-command changes.

Elements inside a `.subckt` are scoped as `inv/M1`, so a change inside a subcircuit is reported where it happened.

## Git integration

```bash
netdiff install           # sets diff.netdiff.command and adds .gitattributes for .cir, .sp, .spi, .net
git diff HEAD~3 -- amp.cir
netdiff log amp.cir       # semantic change log, one entry per commit
```

## Bisect

When a spec breaks somewhere in the history, `netdiff bisect` finds the commit:

```bash
netdiff bisect amp.cir --good v1.0 --bad HEAD --check "python check_gain.py {file}"
```

- **Smaller search.** It only visits commits that changed the netlist, not the whole history.
- **No checkout.** Each candidate version is written to a temp file and passed to the check, so the working tree isn't touched.
- **Check command.** It exits 0 for good and non-zero for bad, so it can run a simulator, a measurement script or [spicelint](https://github.com/f20220970-debug/spicelint).

The test fixture builds 64 commits, with 32 netlist changes between unrelated commits, and breaks the spec at change 21. Bisect finds that commit in 5 checks, against the 6 that plain `git bisect` needs over all 64 commits. It then prints the semantic diff of the breaking commit.

## Tests

```bash
pip install -e ".[dev]"
pytest -q
```

11 tests cover each change type, formatting-only edits, subcircuit scoping, bisect through a Python checker and through a shell command, and a real `git diff` run through the installed driver.
