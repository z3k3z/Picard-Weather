from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Barrier

import pytest

from value_cache import ValueCache


def test_cache_miss_loads_value():

    cache = ValueCache[str, int]()

    assert cache.get_or_load("key", lambda: 42) == 42


def test_cache_hit_does_not_execute_loader():

    cache = ValueCache[str, int]()

    cache.get_or_load("key", lambda: 42)

    def unexpected_loader():

        pytest.fail("Loader executed on cache hit")

    assert cache.get_or_load(
        "key",
        unexpected_loader,
    ) == 42


def test_independent_keys():

    cache = ValueCache[str, int]()

    assert cache.get_or_load("a", lambda: 10) == 10

    assert cache.get_or_load("b", lambda: 20) == 20

    assert cache.get_or_load("a", lambda: 30) == 10


def test_values_retained_by_reference():

    cache = ValueCache[str, list]()

    original = [1, 2, 3]

    first = cache.get_or_load(
        "key",
        lambda: original,
    )

    second = cache.get_or_load(
        "key",
        lambda: [],
    )

    assert first is original

    assert second is original


def test_none_is_cacheable():

    cache = ValueCache[str, int | None]()

    assert cache.get_or_load(
        "key",
        lambda: None,
    ) is None

    assert cache.get_or_load(
        "key",
        lambda: 42,
    ) is None


def test_cache_eligibility_predicate():

    cache = ValueCache[str, int | None]()

    assert cache.get_or_load(
        "key",
        lambda: None,
        cache_if=lambda value: value is not None,
    ) is None

    assert cache.get_or_load(
        "key",
        lambda: 42,
    ) == 42

    assert cache.get_or_load(
        "key",
        lambda: 99,
    ) == 42


def test_predicate_not_evaluated_on_hit():

    cache = ValueCache[str, int]()

    cache.get_or_load("key", lambda: 42)

    def unexpected_predicate(value):

        pytest.fail("Predicate evaluated on cache hit")

    assert cache.get_or_load(
        "key",
        lambda: 99,
        cache_if=unexpected_predicate,
    ) == 42


def test_loader_exception_not_cached():

    cache = ValueCache[str, int]()

    def failing_loader():

        raise RuntimeError("Retrieval failed")

    with pytest.raises(RuntimeError):

        cache.get_or_load(
            "key",
            failing_loader,
        )

    assert cache.get_or_load(
        "key",
        lambda: 42,
    ) == 42


def test_predicate_exception_not_cached():

    cache = ValueCache[str, int]()

    def failing_predicate(value):

        raise RuntimeError("Eligibility check failed")

    with pytest.raises(RuntimeError):

        cache.get_or_load(
            "key",
            lambda: 42,
            cache_if=failing_predicate,
        )

    assert cache.get_or_load(
        "key",
        lambda: 99,
    ) == 99


def test_remove_retained_value():

    cache = ValueCache[str, int]()

    cache.get_or_load("a", lambda: 10)

    cache.get_or_load("b", lambda: 20)

    assert cache.remove("a") is True

    assert cache.get_or_load("a", lambda: 30) == 30

    assert cache.get_or_load("b", lambda: 40) == 20


def test_remove_missing_key():

    cache = ValueCache[str, int]()

    assert cache.remove("missing") is False


def test_remove_cached_none():

    cache = ValueCache[str, int | None]()

    cache.get_or_load("key", lambda: None)

    assert cache.remove("key") is True

    assert cache.remove("key") is False


def test_clear():

    cache = ValueCache[str, int]()

    cache.get_or_load("a", lambda: 10)

    cache.get_or_load("b", lambda: 20)

    cache.clear()

    assert cache.get_or_load("a", lambda: 30) == 30

    assert cache.get_or_load("b", lambda: 40) == 40


def test_structured_keys():

    @dataclass(frozen=True)
    class ExampleKey:

        identity: str

        revision: int

    cache = ValueCache[ExampleKey, int]()

    assert cache.get_or_load(
        ExampleKey("item", 1),
        lambda: 10,
    ) == 10

    assert cache.get_or_load(
        ExampleKey("item", 1),
        lambda: 20,
    ) == 10

    assert cache.get_or_load(
        ExampleKey("item", 2),
        lambda: 30,
    ) == 30


def test_concurrent_requests_load_once():

    cache = ValueCache[str, int]()

    barrier = Barrier(2)

    load_count = 0

    def loader():

        nonlocal load_count

        load_count += 1

        return 42

    def retrieve():

        barrier.wait(timeout=5)

        return cache.get_or_load(
            "shared",
            loader,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:

        first = executor.submit(retrieve)

        second = executor.submit(retrieve)

        assert first.result(timeout=5) == 42

        assert second.result(timeout=5) == 42

    assert load_count == 1