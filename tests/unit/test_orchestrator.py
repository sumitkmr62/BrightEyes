import json
import pytest
from pathlib import Path
from brighteyes.ingestion.source_validator import ValidationResult, ValidationIssue
from brighteyes.ingestion.metadata import IngestionRun, RunStatus, FileStatus
from brighteyes.ingestion.orchestrator import (
    start_ingestion_run,
    discover_source_files,
    record_missing_files,
    record_validation_result,
    validate_source_file,
    validate_stores_and_load_ids,
    validate_employees_and_load_ids,
    validate_sales,
    validate_attendance,
    validate_targets,
    run_ingestion,
)


def test_start_ingestion_run(tmp_path):
    run = start_ingestion_run(source_dir=tmp_path)

    assert isinstance(run, IngestionRun)
    assert run.status == RunStatus.RUNNING
    assert run.completed_at is None
    assert run.files == []


def test_start_ingestion_run_fails_for_missing_directory(tmp_path):
    missing_dir = tmp_path / "missing"

    with pytest.raises(FileNotFoundError):
        start_ingestion_run(source_dir=missing_dir)


def test_start_ingestion_run_fails_when_source_is_a_file(tmp_path):
    source_file = tmp_path / "sales.csv"
    source_file.write_text("store_id,store_name\n", encoding="utf-8")

    with pytest.raises(NotADirectoryError):
        start_ingestion_run(source_dir=source_file)


def test_discover_source_files(tmp_path):
    expected_files = [
        "sales.csv",
        "employees.csv",
        "stores.csv",
        "targets.csv",
        "attendance.csv",
    ]
    for file_name in expected_files:
        (tmp_path / file_name).touch()

    discovered = discover_source_files(tmp_path)
    assert len(discovered) == 5
    assert all(path is not None for path in discovered.values())


def test_source_files_identifies_missing_files(tmp_path):
    (tmp_path / "stores.csv").touch()
    (tmp_path / "sales.csv").touch()

    discovered = discover_source_files(tmp_path)
    assert discovered["stores.csv"] is not None
    assert discovered["sales.csv"] is not None
    assert discovered["attendance.csv"] is None
    assert discovered["employees.csv"] is None
    assert discovered["targets.csv"] is None


def test_record_missing_files(tmp_path):
    (tmp_path / "stores.csv").touch()

    discovered = discover_source_files(tmp_path)
    run = IngestionRun()
    record_missing_files(run, discovered)

    assert len(run.files) == 4
    missing_file_names = {result.file_name for result in run.files}

    assert "employees.csv" in missing_file_names
    assert "sales.csv" in missing_file_names
    assert "attendance.csv" in missing_file_names
    assert "targets.csv" in missing_file_names

    for result in run.files:
        assert result.status == FileStatus.FAILED
        assert result.error_count == 1


def test_record_validation_result_counts_distinct_invalid_rows():
    run = IngestionRun()

    result = ValidationResult(
        file_path=Path("stores.csv"),
        total_rows=4,
        issues=[
            ValidationIssue(
                "stores.csv",
                2,
                "store_name",
                "MISSING_REQUIRED_FIELD",
                "Missing strore name",
            ),
            ValidationIssue(
                "stores.csv", 2, "store_city", "MISSING_REQUIRED_FIELD", "Missing city"
            ),
            ValidationIssue(
                "stores.csv", 3, "region", "MISSING_REQUIRED_FIELD", "Missing region"
            ),
        ],
    )
    record_validation_result(run, "stores.csv", result)
    file_result = run.files[0]

    assert file_result.status == FileStatus.VALIDATION_FAILED
    assert file_result.total_rows == 4
    assert file_result.invalid_rows == 2
    assert file_result.valid_rows == 2
    assert file_result.error_count == 3


