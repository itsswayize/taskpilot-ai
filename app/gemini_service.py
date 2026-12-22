import json
from datetime import date

from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from app.config import get_settings


class AIActionItem(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    owner: str | None = None
    due_date: date | None = None
    priority: str = "medium"
    status: str = "pending"
    project: str | None = None


class AIAnalysis(BaseModel):
    summary: str = Field(min_length=1)
    key_points: list[str] = Field(default_factory=list)
    action_items: list[AIActionItem] = Field(default_factory=list)


class GeminiConfigurationError(Exception):
    pass


class GeminiResponseError(Exception):
    pass


def analyze_notes(content: str, note_date: date) -> dict:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise GeminiConfigurationError("Gemini API key is not configured.")

    prompt = f"""
Analyze the following unstructured note as of {note_date.isoformat()} in Africa/Johannesburg.

Return only a valid JSON object with this exact structure:
{{
  "summary": "concise summary",
  "key_points": ["important point"],
  "action_items": [
    {{
      "title": "action title",
      "description": "brief context",
      "owner": "person name or null",
      "due_date": "YYYY-MM-DD or null",
      "priority": "low, medium, or high",
      "status": "pending or completed",
      "project": "project name or null"
    }}
  ]
}}

Rules:
- Extract future actions only in action_items; do not extract completed work as a future task.
- Do not guess owners, deadlines, priorities, or projects.
- Preserve clear first-person responsibility: phrases such as "I need to", "I will", "I'll", and "I must" assign the action to the person speaking.
- If a transcript identifies the speaker by name, use that speaker's name as owner.
- If the note is written in first person and no speaker name is available, set owner to the literal string "Me", not null.
- Do not assign "Me" for tentative suggestions (for example, "I think someone should..."), completed work, or unclear group statements such as "we should..."; use null when responsibility is genuinely unclear.
- Determine the owner separately for each action item; do not carry a named owner over from a neighboring task.
- Resolve explicit and clearly unambiguous relative dates using the note date.
- If a date is ambiguous or cannot be determined reliably, use null.
- Consolidate duplicate or semantically repeated actions.
- Preserve the note's original meaning.
- Use null, not empty strings, when information is missing.
- Use medium only when no priority can be reasonably inferred.

NOTE CONTENT:
{content}
"""

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        response_text = response.text
        if response_text is None or not response_text.strip():
            raise ValueError("Gemini returned an empty response.")
        payload = json.loads(response_text)
        analysis = AIAnalysis.model_validate(payload)
        return analysis.model_dump(mode="json")
    except (ValidationError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise GeminiResponseError("Gemini returned invalid or unexpected structured data.") from exc
    except Exception as exc:
        raise GeminiResponseError("Gemini could not process the note.") from exc
