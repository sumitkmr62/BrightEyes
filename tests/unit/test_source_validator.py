import pytest
import os
import sys
import subprocess
from pathlib import Path
from textwrap import dedent
from brighteyes.ingestion.source_validator import (
    EMPLOYEES_PATH,
    SALES_PATH,
    STORES_PATH,
    ATTENDANCE_PATH,
    TARGETS_PATH,
    EXPECTED_HEADERS,
    REQUIRED_FIELDS,
    validate_csv,
    load_store_ids,
    load_employee_ids,
    load_reference_ids,
    build_file_configs,
    StructuralValidationError,
    ValidationResult,
)


def test_valid_csv_passes(tmp_path, capsys):
    csv_file = tmp_path / "valid.csv"
    csv_file.write_text(
        "store_id,store_name\nST001,BrightEyes Demo Store\n", encoding="utf-8"
    )
    validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    captured = capsys.readouterr()
    assert captured.out == ""


def test_missing_required_field_is_reported(tmp_path):
    csv_file = tmp_path / "missing_field.csv"
    csv_file.write_text("store_id,store_name\n,Demo Store\n", encoding="utf-8")
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    assert len(validation_result.issues) == 1

    issue = validation_result.issues[0]

    assert issue.file_name == "missing_field.csv"
    assert issue.row_number == 2
    assert issue.field == "store_id"
    assert issue.error_code == "MISSING_REQUIRED_FIELD"
    assert "store_id" in issue.message


def test_duplicate_key_is_reported(tmp_path):
    csv_file = tmp_path / "duplicate_key.csv"
    csv_file.write_text(
        "store_id,store_name\nST001,Store One\nST001,Store Two\n",
        encoding="utf-8",
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]

    assert issue.file_name == "duplicate_key.csv"
    assert issue.row_number == 3
    assert issue.field == "store_id"
    assert issue.error_code == "DUPLICATE_KEY"
    assert "ST001" in issue.message


def test_header_mismatch_is_reported(tmp_path):
    csv_file = tmp_path / "header_mismatch.csv"
    csv_file.write_text(
        "store_id,store_name_changed\nST001,BrightEyes Demo Store\n", encoding="utf-8"
    )
    with pytest.raises(StructuralValidationError) as exc_info:
        validate_csv(
            path=csv_file,
            expected_headers=["store_id", "store_name"],
            required_fields=["store_id", "store_name"],
            key_field="store_id",
        )
    assert "Header mismatch" in str(exc_info.value)
    assert "header_mismatch.csv" in str(exc_info.value)


def test_foreign_key_violation_is_reported(tmp_path):
    csv_file = tmp_path / "foreign_key_violation.csv"
    csv_file.write_text(
        "store_id,store_name\nST004,BrightEyes Demo Store\n", encoding="utf-8"
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
        foreign_key_checks={"store_id": {"ST001", "ST002", "ST003"}},
    )
    assert len(validation_result.issues) == 1

    issue = validation_result.issues[0]

    assert issue.file_name == "foreign_key_violation.csv"
    assert issue.row_number == 2
    assert issue.field == "store_id"
    assert issue.error_code == "FOREIGN_KEY_VIOLATION"
    assert "Unknown reference: 'ST004'" in issue.message