def test_validate_source_file_valid_csv(tmp_path):
    source_file = tmp_path / "stores.csv"
    source_file.write_text(
        "store_id,store_name,city,state,region\n"
        "ST001,Store One Delhi,Delhi,Delhi,North\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    config = {
        "path": source_file,
        "expected_headers": ["store_id", "store_name", "city", "state", "region"],
        "required_fields": ["store_id", "store_name", "city", "state"],
        "key_field": "store_id",
    }
    status = validate_source_file(run, "stores.csv", config)
    assert status == FileStatus.SUCCESS
    assert len(run.files) == 1
    assert run.files[0].status == FileStatus.SUCCESS
    assert run.files[0].total_rows == 1
    assert run.files[0].valid_rows == 1
    assert run.files[0].invalid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_source_file_validation_failed(tmp_path):
    source_file = tmp_path / "stores.csv"
    source_file.write_text(
        "store_id,store_name,city,state,region\nST001,,Delhi,Delhi,North\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    config = {
        "path": source_file,
        "expected_headers": ["store_id", "store_name", "city", "state", "region"],
        "required_fields": ["store_id", "store_name", "city", "state"],
        "key_field": "store_id",
    }
    status = validate_source_file(run, "stores.csv", config)
    assert status == FileStatus.VALIDATION_FAILED
    assert len(run.files) == 1
    assert run.files[0].status == FileStatus.VALIDATION_FAILED
    assert run.files[0].total_rows == 1
    assert run.files[0].valid_rows == 0
    assert run.files[0].invalid_rows == 1
    assert run.files[0].error_count == 1


def test_validate_source_file_header_mismatch(tmp_path):
    source_file = tmp_path / "store.csv"
    source_file.write_text("store_id,wrong_column\nST001,Store One\n", encoding="utf-8")

    run = IngestionRun()
    config = {
        "path": source_file,
        "expected_headers": ["store_id", "store_name", "city", "state", "region"],
        "required_fields": ["store_id", "store_name", "city", "state"],
        "key_field": "store_id",
    }

    status = validate_source_file(run, "stores.csv", config)
    assert status == FileStatus.VALIDATION_FAILED
    assert len(run.files) == 1
    assert run.files[0].status == FileStatus.VALIDATION_FAILED
    assert run.files[0].total_rows == 0
    assert run.files[0].valid_rows == 0
    assert run.files[0].invalid_rows == 0
    assert run.files[0].error_count == 1


def test_validate_source_file_missing_file(tmp_path):
    source_file = tmp_path / "missing.csv"
    run = IngestionRun()
    config = {
        "path": source_file,
        "expected_headers": ["store_id"],
        "required_fields": ["store_id"],
        "key_field": "store_id",
    }
    status = validate_source_file(run, "missing.csv", config)
    assert status == FileStatus.FAILED
    assert len(run.files) == 1
    assert run.files[0].status == FileStatus.FAILED
    assert run.files[0].total_rows == 0
    assert run.files[0].valid_rows == 0
    assert run.files[0].invalid_rows == 0
    assert run.files[0].error_count == 1


def test_validate_stores_and_load_ids_valid_stores_csv(tmp_path):

    # Arrange: create a valid stores.csv with 2 rows
    stores_file = tmp_path / "stores.csv"
    stores_file.write_text(
        "store_id,store_name,city,state,region\n"
        "ST001,Store One Delhi,Delhi,Delhi,North\n"
        "ST002,Store Two Mumbai,Mumbai,Maharashtra,West\n",
        encoding="utf-8",
    )
    run = IngestionRun()
    discovered_files = {"stores.csv": stores_file}

    # Act: validate stores.csv and load stores IDs
    store_ids = validate_stores_and_load_ids(
        run=run, discovered_files=discovered_files, source_dir=tmp_path
    )
    # Assert: check returned store ids
    assert store_ids == {"ST001", "ST002"}

    # Assert: check metadata returned on run
    assert len(run.files) == 1
    assert run.files[0].file_name == "stores.csv"
    assert run.files[0].status == FileStatus.SUCCESS
    assert run.files[0].total_rows == 2
    assert run.files[0].valid_rows == 2
    assert run.files[0].invalid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_stores_and_load_ids_invalid_csv(tmp_path):

    # Arrange: create stores.csv with a missing required field (store_id)
    stores_file = tmp_path / "stores.csv"
    stores_file.write_text(
        "store_id,store_name,city,state,region\n"
        ",Store One Delhi,Delhi,Delhi,North\n"
        "ST002,Store Two Mumbai,Mumbai,Maharashtra,West\n",
        encoding="utf-8",
    )
    run = IngestionRun()
    discovered_files = {"stores.csv": stores_file}

    # Act: validate stores.csv and validate store IDs
    store_ids = validate_stores_and_load_ids(
        run=run, discovered_files=discovered_files, source_dir=tmp_path
    )

    # Assert: returns None instead of store_ids
    assert store_ids is None

    # Assert: records VALIDATION_FAILED on run
    assert len(run.files) == 1
    assert run.files[0].status == FileStatus.VALIDATION_FAILED
    assert run.files[0].total_rows == 2
    assert run.files[0].valid_rows == 1
    assert run.files[0].invalid_rows == 1
    assert run.files[0].error_count == 1


