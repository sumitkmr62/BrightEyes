import csv
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

EMPLOYEES_PATH = PROJECT_ROOT / "data" / "samples" / "employees.csv"
STORES_PATH = PROJECT_ROOT / "data" / "samples" / "stores.csv"
SALES_PATH = PROJECT_ROOT / "data" / "samples" / "sales.csv"
ATTENDANCE_PATH = PROJECT_ROOT / "data" / "samples" / "attendance.csv"
TARGETS_PATH = PROJECT_ROOT / "data" / "samples" / "targets.csv"

EXPECTED_HEADERS = {
    "employees": [
        "employee_id",
        "employee_name",
        "store_id",
        "role",
        "employment_status",
    ],
    "sales": [
        "sales_record_id",
        "transaction_date",
        "employee_id",
        "store_id",
        "net_sales_amount",
        "transaction_status",
    ],
    "stores": ["store_id", "store_name", "city", "state", "region"],
    "attendance": [
        "attendance_record_id",
        "employee_id",
        "attendance_date",
        "attendance_status",
        "worked_hours",
    ],
    "targets": [
        "target_id",
        "employee_id",
        "metric_code",
        "period_start",
        "period_end",
        "target_value",
    ],
}

REQUIRED_FIELDS = {
    "employees": [
        "employee_id",
        "employee_name",
        "store_id",
        "role",
        "employment_status",
    ],
    "sales": [
        "sales_record_id",
        "transaction_date",
        "employee_id",
        "store_id",
        "net_sales_amount",
        "transaction_status",
    ],
    "stores": ["store_id", "store_name", "city", "state"],
    "attendance": [
        "attendance_record_id",
        "employee_id",
        "attendance_date",
        "attendance_status",
    ],
    "targets": [
        "target_id",
        "employee_id",
        "metric_code",
        "period_start",
        "period_end",
        "target_value",
    ],
}

KEY_FIELDS = {
    "employees": "employee_id",
    "sales": "sales_record_id",
    "stores": "store_id",
    "attendance": "attendance_record_id",
    "targets": "target_id",
}


@dataclass(frozen=True)
class ValidationIssue:
    file_name: str
    row_number: int
    field: str
    error_code: str
    message: str


@dataclass
class ValidationResult:
    file_path: Path
    total_rows: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.issues) == 0


class StructuralValidationError(Exception):
    """Raised when a source csv cannot be interpreted reliably."""


def load_store_ids(stores_path: Path) -> set[str]:
    """Load store identifiers from the stores CSV."""
    with Path(stores_path).open("r", encoding="utf-8-sig", newline="") as file:
        return {
            value
            for row in csv.DictReader(file)
            if (value := (row.get("store_id") or "").strip())
        }


def load_employee_ids(employees_path: Path) -> set[str]:
    """Load employee identifiers from employees CSV."""
    with Path(employees_path).open("r", encoding="utf-8-sig", newline="") as file:
        return {
            value
            for row in csv.DictReader(file)
            if (value := (row.get("employee_id") or "").strip())
        }


def load_reference_ids(
    stores_path: Path, employees_path: Path
) -> tuple[set[str], set[str]]:
    """Load store and employees identifiers."""
    store_ids = load_store_ids(stores_path)
    employee_ids = load_employee_ids(employees_path)

    return store_ids, employee_ids


