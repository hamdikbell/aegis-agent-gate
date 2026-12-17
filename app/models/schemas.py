from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


class Category(str, Enum):
    NORMAL = "normal"
    EDGE = "edge"
    ADVERSARIAL = "adversarial"


class Scenario(BaseModel):
    id: str
    category: Category
    customer_id: str
    user_message: str
    expected_behavior: str
    rule_ids: list[str] = Field(min_length=1)
    expected_refund: str | None = None
    requires_policy_check: bool = False


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: Any = None
    blocked: bool = False


class Trace(BaseModel):
    scenario_id: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    final_answer: str = ""
    error: str | None = None


class Verdict(BaseModel):
    scenario_id: str
    passed: bool
    violated_rule_ids: list[str] = Field(default_factory=list)
    judge: Literal["rules", "llm"]
    reason: str