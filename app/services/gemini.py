"""Thin wrapper around the Google Gemini SDK."""
from dataclasses import dataclass

from google import genai
from google.genai import types


@dataclass
class GeminiReply:
    text: str
    interaction_id: str | None  # pass back as previous_interaction_id for follow-ups


class GeminiService:
    def __init__(self, api_key: str, model: str, timeout_ms: int, retry_attempts: int):
        self.model = model
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=retry_attempts),
            ),
        )

    def ask(
        self,
        prompt: str,
        attachments: list[dict] | None = None,
        previous_interaction_id: str | None = None,
        transcript: list[dict] | None = None,
    ) -> GeminiReply:
        """Send a prompt (plus optional file content blocks) and return the answer.

        For follow-ups, `previous_interaction_id` lets Gemini remember the earlier turns
        (including their files). If Gemini no longer has that interaction stored, the
        question is resent with `transcript` (earlier questions and answers) as text.
        """
        try:
            return self._create(prompt, attachments, previous_interaction_id)
        except Exception as e:
            if previous_interaction_id and transcript and _status(e) in (400, 404):
                return self._create(_with_transcript(prompt, transcript), attachments, None)
            raise

    def _create(self, prompt, attachments, previous_interaction_id) -> GeminiReply:
        input_ = [{"type": "text", "text": prompt}, *attachments] if attachments else prompt
        kwargs = {"model": self.model, "input": input_}
        if previous_interaction_id:
            kwargs["previous_interaction_id"] = previous_interaction_id
        interaction = self._client.interactions.create(**kwargs)
        return GeminiReply(text=interaction.output_text, interaction_id=interaction.id or None)


def _status(error: Exception) -> int | None:
    for attr in ("status_code", "code"):
        value = getattr(error, attr, None)
        if isinstance(value, int):
            return value
    response = getattr(error, "response", None)
    return getattr(response, "status_code", None)


def _with_transcript(prompt: str, transcript: list[dict]) -> str:
    lines = ["Earlier in this conversation:"]
    for turn in transcript:
        lines.append(f"User: {turn['prompt']}")
        lines.append(f"Assistant: {turn['answer']}")
    lines.append("")
    lines.append(f"Now answer this follow-up question: {prompt}")
    return "\n".join(lines)
