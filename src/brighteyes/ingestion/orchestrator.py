from pathlib import Path
from brighteyes.ingestion.metadata import (
    IngestionRun,
    IngestionFileResult,
    FileStatus,
)
from brighteyes.ingestion.source_validator import (
    build_file_configs,
    load_store_ids,
    load_employee_ids,
    ValidationResult,
    validate_csv,
    StructuralValidationError,
)

EXPECTED_SOURCE_FILES = (
    "stores.csv",
    "employees.csv",
    "sales.csv",
    "attendance.csv",
    "targets.csv",
)


def start_ingestion_run(source_dir: Path) -> IngestionRun:
    """Validate the source directory and create a new ingestion run."""

    source_dir = Path(source_dir)

    if not source_dir.exists():
        raise FileNotFoundError(f"Source directory does not exist: {source_dir}")

    if not source_dir.is_dir():
        raise NotADirectoryError(f"Source path is not a directory: {source_dir}")

    run = IngestionRun()

    return run


def discover_source_files(source_dir: Path) -> dict[str, Path | None]:
    """
    Identify available and missing expected source files.
    """

    discovered_files = {}

    for file_name in EXPECTED_SOURCE_FILES:
        file_path = source_dir / file_name
        if file_path.is_file():
            discovered_files[file_name] = file_path
        else:
            discovered_files[file_name] = None

    return discovered_files


def record_missing_files(
    run: IngestionRun, discovered_files: dict[str, Path | None]
) -> None:
    for file_name, file_path in discovered_files.items():

        if file_path is None:
            file_result = IngestionFileResult(
                file_name=file_name,
                status=FileStatus.FAILED,
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                error_count=1,
            )
            run.add_file_result(file_result)


def record_validation_result(
    run: IngestionRun, file_name: str, result: ValidationResult
) -> FileStatus:
    invalid_rows_numbers = {issue.row_number for issue in result.issues}
    invalid_rows = len(invalid_rows_numbers)
    valid_rows = result.total_rows - invalid_rows

    status = FileStatus.SUCCESS if result.is_valid else FileStatus.VALIDATION_FAILED

    file_result = IngestionFileResult(
        file_name=file_name,
        status=status,
        total_rows=result.total_rows,
        valid_rows=valid_rows,
        invalid_rows=invalid_rows,
        error_count=len(result.issues),
    )
    run.add_file_result(file_result)

    return status


def validate_source_file(run: IngestionRun, file_name: str, config: dict) -> FileStatus:
    """Validate a single source CSV and register its outcome on the ingestion run."""
    try:
        result = validate_csv(**config)

    except StructuralValidationError:
        run.add_file_result(
            IngestionFileResult(
                file_name=file_name,
                status=FileStatus.VALIDATION_FAILED,
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                error_count=1,
            )
        )
        return FileStatus.VALIDATION_FAILED
    except FileNotFoundError:
        run.add_file_result(
            IngestionFileResult(
                file_name=file_name,
                status=FileStatus.FAILED,
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                error_count=1,
            )
        )
        return FileStatus.FAILED

    return record_validation_result(run, file_name, result)


def validate_stores_and_load_ids(
    run: IngestionRun, discovered_files: dict[str, Path | None], source_dir: Path
) -> set[str] | None:
    """Validate stores and load store IDs only when validation succeeds."""
    stores_path = discovered_files["stores.csv"]

    if stores_path is None:
        return None

    file_configs = build_file_configs(
        store_ids=set(), employee_ids=set(), source_dir=source_dir
    )

    status = validate_source_file(run, "stores.csv", file_configs["stores"])

    if status != FileStatus.SUCCESS:
        return None

    return load_store_ids(stores_path)


def validate_employees_and_load_ids(
    run: IngestionRun,
    discovered_files: dict[str, Path | None],
    source_dir: Path,
    store_ids: set[str] | None,
) -> set[str] | None:
    """Validate employees and load employee ids when stores are valid."""
    employees_path = discovered_files["employees.csv"]
    if employees_path is None:
        return None

    if store_ids is None:
        run.add_file_result(
            IngestionFileResult(
                file_name="employees.csv",
                status=FileStatus.BLOCKED,
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                error_count=0,
            )
        )
        return None
    file_configs = build_file_configs(
        store_ids=store_ids, employee_ids=set(), source_dir=source_dir
    )
    status = validate_source_file(
        run=run, file_name="employees.csv", config=file_configs["employees"]
    )
    if status != FileStatus.SUCCESS:
        return None
    return load_employee_ids(employees_path)


