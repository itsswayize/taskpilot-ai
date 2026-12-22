from datetime import date
from types import SimpleNamespace

import pytest
import json
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.routes as routes
import app.gemini_service as gemini_service
from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client(monkeypatch, tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def process_payload(title):
    return {
        "title": title,
        "content": "placeholder",
        "note_date": "2026-12-22",
        "project_id": None,
    }


@pytest.mark.parametrize(
    ("title", "analysis", "expected_tasks"),
    [
        (
            "Project meeting",
            {
                "summary": "The team reviewed launch tasks.",
                "key_points": ["Launch is planned for January."],
                "action_items": [
                    {
                        "title": "Send the launch brief",
                        "description": "Share it with the launch team.",
                        "owner": "Thandi",
                        "due_date": date(2026, 12, 25),
                        "priority": "high",
                        "status": "pending",
                        "project": "Website Launch",
                    },
                    {
                        "title": "Send the launch brief",
                        "description": "Repeat mention in the transcript.",
                        "owner": "Thandi",
                        "due_date": date(2026, 12, 25),
                        "priority": "high",
                        "status": "pending",
                        "project": "Website Launch",
                    },
                    {
                        "title": "Confirm the staging environment",
                        "description": "Check the staging environment before Thursday.",
                        "owner": "Marcus",
                        "due_date": date(2026, 12, 23),
                        "priority": "medium",
                        "status": "pending",
                        "project": "Website Launch",
                    },
                ],
            },
            [
                {"title": "Send the launch brief", "owner": "Thandi", "due_date": "2026-12-25"},
                {"title": "Confirm the staging environment", "owner": "Marcus", "due_date": "2026-12-23"},
            ],
        ),
        (
            "Study planning",
            {
                "summary": "Study blocks were planned for the week.",
                "key_points": ["No owners or deadlines were assigned."],
                "action_items": [
                    {
                        "title": "Reserve a study room",
                        "description": None,
                        "owner": None,
                        "due_date": None,
                        "priority": "medium",
                        "status": "pending",
                        "project": None,
                    },
                    {
                        "title": "Create chapter 4 flashcards",
                        "description": None,
                        "owner": None,
                        "due_date": None,
                        "priority": "medium",
                        "status": "pending",
                        "project": None,
                    }
                ],
            },
            [
                {"title": "Reserve a study room", "owner": None, "due_date": None},
                {"title": "Create chapter 4 flashcards", "owner": None, "due_date": None},
            ],
        ),
        (
            "Voice transcript",
            {
                "summary": "A rough transcript captured several follow-ups.",
                "key_points": ["The deadline was stated vaguely."],
                "action_items": [
                    {
                        "title": "Call the supplier",
                        "description": None,
                        "owner": None,
                        "due_date": None,
                        "priority": "low",
                        "status": "pending",
                        "project": None,
                    }
                ],
            },
            [{"title": "Call the supplier", "owner": None, "due_date": None}],
        ),
    ],
)
def test_three_sample_note_scenarios(client, monkeypatch, title, analysis, expected_tasks):
    samples = json.loads((Path(__file__).parent / "sample_notes.json").read_text())
    sample = next(item for item in samples if item["title"] == title)
    payload = process_payload(title)
    payload["content"] = sample["content"]
    monkeypatch.setattr(routes, "analyze_notes", lambda content, note_date: analysis)
    response = client.post("/api/notes", json=payload)
    assert response.status_code == 201
    note = response.json()
    assert note["summary"]
    assert isinstance(note["tasks"], list)
    assert [
        {key: task[key] for key in ("title", "owner", "due_date")}
        for task in note["tasks"]
    ] == expected_tasks


def test_gemini_prompt_preserves_first_person_task_owner(monkeypatch):
    note = "I need to approve the final marketing strategy before the end of this month."
    captured = {}

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured["prompt"] = contents
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "summary": "The strategy needs approval.",
                        "key_points": [],
                        "action_items": [
                            {
                                "title": "Approve the final marketing strategy",
                                "description": None,
                                "owner": "Me",
                                "due_date": "2026-12-31",
                                "priority": "medium",
                                "status": "pending",
                                "project": None,
                            }
                        ],
                    }
                )
            )

    fake_client = SimpleNamespace(models=FakeModels())
    monkeypatch.setattr(
        gemini_service,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="test-key", gemini_model="test-model"),
    )
    monkeypatch.setattr(gemini_service.genai, "Client", lambda api_key: fake_client)

    result = gemini_service.analyze_notes(note, date(2026, 12, 22))

    prompt = captured["prompt"]
    assert '"I need to"' in prompt
    assert '"I will"' in prompt
    assert 'literal string "Me"' in prompt
    assert 'use null when responsibility is genuinely unclear' in prompt
    assert result["action_items"][0]["owner"] == "Me"
    assert result["action_items"][0]["due_date"] == "2026-12-31"


