# Research: Kafka and event-driven architecture

**Date:** 08.12.2026
**Projects:** 02 (Pulse), 04 (outbox)
**Status:** draft

## Questions

1. What is ISR, and how do `acks`/`min.insync.replicas` affect durability?
2. When do you enable an idempotent producer and transactions?
3. How does rebalancing work, and what is cooperative sticky?
4. What is consumer lag, and how do you read it?
5. Where does exactly-once end?

## Facts

- Kafka is a distributed **log**: records are append-only, read by offset, and ordering is guaranteed only
  within a partition. Source: [Kafka Design](https://kafka.apache.org/documentation/#design).
- **ISR** are replicas that keep up with the leader. `acks=all` waits for acknowledgment from all ISR
  (subject to `min.insync.replicas`). If ISR is smaller than `min.insync.replicas`, the write is rejected.
  Source: [Kafka Design: Replication](https://kafka.apache.org/documentation/#replication).
- `acks=0` — don't wait; `acks=1` — wait for the leader; `acks=all` — wait for ISR.
  Source: [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs_acks).
- Idempotent producer: `enable.idempotence=true`, `acks=all`, `retries>0`,
  `max.in.flight.requests.per.connection<=5`; gives deduplication at the producer session level.
  Source: [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs_enable.idempotence).
- Transactions: `transactional.id`, `initTransactions`, `beginTransaction`, `sendOffsetsToTransaction`,
  `commitTransaction`; a consumer with `isolation.level=read_committed` doesn't see uncommitted records.
  Source: [Kafka Transactions](https://kafka.apache.org/documentation/#transactions).
- Exactly-once in Kafka is limited to the Kafka transaction; an external system needs an idempotent sink.
- Rebalance: eager (stop-the-world) vs cooperative sticky (incremental); static membership
  (`group.instance.id`) reduces rebalances on restarts. Source:
  [Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs).
- `max.poll.interval.ms` is how long a consumer can go without calling `poll`; exceeding it triggers a rebalance.
  `session.timeout.ms` is the heartbeat timeout.
- **Consumer lag** = log-end-offset - committed offset; computed per partition.
  Source: [Kafka Consumer](https://kafka.apache.org/documentation/#consumerapi).
- Schema registry stores contracts (Avro/Protobuf/JSON Schema) and checks compatibility.
  Source: [Confluent Schema Registry](https://docs.confluent.io/platform/current/schema-registry/index.html).
- `PollRecords(ctx, N)` in franz-go limits the batch; in the Java client it's `max.poll.records`.
  Source: [franz-go kgo](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo#Client.PollRecords).

## Mental models

- **A partition is the unit of ordering and parallelism.** More partitions mean more parallelism, but more
  overhead and less flexibility when changing.
- **`acks` is a durability vs latency trade-off.** `all` isn't free; without `min.insync.replicas`,
  it doesn't guarantee a write to a sufficient number of replicas.
- **Exactly-once is a property of the chain.** A Kafka transaction + an idempotent sink; otherwise there will be a duplicate.
- **Lag is not an error, it's a signal.** It grows both with slow processing and when the consumer stops.

## Implications for 02 Pulse

- Add ISR, `acks`, `min.insync.replicas`, idempotent producer, transactions to §3.2.
- Add `PollRecords(ctx, N)` instead of "MaxPollRecords" to §3.4; explain `max.poll.interval.ms`.
- Add rebalancing: eager vs cooperative, static membership.
- Add consumer lag and `read_committed`.
- Add schema registry and compatibility.

## Misconceptions

- "`acks=all` guarantees exactly-once." No, only a write to ISR.
- "An idempotent producer fixes consumer duplicates." No, only within the producer session.
- "Kafka guarantees ordering in a topic." No, only in a partition.
- "Lag always means the consumer is broken." No, it can be slow processing.
- "`max.poll.records` is a franz-go setting." In franz-go it's the `PollRecords` argument.

## Sources

- [Kafka Documentation](https://kafka.apache.org/documentation/)
- [Kafka Design](https://kafka.apache.org/documentation/#design)
- [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs)
- [Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs)
- [Kafka Transactions](https://kafka.apache.org/documentation/#transactions)
- [franz-go kgo](https://pkg.go.dev/github.com/twmb/franz-go/pkg/kgo)
- [Confluent Schema Registry](https://docs.confluent.io/platform/current/schema-registry/index.html)
