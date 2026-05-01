# Microservices Choreography with Kafka

## Choreography vs Orchestration
- **Orchestration**: a central coordinator (e.g., Temporal, Camunda, Step Functions) tells services what to do. Easier to reason about, single point of control. Good for workflows with complex compensation logic.
- **Choreography**: services react to events on Kafka topics. No central brain. Better decoupling, harder to trace. Good for high-throughput event-driven domains.

Most production systems use both: choreography for routine event flows, orchestration for long-running business processes.

## When Choreography Wins
- Loose coupling matters more than visibility
- Each step is owned by a different team (no team should "own the workflow")
- High throughput, low per-event complexity
- Adding new consumers shouldn't require changing producers

## When Choreography Loses
- Workflows with 5+ steps and complex error handling
- Need for visual workflow tools / BPMN
- Compliance teams need a single audit trail of "the workflow"
- Compensation logic (sagas) becomes byzantine

## The Saga Pattern
A saga is a sequence of local transactions where each step publishes an event triggering the next step. If a step fails, compensating events undo prior steps.

### Example: E-commerce Order Saga
1. `OrderPlaced` → Payment service charges card → emits `PaymentCaptured`
2. `PaymentCaptured` → Inventory service reserves stock → emits `StockReserved`
3. `StockReserved` → Shipping service creates label → emits `OrderShipped`

If inventory fails at step 2:
- Inventory emits `StockReservationFailed`
- Payment service consumes it and emits `PaymentRefunded`
- Order service consumes that and emits `OrderCancelled`

Each compensation is itself an event-driven flow — there is no central coordinator.

## Critical Design Rules

### Topic Ownership
Each topic has exactly one producer team. Other teams consume but never write. This prevents the "shared database" antipattern reincarnated as a shared topic.

### Event Naming and Granularity
- Use past-tense verbs: `OrderPlaced`, not `PlaceOrder`
- Be specific: `CustomerEmailUpdated` is better than `CustomerUpdated`
- Include enough context that consumers don't need to call back to the producer (avoid the "thin event" problem)
- But don't include unrelated state — that creates coupling on the entire object shape

### Versioning
- Use a topic-per-major-version pattern: `orders.events.v1`, `orders.events.v2`
- Run both versions in parallel during migrations
- Sunset old versions only when zero consumers remain (verify via consumer group metadata)

### Dead Letter Queues (DLQ)
Every consumer needs a DLQ topic. When processing fails after retries:
1. Publish the failed message + error context to `<topic>.dlq`
2. Alert and provide tooling to inspect, fix, and replay
3. Never just drop messages

## Anti-Patterns to Avoid
- **Event-carried state transfer abuse**: passing entire database rows in events, creating tight schema coupling between services.
- **Synchronous chains disguised as events**: Service A emits event, Service B consumes and immediately calls Service A back via REST. You've built a distributed monolith with extra steps.
- **Implicit ordering assumptions**: assuming events from different topics arrive in a particular order. They don't. Use correlation IDs and idempotent handlers.
- **The "god topic"**: one topic containing every event from every service. Splits become painful; consumers filter 99% of traffic.

## Tracing Choreographed Flows
Distributed tracing is non-negotiable. Propagate `correlation_id` and `causation_id` in event headers:
- `correlation_id`: stable across the entire business transaction
- `causation_id`: the event ID that directly caused this one

Feed these into OpenTelemetry / Jaeger / Honeycomb to reconstruct flows after the fact.

## Reference Pattern
```
[order-service] → orders.placed.v1 ──┐
                                     ├→ [payment-service] → payments.captured.v1
                                     │
                                     ├→ [inventory-service] → inventory.reserved.v1
                                     │
                                     └→ [notification-service] (fire-and-forget email)

All three downstream services act independently. The order service does not know they exist.
```
