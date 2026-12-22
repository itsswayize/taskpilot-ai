from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


Priority = Literal["low", "medium", "high"]
Status = Literal["pending", "completed"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank.")
        return value


class ProjectUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank.")
        return value


class ProjectOut(BaseModel):
    id: int
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TaskOut(BaseModel):
    id: int
    title: str
    description: str | None = None
    owner: str | None = None
    due_date: date | None = None
    priority: Priority = "medium"
    status: Status = "pending"
    note_id: int | None = None
    project_id: int | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    owner: str | None = None
    due_date: date | None = None
    priority: Priority | None = None
    status: Status | None = None
    project_id: int | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Task title cannot be blank.")
        return value


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20000)
    note_date: date
    project_id: int | None = None

    @field_validator("title", "content")
    @classmethod
    def fields_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Text fields cannot be blank.")
        return value


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question cannot be blank.")
        return value


class NoteOut(BaseModel):
    id: int
    title: str
    content: str
    note_date: date
    summary: str | None = None
    key_points: list[str] = []
    project_id: int | None = None
    created_at: datetime
    tasks: list[TaskOut] = []

    model_config = {"from_attributes": True}
