from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Lock
import time

import pytest

from primespace.calculations import (
    CalculationIdentityCollision,
    CalculationRecordCorrupt,
    CalculationService,
    CalculationStatus,
    CalculationStore,
    DescriptorRequest,
    canonical_json,
    descriptor_identity,
)
from primespace.descriptors import Descriptor, OutputType, create_registry


def make_descriptor(
    calculate,
    *,
    descriptor_id="test.value",
    version="1.0.0",
    output_type=OutputType.INTEGER,
    parameters=None,
    calculation_identity=None,
):
    return Descriptor(
        id=descriptor_id,
        name="Test value",
        description="A test calculation.",
        version=version,
        output_type=output_type,
        csv_column="test_value",
        calculate=calculate,
        parameters=parameters or {},
        calculation_identity=calculation_identity,
    )


def test_canonical_json_ignores_mapping_order_and_preserves_numeric_types():
    assert canonical_json({"b": 2, "a": 1}) == canonical_json({"a": 1, "b": 2})
    assert canonical_json(1) != canonical_json(1.0)
    assert canonical_json(1) != canonical_json(True)
    assert canonical_json({"name": "é"}) == canonical_json({"name": "e\u0301"})


def test_descriptor_identity_is_stable_and_includes_all_calculation_inputs():
    descriptor = make_descriptor(
        lambda n, api, params: n + params["offset"],
        parameters={"offset": 1},
    )
    same = make_descriptor(
        lambda n, api, params: n + params["offset"],
        parameters={"offset": 1},
    )
    original = descriptor_identity(descriptor, 7, {"offset": 3})

    assert original.key == descriptor_identity(same, 7, {"offset": 3}).key
    assert original.key.startswith("sha256-v1:")
    assert original.key != descriptor_identity(descriptor, 8, {"offset": 3}).key
    assert original.key != descriptor_identity(descriptor, 7, {"offset": 4}).key
    assert original.key != descriptor_identity(
        replace(descriptor, version="2.0.0"), 7, {"offset": 3}
    ).key
    assert original.key != descriptor_identity(
        replace(descriptor, calculation_identity="new-formula"), 7, {"offset": 3}
    ).key
    assert original.key != descriptor_identity(
        descriptor, 7, {"offset": 3}, math_api_version="2"
    ).key


def test_parameter_order_and_int_float_parameter_types_are_canonical():
    descriptor = make_descriptor(
        lambda n, api, params: n,
        parameters={"left": 0, "right": 0},
    )
    left_to_right = descriptor_identity(
        descriptor, 4, {"left": 1, "right": 2}
    )
    right_to_left = descriptor_identity(
        descriptor, 4, {"right": 2, "left": 1}
    )

    assert left_to_right.key == right_to_left.key
    assert descriptor_identity(descriptor, 4, {"left": 1, "right": 2}).key != (
        descriptor_identity(descriptor, 4, {"left": 1.0, "right": 2}).key
    )


def test_first_result_is_persisted_and_reused_after_restart(tmp_path):
    calls = []

    def calculate(n, api, params):
        calls.append(n)
        return api.divisor_count(n)

    descriptor = make_descriptor(calculate)
    store_path = tmp_path / "calculations.sqlite3"
    with CalculationService(store_path) as service:
        first = service.calculate_descriptor(descriptor, 360)
        second = service.calculate_descriptor(descriptor, 360)

        assert first.value == 24
        assert first.cache_hit is False
        assert second.cache_hit is True
        assert service.stats().permanent_records == 1
        assert service.stats().new_calculations == 1

    with CalculationService(store_path) as restarted:
        third = restarted.calculate_descriptor(descriptor, 360)
        assert third.value == 24
        assert third.cache_hit is True

    assert calls == [360]


def test_cache_clear_preserves_records_and_cache_rebuild_reuses_them(tmp_path):
    descriptor = make_descriptor(lambda n, api, params: n)
    with CalculationService(tmp_path / "store.sqlite3") as service:
        service.calculate_descriptor(descriptor, 9)
        service.clear_cache()
        assert service.stats().permanent_records == 1
        assert service.stats().memory_cache_entries == 0
        assert service.rebuild_cache() == 1
        assert service.stats().cache_rebuild_status == "complete"
        assert service.calculate_descriptor(descriptor, 9).cache_hit


@pytest.mark.parametrize(
    ("output_type", "calculate", "expected"),
    [
        (OutputType.INTEGER, lambda n, api, params: 10**100, 10**100),
        (OutputType.REAL, lambda n, api, params: 1.25, 1.25),
        (OutputType.BOOLEAN, lambda n, api, params: True, True),
        (OutputType.CATEGORICAL, lambda n, api, params: "prime-power", "prime-power"),
        (OutputType.INTEGER, lambda n, api, params: None, None),
    ],
)
def test_typed_results_and_valid_undefined_values_are_exact(
    tmp_path, output_type, calculate, expected
):
    descriptor = make_descriptor(calculate, output_type=output_type)
    with CalculationService(tmp_path / "store.sqlite3") as service:
        outcome = service.calculate_descriptor(descriptor, 7)
        assert outcome.value == expected
        assert outcome.record.status == (
            "undefined" if expected is None else "success"
        )
        assert service.calculate_descriptor(descriptor, 7).value == expected


