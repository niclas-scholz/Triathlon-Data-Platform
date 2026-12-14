# ADR 004: No Athlete Dimension

## Context

Athlete names are removed and no stable athlete ID exists. Bib numbers are only unique within an event.

## Decision

Do not create an athlete dimension or longitudinal athlete analytics.

## Consequences

- avoids false identity matching;
- reduces privacy risk;
- keeps the fact grain at athlete-race result;
- career-level analysis remains out of scope.
