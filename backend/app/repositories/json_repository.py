import json
import os
from pathlib import Path
from threading import RLock
from typing import Dict, List, Optional


class JsonRepository:
    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = RLock()
        if not self.file_path.exists():
            self._atomic_write([])

    def _read(self) -> List[Dict]:
        try:
            data = json.loads(self.file_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            backup = self.file_path.with_suffix(".corrupt.json")
            if self.file_path.exists():
                try:
                    backup.write_text(self.file_path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
                except OSError:
                    pass
            self._atomic_write([])
            return []

    def _atomic_write(self, records: List[Dict]) -> None:
        tmp = self.file_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.file_path)

    def list(self) -> List[Dict]:
        with self.lock:
            return self._read()

    def get(self, record_id: str) -> Optional[Dict]:
        for record in self.list():
            if record.get("id") == record_id:
                return record
        return None

    def create(self, record: Dict) -> Dict:
        with self.lock:
            records = self._read()
            records.append(record)
            self._atomic_write(records)
            return record

    def update(self, record_id: str, changes: Dict) -> Optional[Dict]:
        with self.lock:
            records = self._read()
            for index, record in enumerate(records):
                if record.get("id") == record_id:
                    updated = {**record, **changes, "id": record_id}
                    records[index] = updated
                    self._atomic_write(records)
                    return updated
            return None

    def delete(self, record_id: str) -> bool:
        with self.lock:
            records = self._read()
            filtered = [record for record in records if record.get("id") != record_id]
            if len(filtered) == len(records):
                return False
            self._atomic_write(filtered)
            return True
