import json
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.gemini_service import (
    GeminiConfigurationError,
    GeminiKeyRejectedError,
    GeminiRateLimitError,
    GeminiResponseError,
    GeminiServiceUnavailableError,
    analyze_notes,
    answer_question,
)
from app.models import Note, Project, Task, TaskPriority, TaskStatus
from app.schemas import (
    NoteCreate,
    NoteOut,
    AskRequest,
    ProjectCreate,
    ProjectUpdate,
    TaskUpdate,
)

router = APIRouter()


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def note_dict(note: Note) -> dict:
    try:
        key_points = json.loads(note.key_points) if note.key_points else []
    except json.JSONDecodeError:
        key_points = []
    return {
        "id": note.id,
        "title": note.title,
        "content": note.content,
        "note_date": note.note_date,
        "summary": note.summary,
        "key_points": key_points,
        "project_id": note.project_id,
        "created_at": note.created_at,
        "tasks": [task_dict(task) for task in note.tasks],
    }


def task_dict(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "owner": task.owner,
        "due_date": task.due_date,
        "priority": task.priority.value,
        "status": task.status.value,
        "note_id": task.note_id,
        "project_id": task.project_id,
        "created_at": task.created_at,
        "completed_at": task.completed_at,
    }


def parse_due_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def task_due_date_sort_key(task: Task) -> tuple[bool, date]:
    return task.due_date is None, task.due_date or date.max


def _gemini_http_exception(error: Exception) -> HTTPException:
    if isinstance(error, GeminiConfigurationError):
        return HTTPException(status_code=503, detail=str(error))
    if isinstance(error, GeminiKeyRejectedError):
        return HTTPException(status_code=502, detail="Gemini API key rejected.")
    if isinstance(error, GeminiRateLimitError):
        return HTTPException(
            status_code=429,
            detail="Gemini rate limit exceeded.",
            headers={"Retry-After": error.retry_after or "1"},
        )
    if isinstance(error, GeminiServiceUnavailableError):
        return HTTPException(status_code=503, detail=str(error))
    return HTTPException(status_code=502, detail=str(error))


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    projects = db.query(Project).order_by(Project.name.asc()).all()
    return [
        {
            "id": project.id,
            "name": project.name,
            "created_at": project.created_at,
            "task_count": len(project.tasks),
            "note_count": len(project.notes),
            "completed_task_count": sum(task.status == TaskStatus.completed for task in project.tasks),
        }
        for project in projects
    ]


@router.post("/projects", status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    existing = db.query(Project).filter(
        Project.name.ilike(_escape_like(payload.name.strip()), escape="\\")
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="A project with that name already exists.")
    project = Project(name=payload.name.strip())
    db.add(project)
    db.commit()
    db.refresh(project)
    return {"id": project.id, "name": project.name, "created_at": project.created_at}


@router.patch("/projects/{project_id}")
def rename_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    project.name = payload.name.strip()
    db.commit()
    db.refresh(project)
    return {"id": project.id, "name": project.name, "created_at": project.created_at}


@router.get("/projects/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return {
        "id": project.id,
        "name": project.name,
        "created_at": project.created_at,
        "tasks": [task_dict(task) for task in project.tasks],
        "notes": [note_dict(note) for note in project.notes],
    }


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    for note in project.notes:
        note.project_id = None
    for task in project.tasks:
        task.project_id = None
    db.delete(project)
    db.commit()
    return None


@router.post("/notes", status_code=status.HTTP_201_CREATED)
def process_note(payload: NoteCreate, db: Session = Depends(get_db)):
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=400, detail="The selected project does not exist.")

    try:
        analysis = analyze_notes(payload.content.strip(), payload.note_date)
    except (
        GeminiConfigurationError,
        GeminiKeyRejectedError,
        GeminiRateLimitError,
        GeminiServiceUnavailableError,
        GeminiResponseError,
    ) as exc:
        raise _gemini_http_exception(exc) from exc

    note = Note(
        title=payload.title.strip(),
        content=payload.content.strip(),
        note_date=payload.note_date,
        summary=analysis["summary"],
        key_points=json.dumps(analysis["key_points"]),
        project_id=payload.project_id,
    )
    db.add(note)
    db.flush()

    seen_titles: set[str] = set()
    for item in analysis["action_items"]:
        normalized_title = " ".join(item["title"].lower().split())
        if normalized_title in seen_titles:
            continue
        seen_titles.add(normalized_title)

        project_id = payload.project_id
        item_project = item.get("project")
        if project_id is None and item_project:
            project_name = item_project.strip()
            project = db.query(Project).filter(
                Project.name.ilike(_escape_like(project_name), escape="\\")
            ).first()
            if project is None:
                project = Project(name=project_name)
                db.add(project)
                db.flush()
            project_id = project.id

        priority = item.get("priority")
        priority = priority if priority in {"low", "medium", "high"} else "medium"
        task_status = item.get("status")
        task_status = task_status if task_status in {"pending", "completed"} else "pending"
        task = Task(
            title=item["title"].strip(),
            description=item.get("description"),
            owner=item.get("owner"),
            due_date=parse_due_date(item.get("due_date")),
            priority=TaskPriority(priority),
            status=TaskStatus(task_status),
            note_id=note.id,
            project_id=project_id,
        )
        db.add(task)

    db.commit()
    db.refresh(note)
    return note_dict(note)


