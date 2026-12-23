# ttlab

A TLA+ model checker. It is the checking core of [ttla](https://github.com/voiys/tiger-tla) 0.16.0, rewritten in [Blood](https://github.com/anomalyco/blood).

Across 171 models from ttla's speed tests, it gives the same results in about a third of the CPU time: 10.6 s instead of 30.2 s. On the four of them where ttla counts states differently from TLC, ttlab matches TLC.

## Build and run

You need Blood 0.0.19 and Python 3. It has only been built and tested on macOS with Apple silicon.

```sh
./build.sh                          # makes ./ttlab
./ttlab Spec.tla                    # reads Spec.cfg
./ttlab -config Other.cfg Spec.tla
./ttlab -json Spec.tla              # one line of JSON
```

`build.sh` also gives the program a 1 GB stack, which deeply recursive specs need. A plain `blood build` works too, but gives up on them sooner.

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

A profile-guided build is about 8% faster. Run some models of your own with the first binary below, then rebuild from the profile:

```sh
./build.sh /tmp/ttlab-learn --opt 3 --lto thin --pgo generate=/tmp/runs
LLVM_PROFILE_FILE=/tmp/runs/%c%p.profraw /tmp/ttlab-learn Spec.tla
xcrun llvm-profdata merge -o /tmp/runs.profdata /tmp/runs/*.profraw
./build.sh ttlab --opt 3 --lto thin --pgo use=/tmp/runs.profdata
```

## What it checks

Everything a TLC configuration file can ask for: invariants, deadlock, temporal properties with weak and strong fairness, action properties, constraints, SYMMETRY, VIEW, ALIAS, POSTCONDITION and assumptions. The standard modules and the community modules are built in.

These parts of ttla are not here:

- several workers: `-workers` is accepted, but the search uses one core
- simulation, checkpoints, state graph dumps, trace files and `-DTLA-Library`
- the GPU and symbolic checkers, the PlusCal translator, the language server, the MCP server and the debugger

## Speed

CPU time on one core of an Apple M5 Pro, ttla and ttlab taking turns, best of three runs:

| | Models | ttla | ttlab | Faster, total time | Faster, average model |
|---|---:|---:|---:|---:|---:|
| All models | 171 | 30.2 s | 10.6 s | 2.8x | 2.8x |
| Models that take ttla 20 ms or more | 72 | 29.6 s | 10.3 s | 2.9x | 3.8x |
| All models, built with a profile | 171 | 29.9 s | 9.7 s | 3.1x | 3.0x |

- The other models are small and mostly measure startup time.
- Nine short models are slower than in ttla. The worst are Barriers (119 ms instead of 35), MCVoting (28 instead of 12) and GameOfLife (22 instead of 13).
- Memory is about the same: 436 MB for the largest model, 410 in ttla.
- ttla can use all cores and ttlab cannot. With 18 cores ttla finishes the larger models sooner: MCBoulanger takes it 0.2 s, ttlab needs 1.1 s.
- The profile was recorded on 159 of the 171 models, so expect a little less from it on other specs.

## How it works

1. A spec is parsed and lowered to a small tree of operations. One exact evaluator runs that tree and defines what every spec means.
2. A state is packed into a few machine words, one group of bits for each part of a variable.
3. While the evaluator computes a step, it notes which bits it reads. The result goes into a decision tree over those bits.
4. The next state with the same bits gets its successors from the tree, without evaluating anything. `kern.blood` runs this loop.
5. Anything the trees cannot hold goes back to the evaluator.

`--no-memo` turns the trees off, which is slow but useful for testing. `--stats` shows how often they helped.

| Files | Job |
|---|---|
| `lex`, `parse`, `scope`, `cfg`, `bundled` | read the spec, its modules and its configuration |
| `lower`, `ir`, `plan` | turn definitions into operations and decide what to check |
| `eval`, `prim`, `val`, `sets`, `graphs` | the exact evaluator, built-in operators and values |
| `act`, `pair`, `tree`, `kern`, `run` | steps, decision trees and the search |
| `sym`, `live`, `trace` | symmetry, temporal properties and counterexamples |

## Known differences from TLC

Where ttla and TLC disagree, ttlab follows TLC. These cases still differ from TLC:

- Functions over infinite sets can be applied, but not stored in a record, compared or kept in a state.
- An error in a part of a formula that did not decide the result can go unreported.
- A run that stops at an error can report other state counts, or another violating state of the same depth.
- An error inside a temporal formula ends with 75, as in ttla. TLC ends with 255.
- A safety property that needs more than one state can be missed when a VIEW is set. ttla misses it too.
- `CHOOSE` over strings can pick another element when a name in the spec has the same text as one of the strings.
- In a counterexample, long values are printed on one line. A counterexample to a temporal property can be longer than TLC's.
- `IOExec` and the other operators that start programs are missing.
- Recursion stops at about 32,000 nested calls. TLC stops much earlier, ttla later.

## License

MITNC-1.0, the same as ttla. See `LICENSE`, and `NOTICE` for the bundled TLA+ modules.