def test_invalid_transaction_status_is_reported(tmp_path, capsys):
    csv_file = tmp_path / "invalid_transaction_status.csv"
    csv_file.write_text(
        dedent("""\
        sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status
        S001,2026-11-28,E001,ST001,1000.00,Pending
        """),
        encoding="utf-8",
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        required_fields=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        key_field="sales_record_id",
        allowed_values={"transaction_status": {"Completed"}},
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.file_name == "invalid_transaction_status.csv"
    assert issue.row_number == 2
    assert issue.field == "transaction_status"
    assert issue.error_code == "INVALID_ALLOWED_VALUE"
    assert "Pending" in issue.message


def test_invalid_transaction_date_format(tmp_path, capsys):
    csv_file = tmp_path / "invalid_transaction_date_format.csv"
    csv_file.write_text(
        dedent(
            """sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status
               S001,2026-28-11,E001,ST001,1000.00,Completed"""
        ),
        encoding="utf-8",
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        required_fields=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        key_field="sales_record_id",
        allowed_values={"transaction_status": {"Completed"}},
        date_fields={"transaction_date": "%Y-%m-%d"},
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.file_name == "invalid_transaction_date_format.csv"
    assert issue.row_number == 2
    assert issue.field == "transaction_date"
    assert issue.error_code == "INVALID_DATE_FORMAT"
    assert "Invalid date value" in issue.message


def test_invalid_net_sales_amount(tmp_path):
    csv_file = tmp_path / "invalid_sales_amount.csv"
    csv_file.write_text(
        dedent(
            """sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status
               S001,2026-11-28,E001,ST001,8400.00_test,Completed"""
        ),
        encoding="utf-8",
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        required_fields=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        key_field="sales_record_id",
        allowed_values={"transaction_status": {"Completed"}},
        date_fields={"transaction_date": "%Y-%m-%d"},
        decimal_fields=["net_sales_amount"],
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.file_name == "invalid_sales_amount.csv"
    assert issue.row_number == 2
    assert issue.field == "net_sales_amount"
    assert issue.error_code == "INVALID_DECIMAL"
    assert "8400.00_test" in issue.message


def test_valid_net_sales_amount_passes(tmp_path, capsys):
    csv_file = tmp_path / "valid_sales_amount.csv"
    csv_file.write_text(
        dedent(
            """sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status
               S001,2026-11-28,E001,ST001,8400.00,Completed"""
        ),
        encoding="utf-8",
    )
    validate_csv(
        path=csv_file,
        expected_headers=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        required_fields=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        key_field="sales_record_id",
        allowed_values={"transaction_status": {"Completed"}},
        date_fields={"transaction_date": "%Y-%m-%d"},
        decimal_fields=["net_sales_amount"],
    )
    captured = capsys.readouterr()
    assert captured.out == ""


def test_missing_source_file_raises_error(tmp_path):
    missing_file = tmp_path / "missing_source_file.csv"
    with pytest.raises(FileNotFoundError):
        validate_csv(
            path=missing_file,
            expected_headers=["store_id", "store_name"],
            required_fields=["store_id", "store_name"],
            key_field="store_id",
        )


def test_extra_csv_values_are_reported(tmp_path):
    csv_file = tmp_path / "extra_values.csv"
    csv_file.write_text(
        "store_id,store_name\nST001,BrightEyes Demo Store,unexpected\n",
        encoding="utf-8",
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.file_name == "extra_values.csv"
    assert issue.row_number == 2
    assert issue.field == "__extra_values__"
    assert issue.error_code == "EXTRA_CSV_VALUES"
    assert "unexpected" in issue.message


def test_missing_trailing_csv_value_is_reported(tmp_path):
    csv_file = tmp_path / "missing_trailing_value.csv"
    csv_file.write_text("store_id,store_name\nST001\n", encoding="utf-8")
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.file_name == "missing_trailing_value.csv"
    assert issue.row_number == 2
    assert issue.field == "store_name"
    assert issue.error_code == "MISSING_REQUIRED_FIELD"
    assert "store_name" in issue.message


def test_header_only_csv_passes(tmp_path, capsys):
    csv_file = tmp_path / "header_only.csv"
    csv_file.write_text("store_id,store_name\n", encoding="utf-8")
    validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    captured = capsys.readouterr()
    assert captured.out == ""


def test_duplicate_keys_with_extra_whitespace_is_reported(tmp_path):
    csv_file = tmp_path / "duplicate_key_whitespace.csv"
    csv_file.write_text(
        "store_id,store_name\nST001,Store One\n ST001 ,Store Two\n", encoding="utf-8"
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.file_name == "duplicate_key_whitespace.csv"
    assert issue.row_number == 3
    assert issue.field == "store_id"
    assert issue.error_code == "DUPLICATE_KEY"
    assert "ST001" in issue.message


def test_utf8_bom_in_header_is_handeled(tmp_path, capsys):
    csv_file = tmp_path / "utf8_bom.csv"
    csv_file.write_text(
        "store_id,store_name\nST001,BrightEyes Demo Store\n", encoding="utf-8-sig"
    )
    validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    captured = capsys.readouterr()
    assert captured.out == ""


def test_import_does_not_read_reference_csvs():
    project_root = Path(__file__).resolve().parents[2]
    source_dir = project_root / "src"

    script = dedent("""\
    from pathlib import Path
    original_open = Path.open
    def guarded_open(self, *args, **kwargs):
        if self.name in {"stores.csv", "employees.csv"}:
            raise AssertionError(f"Unexpected file read during import: {self}")
        return original_open(self, *args, **kwargs)
        
    Path.open = guarded_open
    
    import brighteyes.ingestion.source_validator 
    """)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(source_dir)

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_load_store_ids_independently(tmp_path):
    stores_file = tmp_path / "stores.csv"
    stores_file.write_text(
        "store_id,store_name\n"
        "ST001,Store One\n"
        "ST002,Store Two\n"
        "ST001,Duplicate Store\n"
        ",Blank Store\n",
        encoding="utf-8",
    )

    assert load_store_ids(stores_file) == {"ST001", "ST002"}


def test_load_employee_ids_independently(tmp_path):
    employees_file = tmp_path / "employees.csv"
    employees_file.write_text(
        "employee_id,employee_name\n"
        "E001,Employee One\n"
        "E002,Employee Two\n"
        "E001,Duplicate Employee\n"
        ",Blank Employee"
    )
    assert load_employee_ids(employees_file) == {"E001", "E002"}


def test_load_reference_ids_passed(tmp_path):
    csv_stores_file = tmp_path / "stores.csv"
    csv_employees_file = tmp_path / "employees.csv"

    csv_stores_file.write_text(
        "store_id,store_name\nST001,Store One\nST002,Store Two\n", encoding="utf-8"
    )

    csv_employees_file.write_text(
        dedent("""\
            employee_id,employee_name,store_id,role,employment_status
            E001,Aarav Demo,ST001,Sales Executive,Active
            E002,Diya Demo,ST001,Sales Executive,Active"""),
        encoding="utf-8",
    )
    store_ids, employee_ids = load_reference_ids(csv_stores_file, csv_employees_file)
    assert store_ids == {"ST001", "ST002"}
    assert employee_ids == {"E001", "E002"}


def test_load_reference_ids_strip_whitespace(tmp_path):
    csv_stores_file = tmp_path / "stores.csv"
    csv_employees_file = tmp_path / "employees.csv"

    csv_stores_file.write_text(
        "store_id,store_name\n" " ST001 ,Store One\n" "ST002,Store Two\n",
        encoding="utf-8",
    )
    csv_employees_file.write_text(
        "employee_id,employee_name,store_id,role,employment_status\n"
        " E001 ,Aarav Demo,ST001,Sales Executive,Active\n"
        "E002 ,Diya Demo,ST001,Sales Executive,Active\n",
        encoding="utf-8",
    )
    store_ids, employees_ids = load_reference_ids(csv_stores_file, csv_employees_file)
    assert store_ids == {"ST001", "ST002"}
    assert employees_ids == {"E001", "E002"}


def test_build_file_configs_uses_default_sample_paths():
    store_ids = {"ST001", "ST002"}
    employees_ids = {"E001", "E002"}

    configs = build_file_configs(store_ids, employees_ids)

    assert configs["employees"]["path"] == EMPLOYEES_PATH
    assert configs["sales"]["path"] == SALES_PATH
    assert configs["stores"]["path"] == STORES_PATH
    assert configs["attendance"]["path"] == ATTENDANCE_PATH
    assert configs["targets"]["path"] == TARGETS_PATH


def test_build_file_configs_uses_custom_source_directory(tmp_path):
    store_ids = {"ST001", "ST002"}
    employees_ids = {"E001", "E002"}

    configs = build_file_configs(store_ids, employees_ids, source_dir=tmp_path)

    for dataset_name in ("employees", "stores", "sales", "attendance", "targets"):
        assert configs[dataset_name]["path"] == (tmp_path / f"{dataset_name}.csv")


def test_build_file_config():
    store_ids = {"ST001", "ST002"}
    employee_ids = {"E001", "E002"}

    configs = build_file_configs(store_ids, employee_ids)

    assert set(configs.keys()) == {
        "employees",
        "sales",
        "stores",
        "attendance",
        "targets",
    }

    # Employee configuration
    assert configs["employees"]["expected_headers"] == [
        "employee_id",
        "employee_name",
        "store_id",
        "role",
        "employment_status",
    ]
    assert configs["employees"]["required_fields"] == [
        "employee_id",
        "employee_name",
        "store_id",
        "role",
        "employment_status",
    ]
    assert configs["employees"]["key_field"] == "employee_id"
    assert configs["employees"]["foreign_key_checks"] == {"store_id": store_ids}

    # Sales configuration
    assert configs["sales"]["expected_headers"] == [
        "sales_record_id",
        "transaction_date",
        "employee_id",
        "store_id",
        "net_sales_amount",
        "transaction_status",
    ]
    assert configs["sales"]["required_fields"] == [
        "sales_record_id",
        "transaction_date",
        "employee_id",
        "store_id",
        "net_sales_amount",
        "transaction_status",
    ]
    assert configs["sales"]["key_field"] == "sales_record_id"
    assert configs["sales"]["foreign_key_checks"] == {
        "store_id": store_ids,
        "employee_id": employee_ids,
    }
    assert configs["sales"]["date_fields"] == {"transaction_date": "%Y-%m-%d"}
    assert configs["sales"]["decimal_fields"] == ["net_sales_amount"]
    assert configs["sales"]["allowed_values"] == {"transaction_status": {"Completed"}}

    # Store configuration
    assert configs["stores"]["expected_headers"] == [
        "store_id",
        "store_name",
        "city",
        "state",
        "region",
    ]
    assert configs["stores"]["required_fields"] == [
        "store_id",
        "store_name",
        "city",
        "state",
    ]
    assert configs["stores"]["key_field"] == "store_id"

    # Attendance configuration
    attendance_config = configs["attendance"]
    assert attendance_config["key_field"] == "attendance_record_id"
    assert attendance_config["foreign_key_checks"] == {"employee_id": employee_ids}
    assert attendance_config["date_fields"] == {"attendance_date": "%Y-%m-%d"}
    assert attendance_config["decimal_fields"] == ["worked_hours"]
    assert attendance_config["expected_headers"] == EXPECTED_HEADERS["attendance"]
    assert attendance_config["required_fields"] == REQUIRED_FIELDS["attendance"]

    # Target configuration
    targets_config = configs["targets"]

    assert targets_config["key_field"] == "target_id"
    assert targets_config["foreign_key_checks"] == {"employee_id": employee_ids}
    assert targets_config["date_fields"] == {
        "period_start": "%Y-%m-%d",
        "period_end": "%Y-%m-%d",
    }
    assert targets_config["decimal_fields"] == ["target_value"]
    assert targets_config["expected_headers"] == EXPECTED_HEADERS["targets"]
    assert targets_config["required_fields"] == REQUIRED_FIELDS["targets"]


def test_valid_attendance_csv_passes(tmp_path):
    csv_file = tmp_path / "attendance.csv"
    csv_file.write_text(
        "attendance_record_id,employee_id,attendance_date,attendance_status,worked_hours\n"
        "A001,E001,2026-01-05,Present,8.00\n",
        encoding="utf-8",
    )
    result = validate_csv(
        path=csv_file,
        expected_headers=EXPECTED_HEADERS["attendance"],
        required_fields=REQUIRED_FIELDS["attendance"],
        key_field="attendance_record_id",
        foreign_key_checks={"employee_id": {"E001"}},
        date_fields={"attendance_date": "%Y-%m-%d"},
        decimal_fields=["worked_hours"],
    )
    assert result.is_valid
    assert result.total_rows == 1
    assert result.issues == []


def test_valid_targets_csv_passes(tmp_path):
    csv_file = tmp_path / "targets.csv"
    csv_file.write_text(
        "target_id,employee_id,metric_code,period_start,period_end,target_value\n"
        "T001,E001,NET_SALES,2026-01-01,2026-01-31,100000.00\n",
        encoding="utf-8",
    )
    result = validate_csv(
        path=csv_file,
        expected_headers=EXPECTED_HEADERS["targets"],
        required_fields=REQUIRED_FIELDS["targets"],
        key_field="target_id",
        foreign_key_checks={"employee_id": {"E001"}},
        date_fields={"period_start": "%Y-%m-%d", "period_end": "%Y-%m-%d"},
        decimal_fields=["target_value"],
    )
    assert result.is_valid
    assert result.total_rows == 1
    assert result.issues == []


def test_attendance_unknown_employee_is_rejected(tmp_path):
    csv_file = tmp_path / "attendance.csv"
    csv_file.write_text(
        "attendance_record_id,employee_id,attendance_date,attendance_status,worked_hours\n"
        "A001,E999,2026-01-05,Present,8.00\n",
        encoding="utf-8",
    )

    result = validate_csv(
        path=csv_file,
        expected_headers=EXPECTED_HEADERS["attendance"],
        required_fields=REQUIRED_FIELDS["attendance"],
        key_field="attendance_record_id",
        foreign_key_checks={"employee_id": {"E001"}},
        date_fields={"attendance_date": "%Y-%m-%d"},
        decimal_fields=["worked_hours"],
    )
    assert any(
        issue.error_code == "FOREIGN_KEY_VIOLATION" and issue.field == "employee_id"
        for issue in result.issues
    )


def test_attendance_blank_worked_hours_is_allowed(tmp_path):
    csv_file = tmp_path / "attendance.csv"
    csv_file.write_text(
        "attendance_record_id,employee_id,attendance_date,attendance_status,worked_hours\n"
        "A001,E001,2026-01-05,Present,\n",
        encoding="utf-8",
    )

    result = validate_csv(
        path=csv_file,
        expected_headers=EXPECTED_HEADERS["attendance"],
        required_fields=REQUIRED_FIELDS["attendance"],
        key_field="attendance_record_id",
        foreign_key_checks={"employee_id": {"E001"}},
        date_fields={"attendance_date": "%Y-%m-%d"},
        decimal_fields=["worked_hours"],
    )

    assert result.is_valid
    assert result.total_rows == 1
    assert result.issues == []


def test_validate_csv_returns_validation_result(tmp_path):
    csv_file = tmp_path / "valid.csv"
    csv_file.write_text(
        "store_id,store_name\nST001,Store One\nST002,Store Two\n", encoding="utf-8"
    )

    validation_result = validate_csv(
        path=csv_file,
        expected_headers=["store_id", "store_name"],
        required_fields=["store_id", "store_name"],
        key_field="store_id",
    )
    assert isinstance(validation_result, ValidationResult)
    assert validation_result.file_path == csv_file
    assert validation_result.total_rows == 2
    assert validation_result.issues == []


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_net_sales_amount_is_rejected(tmp_path, amount):
    csv_file = tmp_path / "non_finite_sales_amount.csv"
    csv_file.write_text(
        (
            "sales_record_id,transaction_date,employee_id,store_id,net_sales_amount,transaction_status\n"
            f"S001,2026-11-28,E001,ST001,{amount},Completed\n"
        ),
        encoding="utf-8",
    )
    validation_result = validate_csv(
        path=csv_file,
        expected_headers=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        required_fields=[
            "sales_record_id",
            "transaction_date",
            "employee_id",
            "store_id",
            "net_sales_amount",
            "transaction_status",
        ],
        key_field="sales_record_id",
        date_fields={"transaction_date": "%Y-%m-%d"},
        decimal_fields=["net_sales_amount"],
    )
    assert len(validation_result.issues) == 1
    issue = validation_result.issues[0]
    assert issue.field == "net_sales_amount"
    assert issue.error_code == "INVALID_DECIMAL"
    assert amount in issue.message
