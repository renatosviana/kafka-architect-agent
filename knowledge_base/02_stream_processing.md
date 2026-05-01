# Stream Processing: Kafka Streams and Apache Flink

## When to Use Stream Processing
Stream processing is appropriate when you need continuous computation over unbounded data: real-time aggregations, joins across streams, anomaly detection, fraud detection, or feeding live dashboards. If your processing can run on a fixed-size batch every N hours, use batch (Spark, dbt) — stream processing adds operational cost.

## Kafka Streams vs Apache Flink — Decision Framework

### Choose Kafka Streams when:
- Your team is JVM-native (Java/Kotlin/Scala)
- Workload is Kafka-to-Kafka (input topics → processing → output topics)
- You want library-style deployment (no separate cluster)
- State requirements are moderate (hundreds of GB per instance)
- You need tight integration with the Kafka ecosystem (exactly-once semantics work natively)

### Choose Flink when:
- You need to process from non-Kafka sources (Pulsar, Kinesis, files, CDC)
- Workload requires complex event-time windowing or pattern detection (CEP)
- State is very large (TB+) — Flink's RocksDB backend with incremental checkpoints scales further
- You want SQL-first development (Flink SQL is more mature than ksqlDB for complex cases)
- Latency requirements are sub-100ms with high throughput

### Choose ksqlDB when:
- Analysts need to write streaming queries without code
- Use cases are simple filters, projections, and joins
- You're already running Confluent Platform

## Critical Concepts

### Event Time vs Processing Time
- **Event time**: when the event actually occurred (in the payload)
- **Processing time**: when your operator sees it
- For correct results in the face of out-of-order data, always window on event time and configure watermarks/grace periods.

### State Stores
Stream processors maintain local state (e.g., for aggregations, joins). This state must be:
- **Recoverable**: backed by a Kafka changelog topic so failed instances can restore
- **Partitioned**: co-partitioned with input topics so each instance owns a key range
- **Bounded**: define retention/TTL or you'll run out of disk

### Exactly-Once Semantics (EOS)
EOS in Kafka Streams uses transactions to make `consume → process → produce` atomic. Cost: ~10-20% throughput overhead. Required for financial/billing pipelines; optional for analytics where at-least-once with idempotent sinks is fine.

### Joins
- **Stream-Stream join**: requires a windowed time bound (e.g., "match orders to payments within 5 minutes")
- **Stream-Table join**: enriches events with reference data (lookups against a KTable backed by a compacted topic)
- **Table-Table join**: maintains a continuously updated materialized view
- All joins require co-partitioning. If your streams aren't keyed the same way, you must repartition first — which costs a network shuffle.

## Common Pitfalls
- **Hot partitions**: if 90% of traffic goes to one key, that one task becomes a bottleneck. Salt keys or use custom partitioners.
- **Unbounded state growth**: aggregations without TTL eventually run out of disk. Always set retention on changelog topics.
- **Ignoring watermarks**: late data silently dropped, leading to incorrect results. Tune grace periods to your data's actual lateness profile.
- **Reprocessing without thought**: resetting offsets to reprocess history will re-emit downstream events. Either make consumers idempotent or use a separate reprocessing topology.

## Reference Pattern: Real-Time Fraud Detection
```
[transactions topic] ─┐
                      ├─→ [Flink job: stream-stream join, 30s window]
[device-events topic] ─┘                ↓
                                  [Score with model]
                                        ↓
                            [fraud-alerts topic] → [Alerting service]
                                        ↓
                            [audit-log topic, compacted]
```
Key choices: event-time windowing on transaction timestamp, 5-minute grace period, exactly-once because alerts trigger account holds.
