
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class CoverInfo:
    university: str = ""
    faculty: str = ""
    department: str = ""
    student: str = ""
    group: str = ""
    teacher: str = ""
    city: str = ""
    year: str = ""

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            setattr(
                self,
                name,
                str(value).strip() if value is not None else "",
            )

        if not self.year:
            self.year = str(datetime.now().year)

    @classmethod
    def from_params(cls, params: dict) -> "CoverInfo":
        return cls(
            university=params.get("university", ""),
            faculty=params.get("faculty", ""),
            department=params.get("department", ""),
            student=params.get("student", ""),
            group=params.get("group", ""),
            teacher=params.get("teacher", ""),
            city=params.get("city", ""),
            year=params.get("year", ""),
        )
