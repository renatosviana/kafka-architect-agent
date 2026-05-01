# Event Sourcing and CQRS with Kafka

## Core Concept
Event sourcing stores every state change as an immutable event in an append-only log. The current state is derived by replaying events. Kafka is a natural fit because its log-structured storage preserves ordering and allows infinite replay (with appropriate retention).

## When to Use Event Sourcing
- Strong audit/compliance requirements (finance, healthcare, legal)
- Need to reconstruct state at any point in time
- Multiple downstream consumers need different views of the same data
- Temporal queries ("what did the customer see last Tuesday?")
- Domain has rich behavior with meaningful state transitions

## When NOT to Use Event Sourcing
- Simple CRUD applications with no audit requirements
- Teams unfamiliar with eventual consistency
- Reporting-only systems (use a data warehouse)
- Hard real-time consistency requirements within a single aggregate boundary

## CQRS (Command Query Responsibility Segregation)
CQRS separates the write model (commands → events) from the read model (queries → projections). Kafka acts as the bridge: commands produce events to topics; consumers build read-optimized projections in databases tuned for queries (Postgres, Elasticsearch, Redis).

### Typical Topology
1. Command service validates business rules, writes events to `domain.events.v1` topic
2. Kafka partitions events by aggregate ID to preserve per-entity ordering
3. Projection services consume events and update materialized views
4. Query services read from projections — never from the event log directly

## Critical Implementation Details

### Aggregate Boundaries
Each event must belong to exactly one aggregate. Use the aggregate ID as the Kafka partition key to guarantee ordered processing per entity. Cross-aggregate consistency is eventual, never transactional.

### Idempotency
Consumers must handle duplicate events. Common patterns:
- Store the last processed offset per aggregate
- Use event IDs as idempotency keys in the projection database
- Make event handlers naturally idempotent (e.g., `SET status = X` rather than `INCREMENT counter`)

### Snapshotting
Replaying millions of events on startup is slow. Periodically write aggregate snapshots to a compacted Kafka topic or external store, then replay only events after the snapshot offset.

### Schema Evolution
Events are forever — you cannot retroactively change historical events. Use Avro or Protobuf with a schema registry. Only make backward-compatible changes (add optional fields, never remove or rename).

## Common Pitfalls
- **Treating Kafka as a database**: Event sourcing requires careful retention policy. Set retention to `-1` (infinite) for source-of-truth topics or use compacted topics with care.
- **Mixing commands and events**: A command is a request that may be rejected; an event is a fact that already happened. Don't put commands on event topics.
- **Cross-aggregate transactions**: If you find yourself wanting one, your aggregate boundaries are wrong. Use a saga or process manager instead.
- **Synchronous read-after-write**: Projections lag. UIs should optimistically render the command result, not query the read side immediately.

## Reference Architecture Pattern
```
[Client] → [Command API] → [Validate] → [Kafka: events.v1]
                                              ↓
                          ┌───────────────────┼───────────────────┐
                          ↓                   ↓                   ↓
                  [Postgres Projection] [Elasticsearch]    [Analytics Topic]
                          ↓                   ↓                   ↓
                     [Query API]        [Search API]      [Data Warehouse]
```
