# Example Questions

A few prompts that exercise different parts of the knowledge base. Paste
them into the CLI to see the agent in action.

## 1. Pattern selection
> We're building a B2B billing platform. Each customer has a complex bill
> with line items from multiple internal services (usage, fees, credits).
> We need a full audit trail because finance gets audited annually. About
> 50K invoice generations per day. Should we event-source this?

## 2. Technology choice
> We have 4 Java engineers and need to compute real-time fraud scores by
> joining a transactions stream with a device-events stream within a
> 5-minute window, ~10K events/sec peak. Kafka Streams or Flink?

## 3. Anti-pattern detection
> Our plan: every microservice will publish to a single shared topic
> called `events` so any service can subscribe to any event. Producers
> will include a `service_name` field so consumers can filter. Thoughts?

## 4. Schema migration
> We have a `users.events.v1` topic in production with 12 consumer
> services. Marketing wants us to add a `loyalty_tier` field. What's the
> safe rollout?

## 5. Multi-step / saga design
> Walk me through how to design the order-fulfillment flow for an
> e-commerce site using choreography. I have order, payment, inventory,
> shipping, and notification services. Include the failure paths.