def test_failed_results_are_recorded_as_attempts_not_cache_values(tmp_path):
    def fail(n, api, params):
        raise ArithmeticError("known failure")

    descriptor = make_descriptor(fail)
    with CalculationService(tmp_path / "store.sqlite3") as service:
        with pytest.raises(ArithmeticError, match="known failure"):
            service.calculate_descriptor(descriptor, 5)
        identity = descriptor_identity(descriptor, 5)

        assert service.store.lookup(identity.key) is None
        attempts = service.store.attempts_for(identity.key)
        assert len(attempts) == 1
        assert attempts[0].status == CalculationStatus.FAILED.value
        assert service.stats().failed_calculations == 1


def test_interrupted_calculation_is_marked_incomplete_and_not_cached(tmp_path):
    def interrupt(n, api, params):
        raise KeyboardInterrupt("interrupted")

    descriptor = make_descriptor(interrupt)
    with CalculationService(tmp_path / "store.sqlite3") as service:
        with pytest.raises(KeyboardInterrupt):
            service.calculate_descriptor(descriptor, 5)
        identity = descriptor_identity(descriptor, 5)

        assert service.store.lookup(identity.key) is None
        assert service.store.attempts_for(identity.key)[0].status == (
            CalculationStatus.INCOMPLETE.value
        )


def test_concurrent_duplicate_requests_create_one_permanent_record(tmp_path):
    calls = []
    calls_lock = Lock()

    def calculate(n, api, params):
        with calls_lock:
            calls.append(n)
        time.sleep(0.01)
        return n * 2

    descriptor = make_descriptor(calculate)
    with CalculationService(tmp_path / "store.sqlite3") as service:
        with ThreadPoolExecutor(max_workers=8) as executor:
            outcomes = list(
                executor.map(
                    lambda _: service.calculate_descriptor(descriptor, 11),
                    range(16),
                )
            )
        assert {outcome.value for outcome in outcomes} == {22}
        assert service.store.count() == 1
        assert calls == [11]


def test_independent_services_serialize_concurrent_duplicate_calculations(tmp_path):
    calls = []
    calls_lock = Lock()

    def calculate(n, api, params):
        with calls_lock:
            calls.append(n)
        time.sleep(0.03)
        return n

    descriptor = make_descriptor(calculate)
    store_path = tmp_path / "store.sqlite3"
    first = CalculationService(store_path)
    second = CalculationService(store_path)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(
                executor.map(
                    lambda service: service.calculate_descriptor(descriptor, 12),
                    (first, second),
                )
            )
        assert [outcome.value for outcome in outcomes] == [12, 12]
        assert len(calls) == 1
        assert any(outcome.cache_hit for outcome in outcomes)
        assert first.store.count() == 1
    finally:
        first.close()
        second.close()


def test_sha256_collision_is_checked_against_full_canonical_description(
    tmp_path, monkeypatch
):
    import primespace.calculations.identity as identity_module

    monkeypatch.setattr(
        identity_module,
        "calculation_key",
        lambda canonical: "sha256-v1:" + "0" * 64,
    )
    first_descriptor = make_descriptor(lambda n, api, params: n)
    second_descriptor = make_descriptor(
        lambda n, api, params: n + 1,
        calculation_identity="different-definition",
    )
    with CalculationService(
        tmp_path / "store.sqlite3", memory_cache_capacity=0
    ) as service:
        service.calculate_descriptor(first_descriptor, 4)
        with pytest.raises(CalculationIdentityCollision):
            service.calculate_descriptor(second_descriptor, 4)

    with CalculationService(
        tmp_path / "batch-store.sqlite3", memory_cache_capacity=0
    ) as service:
        with pytest.raises(CalculationIdentityCollision):
            service.calculate_descriptors(
                (
                    DescriptorRequest(first_descriptor, 4),
                    DescriptorRequest(second_descriptor, 4),
                )
            )
        assert service.store.count() == 0


def test_record_tampering_is_reported_without_repair(tmp_path):
    descriptor = make_descriptor(lambda n, api, params: n)
    store_path = tmp_path / "store.sqlite3"
    service = CalculationService(store_path)
    identity = descriptor_identity(descriptor, 4)
    try:
        service.calculate_descriptor(descriptor, 4)
        with service.store._lock:
            service.store._connection.execute("DROP TRIGGER calculations_no_update")
            service.store._connection.execute(
                "UPDATE calculations SET result_json = '5' WHERE calculation_key = ?",
                (identity.key,),
            )
        report = service.store.verify()
        assert report.valid is False
        assert any("digest" in issue for issue in report.issues)
        with pytest.raises(CalculationRecordCorrupt):
            service.store.lookup(identity.key)
    finally:
        service.close()


