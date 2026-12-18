# Research: Go, runtime, and memory

**Date:** 08.12.2026
**Projects:** 01 (basics), 05 (performance)
**Status:** draft
**Go version:** 1.27.4 (10.11.2026), see `https://go.dev/doc/devel/release`.

## Questions

1. Where do Go values live and when does GC kick in?
2. What is the GMP model and what does `GOMAXPROCS` actually set?
3. How do `GOGC` and `GOMEMLIMIT` affect CPU/memory?
4. What does the memory model guarantee, and how do you catch data races?
5. Which `context` and `errors` patterns are needed in project 01?
6. Which `net/http` and `database/sql`/`pgx` settings are mandatory?

## Facts

### Memory and GC

- Go uses a **tracing mark-sweep GC**; GC does not move objects (non-moving).
  Source: [A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide).
- Values whose lifetime is unknown to the compiler **escape to the heap**; others can live on the stack.
  Escape analysis is a function of context and compiler, not a "language rule".
  Source: GC Guide, "Where Go Values Live" section.
- The GC cycle consists of mark/sweep/off phases; during mark, GC runs concurrently with the application.
  Source: GC Guide, "The GC cycle", "Latency".
- `GOGC` sets the target heap growth: `Target heap = Live heap + (Live heap + roots) * GOGC / 100`.
  Doubling `GOGC` roughly doubles memory overhead and roughly halves GC CPU.
  Source: GC Guide, "GOGC".
- `GOMEMLIMIT` is a **soft** limit on runtime memory; it does not guarantee the absence of OOM and can
  cause thrashing if set too low. For a container, it is recommended to leave 5–10% headroom.
  Source: GC Guide, "Memory limit".
- During the mark phase, GC may take about 25% of CPU; with a memory limit there is a cap of about 50% CPU
  to avoid thrashing. Source: GC Guide, "Latency", "Memory limit".
- `runtime.AddCleanup`, `weak.Pointer`, and `runtime.SetFinalizer` let you react to an object's death,
  but these are low-level tools; files/sockets need an explicit `Close`.
  Source: GC Guide, "Finalizers, cleanups, and weak pointers".

### GMP and the scheduler