def validate_attendance(
    run: IngestionRun,
    discovered_files: dict[str, Path | None],
    source_dir: Path,
    employee_ids: set[str] | None,
) -> FileStatus | None:
    """Validate attendance using successfully loaded employee ids."""

    attendance_path = discovered_files["attendance.csv"]

    # missing files are already registered by record_missing_files().
    if attendance_path is None:
        return None

    # Attendance cannot be validated without valid employee references.
    if employee_ids is None:
        run.add_file_result(
            IngestionFileResult(
                file_name="attendance.csv",
                status=FileStatus.BLOCKED,
                total_rows=0,
                invalid_rows=0,
                valid_rows=0,
                error_count=0,
            )
        )
        return FileStatus.BLOCKED

    file_configs = build_file_configs(
        store_ids=set(),
        employee_ids=employee_ids,
        source_dir=source_dir,
    )

    return validate_source_file(
        run=run, file_name="attendance.csv", config=file_configs["attendance"]
    )


def validate_sales(
    run: IngestionRun,
    discovered_files: dict[str, Path | None],
    source_dir: Path,
    store_ids: set[str] | None,
    employee_ids: set[str] | None,
) -> FileStatus | None:
    """Validates sales using successfully loaded store and employee IDs."""

    sales_path = discovered_files["sales.csv"]

    # missing files are already registered by record_missing_files().
    if sales_path is None:
        return None

    # sales cannot be validated if either upstream dependency failed.
    if store_ids is None or employee_ids is None:
        run.add_file_result(
            IngestionFileResult(
                file_name="sales.csv",
                status=FileStatus.BLOCKED,
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                error_count=0,
            )
        )
        return FileStatus.BLOCKED

    file_configs = build_file_configs(
        store_ids=store_ids, employee_ids=employee_ids, source_dir=source_dir
    )

    return validate_source_file(
        run=run, file_name="sales.csv", config=file_configs["sales"]
    )


def validate_targets(
    run: IngestionRun,
    discovered_files: dict[str, Path | None],
    source_dir: Path,
    employee_ids: set[str] | None,
) -> FileStatus | None:
    """Validates targets using successfully loaded employee IDs."""

    targets_path = discovered_files["targets.csv"]

    # missing files are already registered by record_missing_files().
    if targets_path is None:
        return None

    # targets cannot be validated if employee dependency failed.
    if employee_ids is None:
        run.add_file_result(
            IngestionFileResult(
                file_name="targets.csv",
                status=FileStatus.BLOCKED,
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                error_count=0,
            )
        )
        return FileStatus.BLOCKED

    file_configs = build_file_configs(
        store_ids=set(), employee_ids=employee_ids, source_dir=source_dir
    )

    return validate_source_file(
        run=run, file_name="targets.csv", config=file_configs["targets"]
    )


def run_ingestion(source_dir: Path, metadata_path: Path) -> IngestionRun:
    """Execute the complete CSV ingestion workflow."""

    source_dir = Path(source_dir)
    metadata_path = Path(metadata_path)

    run = start_ingestion_run(source_dir)

    try:
        discovered_files = discover_source_files(source_dir)

        record_missing_files(run, discovered_files)

        store_ids = validate_stores_and_load_ids(run, discovered_files, source_dir)

        employee_ids = validate_employees_and_load_ids(
            run, discovered_files, source_dir, store_ids
        )

        validate_sales(run, discovered_files, source_dir, store_ids, employee_ids)
        validate_attendance(run, discovered_files, source_dir, employee_ids)
        validate_targets(run, discovered_files, source_dir, employee_ids)

    except Exception:
        run.fail()
        try:
            run.save_json(metadata_path)
        except Exception:
            pass
        raise

    run.complete()
    run.save_json(metadata_path)

    return run
