# ttlab

A TLA+ model checker. It is the checking core of [ttla](https://github.com/voiys/tiger-tla) 0.16.0, rewritten in [Blood](https://github.com/anomalyco/blood).

Across 171 models from ttla's speed tests, it gives the same results in well under half the CPU time: 11.5 s instead of 30.8 s. On the four of them where ttla counts states differently from TLC, ttlab matches TLC.

## Build and run

You need Blood 0.0.19 and Python 3. It has only been built and tested on macOS with Apple silicon.

```sh
./build.sh                          # makes ./ttlab
./ttlab Spec.tla                    # reads Spec.cfg
./ttlab -config Other.cfg Spec.tla
./ttlab -json Spec.tla              # one line of JSON
```

`build.sh` turns on full optimization and gives the program a 1 GB stack, which deeply recursive specs need. A plain `blood build` works too, but is slower and gives up on such specs sooner.

The options and exit codes are ttla's. The JSON line has the same fields, without `outdegree`, `error_code` and `hints`.

| Exit code | Meaning |
|---:|---|
| 0 | no error found |
| 10 | an ASSUME is false |
| 11 | deadlock |
| 12 | an invariant is violated |
| 13 | a temporal or action property is violated |
| 14 | an `Assert` failed |
| 75, 76, 255 | the spec could not be evaluated |
| 77 | a property is true of every behavior |
| 150 | the spec could not be parsed |
| 151 | the configuration is wrong |

### Faster build

A profile-guided build is about 9% faster. Run some models of your own with the first binary below, then rebuild from the profile:

```sh
./build.sh /tmp/ttlab-learn --opt 3 --lto thin --pgo generate=/tmp/runs
LLVM_PROFILE_FILE=/tmp/runs/%c%p.profraw /tmp/ttlab-learn Spec.tla
xcrun llvm-profdata merge -o /tmp/runs.profdata /tmp/runs/*.profraw
./build.sh ttlab --opt 3 --lto thin --pgo use=/tmp/runs.profdata
```

## What it checks

Everything a TLC configuration file can ask for: invariants, deadlock, temporal properties with weak and strong fairness, action properties, constraints, SYMMETRY, VIEW, ALIAS, POSTCONDITION and assumptions. The standard modules and the community modules are built in.

These parts of ttla are not here:

- simulation, checkpoints, state graph dumps, trace files and `-DTLA-Library`
- the GPU and symbolic checkers, the PlusCal translator, the language server, the MCP server and the debugger

## Speed

CPU time on one core of an Apple M5 Pro, ttla and ttlab taking turns, best of three runs:

| | Models | ttla | ttlab | Faster, total time | Faster, average model |
|---|---:|---:|---:|---:|---:|
| All models | 171 | 30.8 s | 11.5 s | 2.7x | 2.7x |
| Models that take ttla 20 ms or more | 73 | 30.2 s | 11.2 s | 2.7x | 3.7x |
| All models, built with a profile | 171 | 30.5 s | 10.5 s | 2.9x | 2.9x |

- The other models are small and mostly measure startup time.
- Seven short models are slower than in ttla. The worst are Barriers (120 ms instead of 36), MCVoting (27 instead of 13) and GameOfLife (23 instead of 13).
- Memory: adding up the peak for each of the 171 models gives 2.7 GB for ttlab and 4.7 GB for ttla. The model with the most states takes 349 MB instead of 410. Seven models still take more than in ttla, including MCNanoMedium (133 MB instead of 68) and FastPaxos (70 instead of 18), mostly because of what ttlab remembers about steps, and MCBoulanger (216 instead of 213).
- The profile was recorded on 159 of the 171 models, which make up nearly all of the time. Expect less from it on other specs.
- 21 of the models stop at a violation. Both programs report the same violation at the same depth, though state counts at that point can differ.
- One model from ttla's speed tests is left out. EWD998ChanTrace reads a recorded trace that ttla's repository does not include. With the recording from tlaplus/examples ttla takes 17 s and ttlab 0.01 s, with the same 659 states.

### Several workers

Pass `-workers N` or `-workers auto` to use several threads. The default is 1.

Wall time in ms, best of three runs on an Apple M5 Pro with 18 cores, against ttla 0.16.0:

| Model | ttla 1 | ttla 6 | ttla 18 | ttlab 1 | ttlab 6 | ttlab 18 |
|---|---:|---:|---:|---:|---:|---:|
| MCBoulanger | 2293 | 490 | 228 | 1693 | 585 | 342 |
| SlushMedium | 2704 | 596 | 269 | 1224 | 480 | 297 |
| MCKVSSafetySmall | 1375 | 321 | 157 | 451 | 196 | 129 |
| MultiPaxos_MC_small | 778 | 201 | 136 | 240 | 164 | 178 |
| MCNanoMedium | 1003 | 316 | 306 | 938 | 892 | 880 |
| FastPaxos | 984 | 197 | 127 | 407 | 437 | 422 |
| MCCheckpointCoordination | 1436 | 381 | 230 | 590 | 670 | 651 |

- Workers help where the trees answer nearly everything. With 18 workers, MCBoulanger finishes 5x sooner than with one, SlushMedium 4x, and MCKVSSafetySmall 3.5x.
- Where many steps still need the evaluator (the last three rows), workers do not help. With 18 workers, ttla is 3 to 4 times faster than ttlab there.
- ttlab measures as it goes and stays on one worker while that is faster. Across the 171 models, the most any lost with 18 workers was about 120 ms (MCCheckpointCoordination).
- Models with temporal properties, operators such as `TLCSet`, `TLCGet` and `RandomElement`, or a `VIEW` that does more than select variables always use one worker.
- More workers take more memory. With 18, MCBoulanger peaks at 296 MB instead of 216, and SlushMedium at 481 MB instead of 365.
- The states, counts and verdict match one worker, except that a run that stops at a violation can report different state counts and, rarely, another violating state at the same depth.

## How it works

1. A spec is parsed and lowered to a small tree of operations. One exact evaluator runs that tree and defines what every spec means.
2. A state is packed into a few machine words, one group of bits for each part of a variable.
3. While the evaluator computes a step, it notes which bits it reads. The result goes into a decision tree over those bits.
4. The next state with the same bits gets its successors from the tree, without evaluating anything. `kern.blood` runs this loop.
5. Anything the trees cannot hold goes back to the evaluator.
6. With several workers, each level of the search is split into pieces so workers can follow the trees on their own. States the trees cannot answer go to one thread running the evaluator, and new states are numbered in the same order as with one worker.

`--no-memo` turns the trees off, which is slow but useful for testing. `--stats` shows how often they helped.

| Files | Job |
|---|---|
| `lex`, `parse`, `scope`, `cfg`, `bundled` | read the spec, its modules and its configuration |
| `lower`, `ir`, `plan` | turn definitions into operations and decide what to check |
| `eval`, `prim`, `val`, `sets`, `graphs` | the exact evaluator, built-in operators and values |
| `act`, `pair`, `tree`, `kern`, `crew`, `run` | steps, decision trees and the search |
| `sym`, `live`, `trace` | symmetry, temporal properties and counterexamples |

## Known differences from TLC

Where ttla and TLC disagree, ttlab follows TLC. These cases still differ from TLC:

- Functions over infinite sets can be applied, but not stored in a record, compared or kept in a state.
- An error in a part of a formula that did not decide the result can go unreported.
- A run that stops at an error can report different state counts, or a different violating state at the same depth.
- An error inside a temporal formula ends with 75, as in ttla. TLC ends with 255.
- A safety property that needs more than one state can be missed when a VIEW is set. ttla misses it too.
- `CHOOSE` over strings can pick a different element when a name in the spec has the same text as one of the strings.
- A set of consecutive integers is printed as `{1, 2, 3}`, even where the spec says `1..3`.
- In a counterexample, long values are printed on one line. A counterexample to a temporal property can be longer than TLC's.
- `IOExec` and the other operators that start programs are missing.
- Recursion stops at about 32,000 nested calls. TLC stops much earlier, ttla later.
- An expression with a prime inside another prime is refused even where TLC ignores it because it is never used.
- `ChiSquare` and the few other operators that exist only in TLC's Java code are missing.

## License

MITNC-1.0, the same as ttla. See `LICENSE`, and `NOTICE` for the bundled TLA+ modules.