def test_gemini_rejects_empty_response_text(monkeypatch):
    class FakeModels:
        def generate_content(self, *, model, contents, config):
            return SimpleNamespace(text=None)

    monkeypatch.setattr(
        gemini_service,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="test-key", gemini_model="test-model"),
    )
    monkeypatch.setattr(
        gemini_service.genai,
        "Client",
        lambda api_key: SimpleNamespace(models=FakeModels()),
    )

    with pytest.raises(gemini_service.GeminiResponseError, match="invalid or unexpected"):
        gemini_service.analyze_notes("I need to approve the plan.", date(2026, 12, 22))


def test_task_status_update_persists_and_note_delete_keeps_task(client, monkeypatch):
    analysis = {
        "summary": "One action remains.",
        "key_points": [],
        "action_items": [
            {
                "title": "Prepare report",
                "description": "Draft and review.",
                "owner": "Alex",
                "due_date": "2026-12-30",
                "priority": "high",
                "status": "pending",
                "project": "Quarterly Review",
            }
        ],
    }
    monkeypatch.setattr(routes, "analyze_notes", lambda content, note_date: analysis)
    note_response = client.post("/api/notes", json=process_payload("Planning"))
    assert note_response.status_code == 201
    note = note_response.json()
    task_id = note["tasks"][0]["id"]

    update = client.patch(f"/api/tasks/{task_id}", json={"status": "completed", "priority": "low"})
    assert update.status_code == 200
    assert update.json()["status"] == "completed"
    assert update.json()["priority"] == "low"

    delete = client.delete(f"/api/notes/{note['id']}")
    assert delete.status_code == 204

    task = client.get(f"/api/tasks/{task_id}")
    assert task.status_code == 200
    assert task.json()["status"] == "completed"
    assert task.json()["note_id"] is None


def test_project_delete_preserves_tasks_and_notes(client, monkeypatch):
    project = client.post("/api/projects", json={"name": "Migration"})
    assert project.status_code == 201
    project_id = project.json()["id"]

    analysis = {
        "summary": "One migration follow-up.",
        "key_points": [],
        "action_items": [
            {
                "title": "Review migration plan",
                "description": None,
                "owner": None,
                "due_date": None,
                "priority": "medium",
                "status": "pending",
                "project": None,
            }
        ],
    }
    monkeypatch.setattr(routes, "analyze_notes", lambda content, note_date: analysis)
    payload = process_payload("Migration review")
    payload["project_id"] = project_id
    note = client.post("/api/notes", json=payload)
    assert note.status_code == 201

    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 204

    note_data = client.get(f"/api/notes/{note.json()['id']}").json()
    task_data = client.get(f"/api/tasks/{note.json()['tasks'][0]['id']}").json()
    assert note_data["project_id"] is None
    assert task_data["project_id"] is None


