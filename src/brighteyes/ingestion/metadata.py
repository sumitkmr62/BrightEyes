import json
import tempfile
import uuid

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path


class RunStatus(str, Enum):
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS"
    FAILED = "FAILED"


class FileStatus(str, Enum):
    SUCCESS = "SUCCESS"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class IngestionFileResult:
    file_name: str
    status: FileStatus
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    error_count: int = 0

    def __post_init__(self) -> None:
        if not self.file_name.strip():
            raise ValueError("file_name cannot be empty.")

        counts = (self.total_rows, self.valid_rows, self.invalid_rows, self.error_count)

        if any(count < 0 for count in counts):
            raise ValueError("Metadata counts cannot be negative.")

        if self.total_rows != self.valid_rows + self.invalid_rows:
            raise ValueError("total_rows must be equal to valid_rows + invalid_rows.")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass
class IngestionRun:
    run_id: str = field(default_factory=lambda: f"run-{uuid.uuid4().hex}")
    started_at: datetime = field(default_factory=utc_now)
    completed_at: datetime | None = None
    status: RunStatus = RunStatus.RUNNING
    files: list[IngestionFileResult] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.started_at.tzinfo is None or self.started_at.utcoffset() is None:
            raise ValueError("started_at must be timezone-aware.")

        if self.completed_at is not None:
            if (
                self.completed_at.tzinfo is None
                or self.completed_at.utcoffset() is None
            ):
                raise ValueError("completed_at must be timezone-aware.")

    def add_file_result(self, file_result: IngestionFileResult) -> None:
        if self.status != RunStatus.RUNNING:
            raise RuntimeError("Cannot add files to a completed run.")

        if any(item.file_name == file_result.file_name for item in self.files):
            raise ValueError(
                f"File already registered in this run: {file_result.file_name}"
            )
        self.files.append(file_result)

    def complete(self) -> None:
        if self.status != RunStatus.RUNNING:
            raise RuntimeError("Run has already finished.")

        if not self.files:
            raise ValueError("Cannot complete an ingestion run without file results.")

        has_errors = any(item.status != FileStatus.SUCCESS for item in self.files)

        self.status = (
            RunStatus.COMPLETED_WITH_ERRORS if has_errors else RunStatus.SUCCESS
        )

        self.completed_at = utc_now()

    def fail(self) -> None:
        if self.status != RunStatus.RUNNING:
            raise RuntimeError("Run has already finished.")

        self.status = RunStatus.FAILED
        self.completed_at = utc_now()

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "started_at": self.started_at.isoformat(),
            "completed_at": (
                self.completed_at.isoformat() if self.completed_at else None
            ),
            "status": self.status.value,
            "files": [item.to_dict() for item in self.files],
        }

    def save_json(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=path.parent,
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(self.to_dict(), temporary_file, indent=4)

            temporary_path.replace(path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