def test_validate_stores_and_load_ids_missing_csv(tmp_path):

    # Arrange: stores.csv is missing and already recorded by record_missing_files()
    run = IngestionRun()
    discovered_files = {"stores.csv": None}
    record_missing_files(run=run, discovered_files=discovered_files)

    # Act:
    store_ids = validate_stores_and_load_ids(
        run=run, discovered_files=discovered_files, source_dir=tmp_path
    )
    # Assert: returns None and does not add a duplicate result
    assert store_ids is None
    assert len(run.files) == 1
    assert run.files[0].file_name == "stores.csv"
    assert run.files[0].status == FileStatus.FAILED
    assert run.files[0].error_count == 1


def test_validate_employees_and_load_ids_valid_stores(tmp_path):
    employees_csv = tmp_path / "employees.csv"
    employees_csv.write_text(
        "employee_id,employee_name,store_id,role,employment_status\n"
        "E001,Aarav Demo,ST001,Sales Executive,Active\n"
        "E002,Diya Demo,ST001,Optometrist,Active\n",
        encoding="utf-8",
    )
    run = IngestionRun()
    discovered_files = {"employees.csv": employees_csv}
    employee_ids = validate_employees_and_load_ids(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        store_ids={"ST001"},
    )
    assert employee_ids == {"E001", "E002"}
    assert len(run.files) == 1
    assert run.files[0].file_name == "employees.csv"
    assert run.files[0].status == FileStatus.SUCCESS
    assert run.files[0].total_rows == 2
    assert run.files[0].valid_rows == 2
    assert run.files[0].invalid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_employees_and_load_ids_invalid_stores_reference(tmp_path):
    # Arrange: employees.csv references ST999, which is not a reference id
    employees_file = tmp_path / "employees.csv"
    employees_file.write_text(
        "employee_id,employee_name,store_id,role,employment_status\n"
        "EMP001,Asha Verma,ST999,Manager,Active\n",
        encoding="utf-8",
    )

    # Act
    run = IngestionRun()
    discovered_files = {"employees.csv": employees_file}
    store_ids = {"ST001"}
    employee_ids = validate_employees_and_load_ids(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        store_ids=store_ids,
    )

    # Assert: returns None and records VALIDATION_FAILED
    assert employee_ids is None
    assert len(run.files) == 1
    assert run.files[0].file_name == "employees.csv"
    assert run.files[0].total_rows == 1
    assert run.files[0].valid_rows == 0
    assert run.files[0].invalid_rows == 1
    assert run.files[0].error_count == 1


