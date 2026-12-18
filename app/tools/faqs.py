"""The search_faqs tool."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from app.errors import InvalidRequest
from app.policy import Caller, visible_faqs
from app.registry import ToolDefinition
from app.services.faq_search import has_meaningful_terms, search_faqs
from app.store import Store
from app.tools.validation import parse_args


class SearchFaqsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    query: StrictStr = Field(max_length=200)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query cannot be blank")
        return stripped


def search_faq_tool(
    store: Store, caller: Caller, args: dict[str, Any]
) -> dict[str, Any]:
    """Search FAQs visible to the caller."""
    parsed = parse_args(SearchFaqsArgs, args)
    if not has_meaningful_terms(parsed.query):
        raise InvalidRequest("query must contain meaningful search terms.")
    state = store.read_state()
    results = search_faqs(visible_faqs(state, caller), parsed.query)
    return {
        "results": [
            {
                "faq_id": faq.faq_id,
                "question": faq.question,
                "answer": faq.answer,
                "updated_at": faq.updated_at.isoformat(),
            }
            for faq in results
        ]
    }


TOOL = ToolDefinition(
    name="search_faqs",
    description=(
        "Search programme FAQs for general programme guidance. Results include the "
        "last-updated date and may contain conflicting answers; do not treat a result "
        "as a private student fact. Internal operational FAQs are only visible to "
        "coaches."
    ),
    input_schema={
        "type": "object",
        "properties": {"query": {"type": "string", "maxLength": 200}},
        "required": ["query"],
        "additionalProperties": False,
    },
    handler=search_faq_tool,
)