def build_file_configs(
    store_ids: set[str], employee_ids: set[str], source_dir: Path | None = None
) -> dict[str, dict]:
    """Build validation settings for each supported CSV."""

    if source_dir is None:
        source_paths = {
            "employees": EMPLOYEES_PATH,
            "sales": SALES_PATH,
            "stores": STORES_PATH,
            "attendance": ATTENDANCE_PATH,
            "targets": TARGETS_PATH,
        }
    else:
        source_dir = Path(source_dir)
        source_paths = {
            "employees": source_dir / "employees.csv",
            "sales": source_dir / "sales.csv",
            "stores": source_dir / "stores.csv",
            "attendance": source_dir / "attendance.csv",
            "targets": source_dir / "targets.csv",
        }
    return {
        "employees": {
            "path": source_paths["employees"],
            "expected_headers": EXPECTED_HEADERS["employees"],
            "required_fields": REQUIRED_FIELDS["employees"],
            "key_field": KEY_FIELDS["employees"],
            "foreign_key_checks": {"store_id": store_ids},
        },
        "sales": {
            "path": source_paths["sales"],
            "expected_headers": EXPECTED_HEADERS["sales"],
            "required_fields": REQUIRED_FIELDS["sales"],
            "key_field": KEY_FIELDS["sales"],
            "foreign_key_checks": {"store_id": store_ids, "employee_id": employee_ids},
            "date_fields": {"transaction_date": "%Y-%m-%d"},
            "decimal_fields": ["net_sales_amount"],
            "allowed_values": {"transaction_status": {"Completed"}},
        },
        "stores": {
            "path": source_paths["stores"],
            "expected_headers": EXPECTED_HEADERS["stores"],
            "required_fields": REQUIRED_FIELDS["stores"],
            "key_field": KEY_FIELDS["stores"],
        },
        "attendance": {
            "path": source_paths["attendance"],
            "expected_headers": EXPECTED_HEADERS["attendance"],
            "required_fields": REQUIRED_FIELDS["attendance"],
            "key_field": KEY_FIELDS["attendance"],
            "foreign_key_checks": {"employee_id": employee_ids},
            "date_fields": {"attendance_date": "%Y-%m-%d"},
            "decimal_fields": ["worked_hours"],
        },
        "targets": {
            "path": source_paths["targets"],
            "expected_headers": EXPECTED_HEADERS["targets"],
            "required_fields": REQUIRED_FIELDS["targets"],
            "key_field": KEY_FIELDS["targets"],
            "foreign_key_checks": {"employee_id": employee_ids},
            "date_fields": {"period_start": "%Y-%m-%d", "period_end": "%Y-%m-%d"},
            "decimal_fields": ["target_value"],
        },
    }


def find_duplicate_values(rows: list[dict], key_field: str) -> list[tuple[str, int]]:
    """
    Return each repeated non-empty key value and its csv row number.
    """
    duplicates = []
    seen_values = set()

    for row_number, row in enumerate(rows, start=2):
        value = (row.get(key_field) or "").strip()

        if not value:
            continue

        if value in seen_values:
            duplicates.append((value, row_number))
        else:
            seen_values.add(value)

    return duplicates


def _append_issue(
    result: ValidationResult,
    file_name: str,
    row_number: int,
    field_name: str,
    error_code: str,
    message: str,
) -> None:
    result.issues.append(
        ValidationIssue(
            file_name=file_name,
            row_number=row_number,
            field=field_name,
            error_code=error_code,
            message=message,
        )
    )


def _validate_required_fields(
    row: dict,
    required_fields: list[str],
    result: ValidationResult,
    file_name: str,
    row_number: int,
) -> None:
    for field_name in required_fields:
        value = row.get(field_name)

        if value is None or not value.strip():
            _append_issue(
                result,
                file_name,
                row_number,
                field_name,
                "MISSING_REQUIRED_FIELD",
                f"Required field: '{field_name}' is missing or blank.",
            )


def _validate_date_fields(
    row: dict,
    row_number: int,
    file_name: str,
    date_fields: dict[str, str] | None,
    result: ValidationResult,
) -> None:
    for field_name, date_format in (date_fields or {}).items():
        value = (row.get(field_name) or "").strip()

        if not value:
            continue

        try:
            datetime.strptime(value, date_format)
        except ValueError:
            _append_issue(
                result=result,
                file_name=file_name,
                row_number=row_number,
                field_name=field_name,
                error_code="INVALID_DATE_FORMAT",
                message=f"Invalid date value '{value}'. Expected format '{date_format}'.",
            )