def test_project_crud_and_duplicate_validation(client):
    created = client.post("/api/projects", json={"name": "  Website  "})
    assert created.status_code == 201
    project_id = created.json()["id"]
    assert created.json()["name"] == "Website"

    duplicate = client.post("/api/projects", json={"name": "website"})
    assert duplicate.status_code == 409

    renamed = client.patch(f"/api/projects/{project_id}", json={"name": "Customer Portal"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Customer Portal"


def test_task_crud_filters_search_and_validation(client, monkeypatch):
    project = client.post("/api/projects", json={"name": "Operations"}).json()
    analysis = {
        "summary": "Operations follow-up.",
        "key_points": ["Review the release."],
        "action_items": [
            {
                "title": "Review production release",
                "description": "Check the release checklist.",
                "owner": "Nia",
                "due_date": "2026-12-30",
                "priority": "high",
                "status": "pending",
                "project": None,
            }
        ],
    }
    monkeypatch.setattr(routes, "analyze_notes", lambda content, note_date: analysis)
    payload = process_payload("Operations meeting")
    payload["project_id"] = project["id"]
    note = client.post("/api/notes", json=payload)
    assert note.status_code == 201
    task_id = note.json()["tasks"][0]["id"]

    assert len(client.get("/api/tasks", params={"status": "pending"}).json()) == 1
    assert len(client.get("/api/tasks", params={"priority": "high"}).json()) == 1
    assert len(client.get("/api/tasks", params={"project_id": project["id"]}).json()) == 1
    assert len(client.get("/api/tasks", params={"search": "production"}).json()) == 1

    updated = client.patch(
        f"/api/tasks/{task_id}",
        json={
            "title": "Approve production release",
            "description": "Final approval.",
            "owner": "Nia M.",
            "due_date": "2026-12-31",
            "priority": "medium",
            "status": "completed",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Approve production release"
    assert updated.json()["owner"] == "Nia M."
    assert updated.json()["status"] == "completed"
    assert updated.json()["completed_at"] is not None

    reopened = client.patch(f"/api/tasks/{task_id}", json={"status": "pending"})
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "pending"
    assert reopened.json()["completed_at"] is None

    missing_project = client.patch(f"/api/tasks/{task_id}", json={"project_id": 99999})
    assert missing_project.status_code == 400

    deleted = client.delete(f"/api/tasks/{task_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/tasks/{task_id}").status_code == 404


def test_invalid_inputs_and_missing_resources(client):
    assert client.post("/api/projects", json={"name": " "}).status_code == 422
    assert client.post("/api/notes", json={"title": "", "content": "", "note_date": "2026-12-22"}).status_code == 422
    assert client.post("/api/notes", json={"title": "Invalid project", "content": "Content", "note_date": "2026-12-22", "project_id": 999}).status_code == 400
    assert client.get("/api/tasks/999").status_code == 404
    assert client.patch("/api/tasks/999", json={"status": "pending"}).status_code == 404
    assert client.delete("/api/tasks/999").status_code == 404
    assert client.get("/api/projects/999").status_code == 404
    assert client.get("/api/notes/999").status_code == 404


def test_dashboard_buckets(client, monkeypatch):
    monkeypatch.setattr("app.routes.date", type("FrozenDate", (date,), {"today": classmethod(lambda cls: date(2026, 12, 22))}))
    project = client.post("/api/projects", json={"name": "Dashboard"}).json()
    analysis = {
        "summary": "Several date cases.",
        "key_points": [],
        "action_items": [
            {"title": "Overdue item", "description": None, "owner": None, "due_date": "2026-12-21", "priority": "high", "status": "pending", "project": None},
            {"title": "Today item", "description": None, "owner": None, "due_date": "2026-12-22", "priority": "medium", "status": "pending", "project": None},
            {"title": "Upcoming item", "description": None, "owner": None, "due_date": "2026-12-30", "priority": "low", "status": "pending", "project": None},
            {"title": "No date item", "description": None, "owner": None, "due_date": None, "priority": "high", "status": "pending", "project": None},
        ],
    }
    monkeypatch.setattr(routes, "analyze_notes", lambda content, note_date: analysis)
    payload = process_payload("Date scenarios")
    payload["project_id"] = project["id"]
    response = client.post("/api/notes", json=payload)
    assert response.status_code == 201

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["total_tasks"] == 4
    assert dashboard["pending_tasks"] == 4
    assert dashboard["overdue_tasks"] == 1
    assert dashboard["tasks_due_today"] == 1
    assert dashboard["upcoming_tasks"] == 1
    assert [task["title"] for task in dashboard["high_priority"]] == ["Overdue item", "No date item"]
