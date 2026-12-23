"""
Picard Weather - Generic Read-Through Value Cache

Role
----
Provide a storage-independent, process-local mechanism
for retaining values associated with caller-defined keys.

Responsibilities
----------------
- Retrieve previously retained values.
- Execute caller-supplied loaders on cache misses.
- Retain eligible loader results.
- Support explicit cache invalidation.
- Coordinate concurrent cache access.

Requirements
------------
- Support generic, hashable key types.
- Support arbitrary value types, including None.
- Execute the loader only when the requested key is absent.
- Prevent duplicate concurrent loading of the same key.
- Propagate loader exceptions without retaining a result.
- Allow the caller to determine cache eligibility.

Semantics
---------
Key identity determines whether a retained value satisfies
a request.

The cache does not independently assess value freshness,
correctness or temporal validity.

Retained values remain available until explicitly removed.

Values are retained and returned by reference. The cache
does not copy, freeze or otherwise transform values.

An optional eligibility predicate applies only to newly
loaded values, not existing cache hits.

Constraints
-----------
The cache is process-local and nonpersistent.

Keys must be hashable and maintain stable equality and
hash semantics while retained.

Loaders and eligibility predicates must not recursively
access the same cache instance.

Design Decisions
----------------
A single lock protects lookup, loading, retention and
invalidation as atomic cache operations.

Caller-defined key semantics govern value identity.

Domain-specific retention and invalidation decisions
remain the responsibility of the caller.

POC Limitations
---------------
Loading one key temporarily blocks access to other keys.

The cache has no automatic expiration, size limits,
eviction scheduling or persistence.

Migration Considerations
------------------------
Per-key synchronization, bounded retention, selective
invalidation, metrics and distributed implementations
may be considered when justified by operational needs.
"""

from collections.abc import Callable, Hashable
from threading import Lock
from typing import Generic, TypeVar


K = TypeVar("K", bound=Hashable)

V = TypeVar("V")


class ValueCache(Generic[K, V]):

    def __init__(self) -> None:

        self._values: dict[K, V] = {}

        self._lock = Lock()


    def get_or_load(
        self,
        key: K,
        loader: Callable[[], V],
        *,
        cache_if: Callable[[V], bool] | None = None,
    ) -> V:
        """
        Return the retained value for a key.

        If the key is absent, execute the supplied loader.

        Retain the returned value unless an eligibility
        predicate rejects it.

        Loader and predicate exceptions propagate without
        retaining a newly loaded value.
        """

        with self._lock:

            if key in self._values:

                return self._values[key]

            value = loader()

            if cache_if is None or cache_if(value):

                self._values[key] = value

            return value


    def remove(self, key: K) -> bool:
        """
        Remove a retained value.

        Return True if the key existed, otherwise False.
        """

        with self._lock:

            if key not in self._values:

                return False

            del self._values[key]

            return True


    def clear(self) -> None:
        """
        Remove all retained values.
        """

        with self._lock:

            self._values.clear()