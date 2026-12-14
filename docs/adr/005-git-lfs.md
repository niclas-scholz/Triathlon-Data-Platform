# ADR 005: Git LFS for the Raw CSV

## Context

The public CC BY CSV is 626 MB and exceeds GitHub's regular file limit.

## Decision

Track `data/raw/*.csv` through Git LFS. Document a `$0` LFS budget. CI checks out without LFS and uses a synthetic fixture.

## Consequences

- raw data stay with the repository;
- normal clones require LFS;
- bandwidth quotas apply;
- CI remains fast and independent of the large file;
- generated layers are not committed.
