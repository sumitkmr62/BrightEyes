import json
import pytest

from brighteyes.ingestion.metadata import (
    IngestionRun,
    RunStatus,
    IngestionFileResult,
    FileStatus,
)


def test_ingestion_run_is_created():
    run = IngestionRun()

    assert run.run_id.startswith("run-")
    assert run.started_at.tzinfo is not None
    assert run.completed_at is None
    assert run.status == RunStatus.RUNNING
    assert run.files == []


def test_ingestion_run_cannot_complete_without_file_result():
    run = IngestionRun()

    with pytest.raises(ValueError):
        run.complete()


def test_ingestion_file_result_validates_count():
    result = IngestionFileResult(
        file_name="sales.csv",
        status=FileStatus.SUCCESS,
        total_rows=10,
        valid_rows=10,
        invalid_rows=0,
        error_count=0,
    )
    assert result.total_rows == 10

    with pytest.raises(
        ValueError, match="total_rows must be equal to valid_rows \\+ invalid_rows"
    ):
        IngestionFileResult(
            file_name="sales.csv",
            status=FileStatus.SUCCESS,
            total_rows=10,
            valid_rows=8,
            invalid_rows=1,
        )


def test_ingestion_run_adds_file_result():
    run = IngestionRun()
    result = IngestionFileResult(
        file_name="sales.csv", status=FileStatus.SUCCESS, total_rows=3, valid_rows=3
    )
    run.add_file_result(result)
    assert len(run.files) == 1
    assert run.files[0].file_name == "sales.csv"


def test_ingestion_run_complete_successfully():
    run = IngestionRun()

    run.add_file_result(
        IngestionFileResult(
            file_name="sales.csv",
            status=FileStatus.SUCCESS,
            total_rows=3,
            valid_rows=3,
        )
    )

    run.complete()

    assert run.status == RunStatus.SUCCESS
    assert run.completed_at is not None

    with pytest.raises(RuntimeError):
        run.add_file_result(
            IngestionFileResult(
                file_name="sales.csv",
                status=FileStatus.SUCCESS,
            )
        )


def test_ingestion_run_complete_with_errors():
    run = IngestionRun()

    run.add_file_result(
        IngestionFileResult(
            file_name="sales.csv",
            status=FileStatus.VALIDATION_FAILED,
            total_rows=3,
            valid_rows=2,
            invalid_rows=1,
            error_count=1,
        )
    )
    run.complete()

    assert run.status == RunStatus.COMPLETED_WITH_ERRORS


def test_ingestion_run_complete_with_blocked():
    run = IngestionRun()
    result = IngestionFileResult(
        file_name="employees.csv",
        status=FileStatus.BLOCKED,
        total_rows=0,
        valid_rows=0,
        invalid_rows=0,
        error_count=0,
    )
    run.add_file_result(result)
    run.complete()
    assert result.status == FileStatus.BLOCKED
    assert run.status == RunStatus.COMPLETED_WITH_ERRORS
    assert run.completed_at is not None


def test_ingestion_run_can_fail():
    run = IngestionRun()

    run.fail()
    assert run.status == RunStatus.FAILED
    assert run.completed_at is not None


def test_ingestion_run_is_saved_as_json(tmp_path):
    run = IngestionRun()
    run.add_file_result(
        IngestionFileResult(
            file_name="sales.csv", status=FileStatus.SUCCESS, total_rows=3, valid_rows=3
        )
    )
    run.complete()
    output_path = tmp_path / "metadata" / "run.json"
    run.save_json(output_path)
    saved_data = json.loads(output_path.read_text(encoding="utf-8"))

    assert saved_data["run_id"] == run.run_id
    assert saved_data["status"] == "SUCCESS"
    assert saved_data["files"][0]["file_name"] == "sales.csv"
    assert saved_data["files"][0]["total_rows"] == 3