@router.get("/notes")
def list_notes(db: Session = Depends(get_db)):
    notes = db.query(Note).order_by(Note.created_at.desc()).all()
    return [note_dict(note) for note in notes]


@router.get("/notes/{note_id}")
def get_note(note_id: int, db: Session = Depends(get_db)):
    note = db.get(Note, note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    return note_dict(note)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, db: Session = Depends(get_db)):
    note = db.get(Note, note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    db.delete(note)
    db.commit()
    return None


@router.post("/ask")
def ask_notes(payload: AskRequest, db: Session = Depends(get_db)):
    notes = db.query(Note).order_by(Note.created_at.desc()).all()
    note_context = [
        {
            "id": note.id,
            "title": note.title,
            "note_date": note.note_date.isoformat(),
            "content": note.content,
            "summary": note.summary,
        }
        for note in notes
    ]
    try:
        result = answer_question(payload.question, note_context)
    except (
        GeminiConfigurationError,
        GeminiKeyRejectedError,
        GeminiRateLimitError,
        GeminiServiceUnavailableError,
        GeminiResponseError,
    ) as exc:
        raise _gemini_http_exception(exc) from exc

    notes_by_id = {note.id: note for note in notes}
    cited_note_ids = list(dict.fromkeys(
        note_id for note_id in result["cited_note_ids"] if note_id in notes_by_id
    ))
    return {
        "answer": result["answer"],
        "cited_note_ids": cited_note_ids,
        "cited_notes": [
            {
                "id": note_id,
                "title": notes_by_id[note_id].title,
                "note_date": notes_by_id[note_id].note_date,
                "summary": notes_by_id[note_id].summary,
            }
            for note_id in cited_note_ids
        ],
    }


@router.get("/tasks")
def list_tasks(
    status_filter: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    project_id: int | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Task)
    if status_filter in {"pending", "completed"}:
        query = query.filter(Task.status == TaskStatus(status_filter))
    if priority in {"low", "medium", "high"}:
        query = query.filter(Task.priority == TaskPriority(priority))
    if project_id is not None:
        query = query.filter(Task.project_id == project_id)
    if search:
        term = f"%{_escape_like(search.strip())}%"
        query = query.filter(
            or_(
                Task.title.ilike(term, escape="\\"),
                Task.description.ilike(term, escape="\\"),
                Task.owner.ilike(term, escape="\\"),
            )
        )
    tasks = query.order_by(Task.created_at.desc()).all()
    return [task_dict(task) for task in tasks]


@router.get("/tasks/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task_dict(task)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    if payload.project_id is not None and db.get(Project, payload.project_id) is None:
        raise HTTPException(status_code=400, detail="The selected project does not exist.")

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if field in {"title", "priority", "status"} and value is None:
            continue
        if field == "priority" and value is not None:
            value = TaskPriority(value)
        elif field == "status" and value is not None:
            value = TaskStatus(value)
        setattr(task, field, value)

    if task.status == TaskStatus.completed:
        task.completed_at = task.completed_at or datetime.utcnow()
    else:
        task.completed_at = None
    db.commit()
    db.refresh(task)
    return task_dict(task)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    db.delete(task)
    db.commit()
    return None


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    tasks = db.query(Task).all()
    today = date.today()
    pending = [task for task in tasks if task.status == TaskStatus.pending]
    completed = [task for task in tasks if task.status == TaskStatus.completed]
    overdue = [task for task in pending if task.due_date and task.due_date < today]
    due_today = [task for task in pending if task.due_date == today]
    upcoming = [task for task in pending if task.due_date and today < task.due_date]
    recent_notes = db.query(Note).order_by(Note.created_at.desc()).limit(5).all()
    return {
        "total_tasks": len(tasks),
        "pending_tasks": len(pending),
        "completed_tasks": len(completed),
        "overdue_tasks": len(overdue),
        "tasks_due_today": len(due_today),
        "upcoming_tasks": len(upcoming),
        "high_priority_tasks": len([task for task in pending if task.priority == TaskPriority.high]),
        "overdue": [task_dict(task) for task in overdue],
        "due_today": [task_dict(task) for task in due_today],
        "upcoming": [
            task_dict(task)
            for task in sorted(upcoming, key=task_due_date_sort_key)[:10]
        ],
        "high_priority": [
            task_dict(task)
            for task in sorted(
                [task for task in pending if task.priority == TaskPriority.high],
                key=task_due_date_sort_key,
            )[:10]
        ],
        "recent_notes": [note_dict(note) for note in recent_notes],
    }