def test_store_records_are_immutable_through_sqlite_guards(tmp_path):
    descriptor = make_descriptor(lambda n, api, params: n)
    with CalculationService(tmp_path / "store.sqlite3") as service:
        outcome = service.calculate_descriptor(descriptor, 4)
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            service.store._connection.execute(
                "UPDATE calculations SET result_json = '5' WHERE calculation_key = ?",
                (outcome.record.calculation_key,),
            )
        with pytest.raises(sqlite3.IntegrityError, match="permanent"):
            service.store._connection.execute(
                "DELETE FROM calculations WHERE calculation_key = ?",
                (outcome.record.calculation_key,),
            )


def test_jsonl_import_export_and_sqlite_backup_preserve_records(tmp_path):
    registry = create_registry()
    store_path = tmp_path / "source.sqlite3"
    jsonl_path = tmp_path / "records.jsonl"
    backup_path = tmp_path / "backup.sqlite3"
    with CalculationService(store_path) as service:
        service.calculate_descriptor(registry.get("prime.omega"), 360)
        service.calculate_descriptor(registry.get("prime.largest-prime-factor"), 1)
        service.store.export_jsonl(jsonl_path)
        service.store.backup(backup_path)

    with CalculationStore(backup_path) as backup:
        assert backup.count() == 2
        assert backup.verify().valid

    with CalculationService(tmp_path / "restored.sqlite3") as restored:
        assert restored.store.import_jsonl(jsonl_path) == (2, 0)
        assert restored.store.import_jsonl(jsonl_path) == (0, 2)
        assert restored.store.verify().valid
        identity = descriptor_identity(registry.get("prime.omega"), 360)
        assert restored.store.lookup(identity.key).value == 3


def test_series_terms_have_indexed_identities_and_are_reusable(tmp_path):
    calls = []
    with CalculationService(tmp_path / "store.sqlite3") as service:
        first = service.calculate_series_term(
            "test.fibonacci",
            "1.0.0",
            "fibonacci-recurrence-v1",
            20,
            {},
            OutputType.INTEGER,
            lambda index, parameters: calls.append(index) or 6765,
        )
        repeated = service.calculate_series_term(
            "test.fibonacci",
            "1.0.0",
            "fibonacci-recurrence-v1",
            20,
            {},
            OutputType.INTEGER,
            lambda index, parameters: calls.append(index) or -1,
        )
        next_term = service.calculate_series_term(
            "test.fibonacci",
            "1.0.0",
            "fibonacci-recurrence-v1",
            21,
            {},
            OutputType.INTEGER,
            lambda index, parameters: calls.append(index) or 10946,
        )

        assert first.value == repeated.value == 6765
        assert repeated.cache_hit
        assert next_term.value == 10946
        assert calls == [20, 21]
        second_generator = service.calculate_series_term(
            "test.another-sequence",
            "2.0.0",
            "another-term-v1",
            8,
            {},
            OutputType.INTEGER,
            lambda index, parameters: 6765,
        )
        descriptor = create_registry().get("prime.omega")
        first_descriptor_result = service.calculate_descriptor(
            descriptor, first.value
        )
        second_descriptor_result = service.calculate_descriptor(
            descriptor, second_generator.value
        )
        assert first_descriptor_result.value == second_descriptor_result.value
        assert second_descriptor_result.cache_hit


def test_descriptor_request_batches_share_one_math_context(tmp_path):
    registry = create_registry()
    descriptors = (
        registry.get("prime.omega"),
        registry.get("prime.big-omega"),
        registry.get("prime.s2"),
    )
    requests = tuple(
        DescriptorRequest(descriptor, 360, provenance={"source": "test"})
        for descriptor in descriptors
    )
    with CalculationService(tmp_path / "store.sqlite3") as service:
        outcomes = service.calculate_descriptors(requests)
        assert [outcome.value for outcome in outcomes] == [3, 6, 14]
        assert service.store.count() == 3


def test_management_cli_reports_and_verifies_a_store(tmp_path):
    store_path = tmp_path / "calculations.sqlite3"
    with CalculationService(store_path) as service:
        service.calculate_descriptor(create_registry().get("prime.omega"), 30)

    script = Path(__file__).resolve().parents[1] / "scripts" / "manage_calculations.py"
    stats = subprocess.run(
        [
            sys.executable,
            str(script),
            "--store",
            str(store_path),
            "stats",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    verify = subprocess.run(
        [
            sys.executable,
            str(script),
            "--store",
            str(store_path),
            "verify",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"permanent_records": 1' in stats.stdout
    assert '"valid": true' in verify.stdout