def test_validate_employees_and_load_ids_blocked_when_store_ids_none(tmp_path):

    # Arrange: employees.csv exists, but upstream stores_ids is None
    employees_file = tmp_path / "employees.csv"
    employees_file.write_text(
        "employee_id,employee_name,store_id,role,employment_status\n"
        "E001,Asha Verma,ST001,Manager,Active\n",
        encoding="utf-8",
    )
    run = IngestionRun()
    discovered_files = {"employees.csv": employees_file}

    # Act:
    employee_ids = validate_employees_and_load_ids(
        run=run, discovered_files=discovered_files, source_dir=tmp_path, store_ids=None
    )

    # Assert: returns None and records BLOCKED without validation rows
    assert employee_ids is None
    assert len(run.files) == 1
    assert run.files[0].file_name == "employees.csv"
    assert run.files[0].status == FileStatus.BLOCKED
    assert run.files[0].total_rows == 0
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_sales_success_with_valid_references(tmp_path):

    # Arrange:
    sales_csv = tmp_path / "sales.csv"
    sales_csv.write_text(
        "sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status\n"
        "S001,2026-01-05,E001,ST001,12500.00,Completed\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"sales.csv": sales_csv}

    # Act:
    status = validate_sales(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        store_ids={"ST001"},
        employee_ids={"E001"},
    )

    # Assert: Return Success
    assert status == FileStatus.SUCCESS
    assert len(run.files) == 1
    assert run.files[0].file_name == "sales.csv"
    assert run.files[0].status == FileStatus.SUCCESS
    assert run.files[0].total_rows == 1
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 1
    assert run.files[0].error_count == 0


def test_validate_sales_blocked_when_employee_ids_unavailable(tmp_path):

    # Arrange:
    sales_csv = tmp_path / "sales.csv"
    sales_csv.write_text(
        "sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status\n"
        "S001,2026-01-05,,ST001,12500.00,Completed\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"sales.csv": sales_csv}

    # Act:
    status = validate_sales(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        store_ids={"ST001"},
        employee_ids=None,
    )

    # Assert:
    assert status == FileStatus.BLOCKED
    assert len(run.files) == 1
    assert run.files[0].file_name == "sales.csv"
    assert run.files[0].status == FileStatus.BLOCKED
    assert run.files[0].total_rows == 0
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_sales_failed_with_unknown_employee(tmp_path):

    # Arrange:
    sales_csv = tmp_path / "sales.csv"
    sales_csv.write_text(
        "sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status\n"
        "S001,2026-01-05,E999,ST001,12500.00,Completed\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"sales.csv": sales_csv}

    # Act:
    status = validate_sales(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        store_ids={"ST001"},
        employee_ids={"E001"},
    )

    # Assert
    assert status == FileStatus.VALIDATION_FAILED
    assert len(run.files) == 1
    assert run.files[0].file_name == "sales.csv"
    assert run.files[0].status == FileStatus.VALIDATION_FAILED
    assert run.files[0].total_rows == 1
    assert run.files[0].invalid_rows == 1
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 1


def test_validate_attendance_success_with_valid_employee(tmp_path):

    # Arrange:
    attendance_csv = tmp_path / "attendance.csv"
    attendance_csv.write_text(
        "attendance_record_id,employee_id,attendance_date,attendance_status,worked_hours\n"
        "A001,E001,2026-01-05,Present,8.00\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"attendance.csv": attendance_csv}

    # Act:
    status = validate_attendance(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        employee_ids={"E001"},
    )

    # Assert
    assert status == FileStatus.SUCCESS
    assert len(run.files) == 1
    assert run.files[0].file_name == "attendance.csv"
    assert run.files[0].status == FileStatus.SUCCESS
    assert run.files[0].total_rows == 1
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 1
    assert run.files[0].error_count == 0


def test_validate_attendance_blocked_with_unavailable_employees(tmp_path):

    # Arrange:
    attendance_csv = tmp_path / "attendance.csv"
    attendance_csv.write_text(
        "attendance_record_id,employee_id,attendance_date,attendance_status,worked_hours\n"
        "A001,,2026-01-05,Present,8.00\n",
        encoding="utf-8",
    )
    run = IngestionRun()
    discovered_files = {"attendance.csv": attendance_csv}

    # Act:
    status = validate_attendance(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        employee_ids=None,
    )

    # Assert
    assert status == FileStatus.BLOCKED
    assert len(run.files) == 1
    assert run.files[0].file_name == "attendance.csv"
    assert run.files[0].status == FileStatus.BLOCKED
    assert run.files[0].total_rows == 0
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_attendance_validation_failed_with_unknown_employees(tmp_path):

    # Arrange:
    attendance_csv = tmp_path / "attendance.csv"
    attendance_csv.write_text(
        "attendance_record_id,employee_id,attendance_date,attendance_status,worked_hours\n"
        "A001,E999,2026-01-05,Present,8.00\n",
        encoding="utf-8",
    )
    run = IngestionRun()
    discovered_files = {"attendance.csv": attendance_csv}

    # Act:
    status = validate_attendance(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        employee_ids={"E001"},
    )

    # Assert
    assert status == FileStatus.VALIDATION_FAILED
    assert len(run.files) == 1
    assert run.files[0].file_name == "attendance.csv"
    assert run.files[0].status == FileStatus.VALIDATION_FAILED
    assert run.files[0].total_rows == 1
    assert run.files[0].invalid_rows == 1
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 1


def test_validate_targets_success_with_valid_employee(tmp_path):

    # Arrange:
    targets_csv = tmp_path / "targets.csv"
    targets_csv.write_text(
        "target_id,employee_id,metric_code,period_start,period_end,target_value\n"
        "T001,E001,NET_SALES,2026-01-01,2026-01-31,100000.00\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"targets.csv": targets_csv}

    # Act:
    status = validate_targets(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        employee_ids={"E001"},
    )

    # Assert
    assert status == FileStatus.SUCCESS
    assert len(run.files) == 1
    assert run.files[0].file_name == "targets.csv"
    assert run.files[0].status == FileStatus.SUCCESS
    assert run.files[0].total_rows == 1
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 1
    assert run.files[0].error_count == 0


def test_validate_targets_blocked_with_unavailable_employee(tmp_path):

    # Arrange:
    targets_csv = tmp_path / "targets.csv"
    targets_csv.write_text(
        "target_id,employee_id,metric_code,period_start,period_end,target_value\n"
        "T001,,NET_SALES,2026-01-01,2026-01-31,100000.00\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"targets.csv": targets_csv}

    # Act:
    status = validate_targets(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        employee_ids=None,
    )

    # Assert
    assert status == FileStatus.BLOCKED
    assert len(run.files) == 1
    assert run.files[0].file_name == "targets.csv"
    assert run.files[0].status == FileStatus.BLOCKED
    assert run.files[0].total_rows == 0
    assert run.files[0].invalid_rows == 0
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 0


def test_validate_targets_validation_failed_with_unknown_employee(tmp_path):

    # Arrange:
    targets_csv = tmp_path / "targets.csv"
    targets_csv.write_text(
        "target_id,employee_id,metric_code,period_start,period_end,target_value\n"
        "T001,E999,NET_SALES,2026-01-01,2026-01-31,100000.00\n",
        encoding="utf-8",
    )

    run = IngestionRun()
    discovered_files = {"targets.csv": targets_csv}

    # Act:
    status = validate_targets(
        run=run,
        discovered_files=discovered_files,
        source_dir=tmp_path,
        employee_ids={"E001"},
    )

    # Assert
    assert status == FileStatus.VALIDATION_FAILED
    assert len(run.files) == 1
    assert run.files[0].file_name == "targets.csv"
    assert run.files[0].status == FileStatus.VALIDATION_FAILED
    assert run.files[0].total_rows == 1
    assert run.files[0].invalid_rows == 1
    assert run.files[0].valid_rows == 0
    assert run.files[0].error_count == 1


def test_run_ingestion_success(tmp_path):

    # Arrange:
    source_files = {
        "stores.csv": (
            "store_id,store_name,city,state,region\n"
            "ST001,Store One,Delhi,Delhi,North\n"
        ),
        "employees.csv": (
            "employee_id,employee_name,store_id,role,employment_status\n"
            "E001,Aarav Demo,ST001,Sales Executive,Active\n"
        ),
        "sales.csv": (
            "sales_record_id,transaction_date,employee_id,store_id,"
            "net_sales_amount,transaction_status\n"
            "S001,2026-01-05,E001,ST001,12500.00,Completed\n"
        ),
        "attendance.csv": (
            "attendance_record_id,employee_id,attendance_date,"
            "attendance_status,worked_hours\n"
            "A001,E001,2026-01-05,Present,8.00\n"
        ),
        "targets.csv": (
            "target_id,employee_id,metric_code,period_start,"
            "period_end,target_value\n"
            "T001,E001,NET_SALES,2026-01-01,2026-01-31,100000.00\n"
        ),
    }

    for file_name, content in source_files.items():
        (tmp_path / file_name).write_text(content, encoding="utf-8")

    metadata_path = tmp_path / "metadata" / "ingestion_run.json"

    # Act:
    run = run_ingestion(tmp_path, metadata_path)

    # Assert: in memory ingestion result
    assert run.status == RunStatus.SUCCESS
    assert len(run.files) == 5
    assert all(result.status == FileStatus.SUCCESS for result in run.files)

    # Assert: persisted metadata
    assert metadata_path.exists()

    saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    assert saved_metadata["run_id"] == str(run.run_id)
    assert saved_metadata["status"] == RunStatus.SUCCESS.value
    assert len(saved_metadata["files"]) == 5


def test_run_ingestion_with_one_missing_file(tmp_path):

    # Arrange:
    source_files = {
        "stores.csv": (
            "store_id,store_name,city,state,region\n"
            "ST001,Store One,Delhi,Delhi,North\n"
        ),
        "employees.csv": (
            "employee_id,employee_name,store_id,role,employment_status\n"
            "E001,Aarav Demo,ST001,Sales Executive,Active\n"
        ),
        "sales.csv": (
            "sales_record_id,transaction_date,employee_id,store_id,"
            "net_sales_amount,transaction_status\n"
            "S001,2026-01-05,E001,ST001,12500.00,Completed\n"
        ),
        "attendance.csv": (
            "attendance_record_id,employee_id,attendance_date,"
            "attendance_status,worked_hours\n"
            "A001,E001,2026-01-05,Present,8.00\n"
        ),
    }

    for file_name, content in source_files.items():
        (tmp_path / file_name).write_text(content, encoding="utf-8")

    metadata_path = tmp_path / "metadata" / "ingestion_run.json"

    # Act:
    run = run_ingestion(tmp_path, metadata_path)

    # Assert: in memory ingestion result
    assert run.status == RunStatus.COMPLETED_WITH_ERRORS
    assert len(run.files) == 5

    file_statuses = {result.file_name: result.status for result in run.files}

    assert file_statuses["targets.csv"] == FileStatus.FAILED
    assert all(
        status == FileStatus.SUCCESS
        for file_name, status in file_statuses.items()
        if file_name != "targets.csv"
    )

    # Assert: persisted metadata
    assert metadata_path.exists()
    saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert saved_metadata["status"] == RunStatus.COMPLETED_WITH_ERRORS.value
    assert len(saved_metadata["files"]) == 5


def test_run_ingestion_marks_run_failed_on_unexpected_exception(tmp_path, monkeypatch):

    # Arrange:
    def raise_unexpected_error(*args, **kwargs):
        raise RuntimeError("Unexpected orchestration error")

    monkeypatch.setattr(
        "brighteyes.ingestion.orchestrator.discover_source_files",
        raise_unexpected_error,
    )

    metadata_path = tmp_path / "metadata" / "ingestion_run.json"

    # Act
    with pytest.raises(RuntimeError, match="Unexpected orchestration error"):
        run_ingestion(tmp_path, metadata_path)

    # Assert
    assert metadata_path.exists()
    saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert saved_metadata["status"] == RunStatus.FAILED.value


def test_run_ingestion_blocks_downstream_files_when_stores_invalid(tmp_path):

    # Arrange:
    source_files = {
        "stores.csv": (
            "store_id,store_name,city,state,region\n" ",Store One,Delhi,Delhi,North\n"
        ),
        "employees.csv": (
            "employee_id,employee_name,store_id,role,employment_status\n"
            "E001,Aarav Demo,ST001,Sales Executive,Active\n"
        ),
        "sales.csv": (
            "sales_record_id,transaction_date,employee_id,store_id,"
            "net_sales_amount,transaction_status\n"
            "S001,2026-01-05,E001,ST001,12500.00,Completed\n"
        ),
        "attendance.csv": (
            "attendance_record_id,employee_id,attendance_date,"
            "attendance_status,worked_hours\n"
            "A001,E001,2026-01-05,Present,8.00\n"
        ),
        "targets.csv": (
            "target_id,employee_id,metric_code,period_start,"
            "period_end,target_value\n"
            "T001,E001,NET_SALES,2026-01-01,2026-01-31,100000.00\n"
        ),
    }
    for file_name, content in source_files.items():
        (tmp_path / file_name).write_text(content, encoding="utf-8")

    metadata_path = tmp_path / "metadata" / "ingestion_run.json"

    # Act:
    run = run_ingestion(tmp_path, metadata_path)

    # Assert
    file_statuses = {result.file_name: result.status for result in run.files}
    assert run.status == RunStatus.COMPLETED_WITH_ERRORS
    assert file_statuses["stores.csv"] == FileStatus.VALIDATION_FAILED
    assert file_statuses["employees.csv"] == FileStatus.BLOCKED
    assert file_statuses["sales.csv"] == FileStatus.BLOCKED
    assert file_statuses["attendance.csv"] == FileStatus.BLOCKED
    assert file_statuses["targets.csv"] == FileStatus.BLOCKED

    # Assert persisted metadata
    assert metadata_path.exists()
    saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert saved_metadata["status"] == RunStatus.COMPLETED_WITH_ERRORS.value
    assert len(saved_metadata["files"]) == 5
