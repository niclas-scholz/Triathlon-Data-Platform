# ADR 003: Result Grain and Duplicate Policy

## Context

The file contains exact duplicates and non-identical rows sharing source, event ID and bib.

## Decision

Treat one primary athlete-race result as the Gold grain. Remove exact duplicates. Retain natural-key conflicts in Silver and select one primary row by completeness, then source row number.

## Consequences

- deterministic Gold counts;
- no silent deletion of conflicting evidence;
- conflicts remain auditable;
- the policy may require adjustment if source semantics change.
