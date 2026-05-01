# Schema Evolution and Data Contracts

## Why Schemas Matter
In an event-driven architecture, topics are APIs. The schema of an event is a contract between producer and all current and future consumers. Breaking that contract breaks production — sometimes silently.

JSON without schemas is the most common production hazard. It works on day one, then a producer adds a field, removes a field, or changes a type, and consumers fail in subtle ways months later.

## Format Choice

### Avro
- Compact binary, schema required
- Strong support for evolution rules
- First-class in the Confluent ecosystem
- Best general-purpose choice for Kafka

### Protobuf
- Compact binary, schema required
- Better tooling outside the JVM (especially Go, Rust, Python)
- Slightly more permissive evolution by default
- Best when polyglot or when gRPC is also in use

### JSON Schema
- Human-readable
- Larger payloads, slower
- Use when human inspectability matters more than throughput (low-volume integration topics)

### Plain JSON (no schema)
- Acceptable only for prototypes
- Will eventually cause an outage in production

## Compatibility Modes (Confluent Schema Registry)

### Backward Compatibility (most common)
New schema can read old data. Consumers upgrade first, then producers.
- Allowed: add optional fields with defaults, remove fields
- Forbidden: add required fields, change types

### Forward Compatibility
Old schema can read new data. Producers upgrade first, then consumers.
- Allowed: add fields (consumers ignore them), remove optional fields
- Forbidden: remove required fields, change types

### Full Compatibility
Both backward and forward. Most restrictive. Required for topics where you can't control upgrade ordering across teams.

### None
No checks. Use only for development topics.

**Rule of thumb**: default to `BACKWARD` for most topics, `FULL` for topics shared across organizational boundaries.

## Data Contract Principles

A data contract goes beyond a schema. It specifies:
1. **Schema**: field names, types, optionality
2. **Semantics**: what the field means (a "timestamp" — UTC? local? milliseconds? seconds?)
3. **SLAs**: latency, freshness, availability targets
4. **Ownership**: which team owns the topic, who to page
5. **Lifecycle**: deprecation policy, version sunset timeline
6. **Quality**: validation rules, expected ranges, null rates

Tools like DataHub, OpenMetadata, or homegrown YAML registries can store contracts alongside schemas.

## Evolution Rules That Save You

### Always
- Add new fields as **optional with defaults**
- Use **enums with an `UNKNOWN` value** for forward compatibility
- Document **semantic** changes even when schema is unchanged (e.g., "this field's units changed from cents to dollars" is a breaking change even if the type is still `int`)
- Include a **schema version field** in every event payload

### Never
- Rename a field. Add the new name, deprecate the old, remove later.
- Change a field's type. Add a new field with the new type.
- Reuse a removed field name with different semantics.
- Remove a field while consumers may still depend on it.

## The Tombstone Problem
On compacted topics, a `null` value is a tombstone — it tells Kafka to delete the key. If your event schema legitimately has nullable values, you must distinguish "this key has a deletion event" from "this key has an event with null fields." Use an envelope:
```
{
  "event_type": "deleted" | "updated",
  "payload": { ... } | null
}
```

## Practical Workflow
1. Producer team proposes schema change in PR with compatibility justification
2. CI validates against Schema Registry compatibility mode
3. Consumer teams notified via subscription mechanism (DataHub, Slack bot, etc.)
4. Deploy producer change
5. Monitor consumer error rates for 24-72 hours
6. After confidence window, sunset old schema version

## Common Pitfalls
- **Skipping the registry in dev**: developers use plain JSON, then "harden" later. The hardening never happens.
- **Treating schema and contract as synonyms**: a schema doesn't tell you that `amount` is in cents.
- **Versioning the topic instead of evolving the schema**: creates a long tail of v1, v2, v3 topics nobody can deprecate. Use schema evolution first; new topics only for genuinely incompatible domain changes.
- **Free-form `attributes` map**: a `Map<String, String>` field becomes the worst of both worlds — no schema, no documentation, infinite coupling.
