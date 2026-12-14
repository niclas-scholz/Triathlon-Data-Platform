# ADR 002: Batch Medallion Architecture

## Context

The source is a fixed Zenodo deposit, not a continuously changing event stream.

## Decision

Use Bronze, Silver and Gold batch layers with deterministic reruns.

## Consequences

- simple orchestration;
- clear layer contracts;
- easy reproducibility;
- no streaming infrastructure;
- future versions can use new versioned paths.
