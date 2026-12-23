# Generic Read-Through Value Cache

## Purpose

Provide a reusable application utility for avoiding
repeated expensive retrieval or computation.

Implemented in:

    poc/latest-readings/backend/value_cache.py

The cache is independent of weather-specific measurement
semantics and persistence technology.

## Public Interface

    get_or_load(key, loader, *, cache_if=None)

    remove(key)

    clear()

## Read-Through Semantics

A request identifies the desired value through a
caller-defined key.

If the key is retained, the corresponding value is
returned without invoking the loader.

If the key is absent, the supplied loader is executed.

The returned value is retained unless the optional
cache eligibility predicate rejects it.

Values are returned by reference and are not copied
or otherwise transformed.

## Key Identity

Keys must be hashable and maintain stable equality
and hash semantics while retained.

The caller establishes the conditions under which
a retained value remains reusable.

Structured immutable keys are preferred when appropriate.

Key identity, validity and retention are distinct concerns.

A change in key identity does not evict previously
retained values.

## Value Eligibility

Successful values are retained by default.

None is a valid cacheable result.

Callers may provide an eligibility predicate to exclude
unavailable or otherwise unsuitable results.

Eligibility predicates apply only to newly loaded values.

Loader and predicate exceptions propagate without
retaining a newly loaded value.

## Retention

Values remain retained until:

- The corresponding key is explicitly removed.
- The entire cache is cleared.
- The application process terminates.

The cache has no autonomous retention or expiration policy.

## Concurrency

A single lock coordinates cache lookup, loading,
retention and invalidation.

Concurrent successful requests for the same absent key
do not perform duplicate cacheable retrievals.

Loading one key temporarily blocks access to other keys.

Loaders and eligibility predicates must not recursively
access the same cache instance.

The cache protects its internal operations, not subsequent
mutation of returned objects.

## Initial Consumer

The first consumer is daily rainfall baseline retrieval.

RainfallBaselineKey identifies a sensor and previous
local calendar date.

The loader retrieves the latest valid counter observation
for that sensor and date.

An unavailable baseline is not retained.

A new calendar date naturally establishes a new key.

## Verification

15 automated regression tests passed.

Coverage includes:

- Cache hits and misses.
- Independent structured keys.
- Reference retention.
- Cached None values.
- Eligibility predicates.
- Exception propagation and recovery.
- Individual and complete invalidation.
- Concurrent loading of a shared key.

Rainfall-specific integration tests additionally verify
baseline reuse, midnight key transitions, independent
sensor baselines and recovery of unavailable values.

## Deferred Enhancements

- Selective predicate-based invalidation.
- Per-key synchronization.
- Bounded retention and eviction.
- Operational metrics.
- Persistent or distributed implementations.

These capabilities will be considered when justified by
actual application requirements.