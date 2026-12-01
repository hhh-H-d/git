"""研判结果存储抽象与默认实现。

默认 FileReviewStore 将每次研判运行写入 data/reviews/{id}.json，
接口抽象便于替换为 SQLite / 远程存储等后端。
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from db.paths import DATA_DIR, ensure_data_dirs
from review.models import ReviewRun

REVIEWS_DIR = DATA_DIR / "reviews"


class ReviewStore:
    """研判结果存储抽象接口。"""

    def save(self, run: ReviewRun) -> None:  # pragma: no cover - 接口
        raise NotImplementedError

    def load(self, review_id: str) -> ReviewRun | None:  # pragma: no cover - 接口
        raise NotImplementedError


class FileReviewStore(ReviewStore):
    """默认实现：本地 JSON 文件。"""

    def __init__(self, root: Path | None = None):
        self.root = root or REVIEWS_DIR

    def _path(self, review_id: str) -> Path:
        return self.root / f"{review_id}.json"

    def save(self, run: ReviewRun) -> None:
        ensure_data_dirs()
        self.root.mkdir(parents=True, exist_ok=True)
        self._path(run.id).write_text(
            run.model_dump_json(indent=2), encoding="utf-8"
        )

    def load(self, review_id: str) -> ReviewRun | None:
        path = self._path(review_id)
        if not path.is_file():
            return None
        try:
            return ReviewRun.model_validate_json(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, ValueError):
            return None


def new_review_id() -> str:
    return uuid.uuid4().hex[:16]