def _validate_decimal_fields(
    file_name: str,
    decimal_fields: list[str] | None,
    row: dict,
    row_number: int,
    result: ValidationResult,
) -> None:
    for field_name in decimal_fields or []:
        value = (row.get(field_name) or "").strip()

        if not value:
            continue

        try:
            decimal_value = Decimal(value)
            if not decimal_value.is_finite():
                raise InvalidOperation
        except InvalidOperation:
            _append_issue(
                result=result,
                file_name=file_name,
                row_number=row_number,
                field_name=field_name,
                error_code="INVALID_DECIMAL",
                message=f"Invalid decimal value '{value}.'",
            )


def _validate_allowed_values(
    file_name: str,
    row: dict,
    row_number: int,
    allowed_values: dict[str, set[str]] | None,
    result: ValidationResult,
) -> None:
    for field_name, allowed_set in (allowed_values or {}).items():
        value = (row.get(field_name) or "").strip()

        if value and value not in allowed_set:
            _append_issue(
                result=result,
                file_name=file_name,
                row_number=row_number,
                field_name=field_name,
                error_code="INVALID_ALLOWED_VALUE",
                message=f"Invalid value '{value}' for field '{field_name}'. "
                f"Allowed values: {sorted(allowed_set)}.",
            )


def _validate_foreign_keys(
    file_name: str,
    row: dict,
    row_number: int,
    foreign_key_checks: dict[str, set[str]] | None,
    result: ValidationResult,
) -> None:
    for field_name, valid_values in (foreign_key_checks or {}).items():
        value = (row.get(field_name) or "").strip()

        if value and value not in valid_values:
            _append_issue(
                result=result,
                file_name=file_name,
                row_number=row_number,
                field_name=field_name,
                error_code="FOREIGN_KEY_VIOLATION",
                message=f"Unknown reference: '{value}' for field '{field_name}'.",
            )


def _validate_row_structure(
    row: dict, result: ValidationResult, file_name: str, row_number: int
) -> None:
    if None in row:
        _append_issue(
            result,
            file_name,
            row_number,
            "__extra_values__",
            "EXTRA_CSV_VALUES",
            f"Extra csv values found: {row[None]}",
        )


def validate_csv(
    path: Path,
    expected_headers: list[str],
    required_fields: list[str],
    key_field: str,
    foreign_key_checks: dict[str, set[str]] | None = None,
    date_fields: dict[str, str] | None = None,
    decimal_fields: list[str] | None = None,
    allowed_values: dict[str, set[str]] | None = None,
) -> ValidationResult:
    """Validate CSV structure and configured record-level rules."""
    result = ValidationResult(file_path=path)

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != expected_headers:
            raise StructuralValidationError(
                f"Header mismatch in {path.name}. "
                f"Expected: {expected_headers}, found: {reader.fieldnames}"
            )

        rows = list(reader)
        result.total_rows = len(rows)

        for row_number, row in enumerate(rows, start=2):
            _validate_row_structure(row, result, path.name, row_number)
            _validate_required_fields(
                row, required_fields, result, path.name, row_number
            )
            _validate_date_fields(row, row_number, path.name, date_fields, result)
            _validate_decimal_fields(path.name, decimal_fields, row, row_number, result)
            _validate_allowed_values(path.name, row, row_number, allowed_values, result)
            _validate_foreign_keys(
                path.name, row, row_number, foreign_key_checks, result
            )

        for duplicate_value, row_number in find_duplicate_values(rows, key_field):
            _append_issue(
                result=result,
                file_name=path.name,
                row_number=row_number,
                field_name=key_field,
                error_code="DUPLICATE_KEY",
                message=f"Duplicate value: '{duplicate_value}' for key field {key_field}",
            )

        return result


def main() -> None:
    store_ids, employee_ids = load_reference_ids(STORES_PATH, EMPLOYEES_PATH)
    file_configs = build_file_configs(store_ids, employee_ids)
    for config in file_configs.values():
        result = validate_csv(**config)
        print(
            f"{result.file_path.name}: "
            f"{result.total_rows} rows, "
            f"{len(result.issues)} issues."
        )


if __name__ == "__main__":
    main()