- G is a goroutine, M is an OS thread, P is a processor with a local queue. `GOMAXPROCS` sets the number of P,
  not the number of goroutines. Source: [runtime package](https://pkg.go.dev/runtime),
  [runtime/proc.go](https://github.com/golang/go/blob/master/src/runtime/proc.go).
- The scheduler uses work-stealing: an idle P takes work from other Ps.
  Source: `runtime/proc.go` (scheduler comments), [runtime package](https://pkg.go.dev/runtime).
- Network operations go to the netpoller; a blocking syscall can create a new M.
  Source: `runtime/proc.go`, `runtime/netpoll.go`.

### Memory model and races

- The Go memory model defines **happens-before**: without synchronization, concurrent access to memory
  where at least one operation is a write is a data race. Source: [Go Memory Model](https://go.dev/ref/mem).
- `sync/atomic` and channels establish happens-before; `-race` catches data races during tests.
  Source: [Go Memory Model](https://go.dev/ref/mem), [Race Detector](https://go.dev/doc/articles/race_detector).

### Context

- `context.Context` carries cancellation, a deadline, and request-scoped values; values are the exception, not DI.
  Source: [context package](https://pkg.go.dev/context).
- `WithCancelCause`, `Cause`, `WithoutCancel`, `AfterFunc` appeared in Go 1.21+ and are useful for
  controlled cancellation. Source: [context package](https://pkg.go.dev/context).

### Errors

- An error is a value. `%w` creates a chain, `errors.Is/As` inspect it, `errors.Join` combines errors.
  Source: [errors package](https://pkg.go.dev/errors), [Go blog: Working with Errors](https://go.dev/blog/error-handling-and-go).

### `log/slog`

- `slog` appeared in Go 1.21 as a structured logger from the stdlib: `Logger` + `Handler`.
  Source: [log/slog](https://pkg.go.dev/log/slog), [Go 1.21 release notes](https://go.dev/doc/go1.21).
- `Logger` has `Debug/Info/Warn/Error`, `Log`, `LogAttrs`, `*Context` variants, `With`,
  `WithGroup`, `Enabled`, `Handler`. Source: [log/slog#Logger](https://pkg.go.dev/log/slog#Logger).
- `Handler` has four methods: `Enabled`, `Handle`, `WithAttrs`, `WithGroup`. `Record` stores
  `Time`, `Message`, `Level`, `PC`, and attributes; there is no logging method name in `Record`.
  Source: [log/slog#Handler](https://pkg.go.dev/log/slog#Handler), [log/slog#Record](https://pkg.go.dev/log/slog#Record).
- `HandlerOptions` sets `Level`, `AddSource`, `ReplaceAttr`; `NewJSONHandler`/`NewTextHandler`
  cover most cases. `LogValuer` lets you represent a value customarily (redaction).
  Source: [log/slog#HandlerOptions](https://pkg.go.dev/log/slog#HandlerOptions), [log/slog#LogValuer](https://pkg.go.dev/log/slog#LogValuer).
- `LevelDebug=-4`, `LevelInfo=0`, `LevelWarn=4`, `LevelError=8`; `LevelVar` changes the level on the fly.
  Source: [log/slog#Level](https://pkg.go.dev/log/slog#Level), [log/slog#LevelVar](https://pkg.go.dev/log/slog#LevelVar).

### HTTP and SQL pool

- `http.Server` requires explicit timeouts: `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`,
  `IdleTimeout`, `MaxHeaderBytes`; `Shutdown` waits for in-flight requests.
  Source: [net/http package](https://pkg.go.dev/net/http#Server).
- The `database/sql` pool is configured with `SetMaxOpenConns`, `SetMaxIdleConns`, `SetConnMaxLifetime`,
  `SetConnMaxIdleTime`. Source: [database/sql](https://pkg.go.dev/database/sql#DB).
- `pgxpool` has its own `MaxConns`, `MinConns`, `MaxConnLifetime`, `MaxConnIdleTime`,
  `HealthCheckPeriod`. Source: [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool#Config).

## Mental models

- **Stack vs heap:** the stack is fast and freed automatically; the heap is for values that
  outlive the function or whose size is unknown. Escape analysis is not "optimization for optimization's sake",
  but an explanation of why allocations appear.
- **GC is not free:** it's a CPU ↔ memory trade-off. `GOGC` moves the point, `GOMEMLIMIT` sets
  an upper bound, but doesn't eliminate GC.
- **GMP:** P is the "right to execute Go code", M is an OS thread, G is a task. A blocking syscall frees P,
  so thousands of goroutines don't equal thousands of threads.
- **Context:** it's a cancellation tree, not a bag for dependencies.
- **Errors:** sentinel for expected outcomes, wrap for context, typed for details.

## Implications for projects

### 01 TaskFlow

- Explain why `context` is the first argument and why `context.Background()` in a handler breaks cancellation.
- Show three levels of errors and an HTTP mapping table.
- Add connection pool settings to §3.4: `MaxConns`, `MaxConnLifetime`, `MaxConnIdleTime`.
- In §3.2 explain server timeouts and that `WriteTimeout` breaks long streaming.
- In §3.10 explain `slog`: `Logger` methods, the `Handler` contract, `Record`, a custom handler.
- In §3.5 add `-race`, `t.Cleanup`, table-driven, `httptest`, testcontainers.

### 05 Beacon

- Go deeper on GC: `GOGC`, `GOMEMLIMIT`, `runtime/metrics`, `debug.SetGCPercent`, `debug.SetMemoryLimit`.
- Add pprof labels, `runtime/trace`, `go tool trace`, `GODEBUG=gctrace=1`.
- Explain that `GOMEMLIMIT` is a soft limit, not a replacement for cgroups.

## Misconceptions

- "`GOMAXPROCS` is the number of goroutines." No, it's the number of P.
- "`GOMEMLIMIT` is a hard limit." No, it's soft; OOM is still possible.
- "GC stops the whole world." In Go, GC is mostly concurrent; there are short STW pauses.
- "`runtime.GC()` makes collection deterministic." No, it only starts a cycle.
- "A channel is a queue with a delivery guarantee." No, a channel doesn't survive restarts and doesn't provide at-least-once.
- "Context can be used for DI." No, that's an anti-pattern.

## Open questions

- How does Green Tea GC affect latency/throughput in Go 1.27? A separate check against the release notes is needed.
- Which `runtime/metrics` metrics are most useful for the SLO in project 05?
- Should the course touch on `arena`/`unique`/`weak`, or is `AddCleanup` enough?

## Sources

- [A Guide to the Go Garbage Collector](https://go.dev/doc/gc-guide)
- [Go Memory Model](https://go.dev/ref/mem)
- [runtime package](https://pkg.go.dev/runtime)
- [runtime/proc.go](https://github.com/golang/go/blob/master/src/runtime/proc.go)
- [context package](https://pkg.go.dev/context)
- [errors package](https://pkg.go.dev/errors)
- [net/http package](https://pkg.go.dev/net/http)
- [log/slog](https://pkg.go.dev/log/slog)
- [Structured Logging with slog](https://go.dev/blog/slog)
- [Go 1.21 release notes](https://go.dev/doc/go1.21)
- [database/sql](https://pkg.go.dev/database/sql)
- [pgxpool](https://pkg.go.dev/github.com/jackc/pgx/v5/pgxpool)
- [Go 1.27 release notes](https://go.dev/doc/go1.27)
