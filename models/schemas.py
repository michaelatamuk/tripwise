"""Canonical Pydantic schemas for TripWise 2.0."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TWModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Travelers(TWModel):
    adults: int = Field(ge=1, le=20)
    children: int = Field(default=0, ge=0, le=20)


class Budget(TWModel):
    total: float = Field(gt=0)
    currency: str = "USD"
    city_tax: float = Field(default=0, ge=0)
    onsite: float = Field(default=0, ge=0)
    notes: str = ""


class ActivityItem(TWModel):
    id: str
    time: str
    endTime: Optional[str] = None
    durationMin: Optional[int] = Field(default=None, ge=0)
    activity: str
    location: str = ""
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    cost: float = Field(default=0, ge=0)
    kind: Literal["sight", "food", "stay", "transport", "activity", "free"] = "sight"
    tags: list[str] = Field(default_factory=list)
    notes: str = ""
    placeKey: Optional[str] = None
    walkingKm: float = Field(default=0, ge=0)
    locked: bool = False
    booked: bool = False
    doneAt: Optional[str] = None
    source: str = "sample_v2"

    @field_validator("time", "endTime")
    @classmethod
    def _valid_time(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        parts = v.split(":")
        if len(parts) != 2:
            raise ValueError("time must be HH:MM")
        h, m = int(parts[0]), int(parts[1])
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError("time out of range")
        return f"{h:02d}:{m:02d}"


class Day(TWModel):
    date: str
    title: str
    startTime: str = "08:30"
    items: list[ActivityItem] = Field(default_factory=list)


class Locks(TWModel):
    flights: bool = True
    hotel: bool = False
    car: bool = False
    items: list[str] = Field(default_factory=list)
    days: list[int] = Field(default_factory=list)


class TripState(TWModel):
    version: int = 2
    id: str
    title: str
    status: Literal["draft", "upcoming", "active", "past"] = "upcoming"
    planningMode: Optional[str] = None
    origin: str
    destination: str
    dateFrom: str
    dateTo: str
    travelers: Travelers
    currency: str = "USD"
    budget: Budget
    selections: dict[str, Any] = Field(default_factory=dict)
    itinerary: dict[str, Any] = Field(default_factory=lambda: {"days": []})
    locks: Locks = Field(default_factory=Locks)
    bookings: list[dict[str, Any]] = Field(default_factory=list)
    documents: list[dict[str, Any]] = Field(default_factory=list)
    claims: list[dict[str, Any]] = Field(default_factory=list)
    expenses: list[dict[str, Any]] = Field(default_factory=list)
    memoriesApplied: list[str] = Field(default_factory=list)
    groupChoices: dict[str, Any] = Field(default_factory=dict)
    preferences: dict[str, Any] = Field(default_factory=dict)
    weatherSnapshot: dict[str, Any] = Field(default_factory=dict)
    demoClock: Optional[dict[str, Any]] = None
    legacySnapshot: dict[str, Any] = Field(default_factory=dict)
    createdAt: str = ""
    updatedAt: str = ""


class PatchOp(TWModel):
    op: Literal[
        "swap_hotel", "update_hotel", "swap_flight", "update_flight",
        "swap_car", "update_car", "add_item", "update_item", "remove_item",
        "move_item", "add_day", "update_day", "update_budget", "update_dates",
        "reorder_items", "remove_attraction", "apply_plan", "translate_content",
        "record_group_choice",
    ]
    dayIndex: Optional[int] = None
    itemId: Optional[str] = None
    toDayIndex: Optional[int] = None
    fields: dict[str, Any] = Field(default_factory=dict)
    value: Any = None


class Patch(TWModel):
    id: str = ""
    tripId: str = ""
    label: str = ""
    source: Literal["sample", "ai", "agent", "review", "booking", "watch", "manual", "day-replan", "scenario", "simulator", "spend", "decision", "optimizer"] = "manual"
    ops: list[PatchOp] = Field(min_length=1)
    changes: list[dict[str, Any]] = Field(default_factory=list)
    summary: str = ""
    deltas: dict[str, Any] = Field(default_factory=lambda: {"money": 0, "time": 0, "walkingKm": 0})
    warnings: list[str] = Field(default_factory=list)
    requiresConfirmation: bool = False
    unresolved: list[dict[str, Any]] = Field(default_factory=list)


class PatchResult(TWModel):
    status: Literal["applied", "conflict", "invalid", "unsupported", "noop"]
    revisionId: Optional[str] = None
    trip: Optional[dict[str, Any]] = None
    diff: dict[str, Any] = Field(default_factory=dict)
    findingsChanged: list[dict[str, Any]] = Field(default_factory=list)
    alternatives: list[dict[str, Any]] = Field(default_factory=list)
    message: str = ""


class Evidence(TWModel):
    label: str
    value: str | float | int
    source: Literal["deterministic", "curated_official", "live_api", "estimate", "user_input", "simulated"]
    sourceUrl: Optional[str] = None
    checkedAt: Optional[str] = None


class Finding(TWModel):
    id: str
    ruleId: str
    lane: Literal["budget", "logistics", "weather", "fit", "evidence"]
    severity: Literal["blocker", "warning", "info"]
    title: str
    detail: str
    evidence: list[Evidence] = Field(min_length=1)
    affectedItemIds: list[str] = Field(default_factory=list)
    fixable: bool = False
    fixPatch: Optional[dict[str, Any]] = None
    disabledReason: Optional[str] = None


class Booking(TWModel):
    id: str = ""
    tripId: str = ""
    type: Literal["flight", "hotel", "car", "attraction"]
    provider: str = ""
    confirmation: str = ""
    location: str = ""
    checkIn: Optional[str] = None
    checkOut: Optional[str] = None
    departAt: Optional[str] = None
    returnAt: Optional[str] = None
    price: float = Field(default=0, ge=0)
    currency: str = "USD"
    status: Literal["selected", "confirmed"] = "confirmed"
    contact: str = ""
    phone: str = ""
    email: str = ""
    url: str = ""
    address: str = ""
    sourceDocumentId: Optional[str] = None
    confidence: float = Field(default=1.0, ge=0, le=1)
    raw: dict[str, Any] = Field(default_factory=dict)


class Expense(TWModel):
    id: str = ""
    tripId: str = ""
    amount: float = Field(ge=0)
    currency: str = "USD"
    amountBase: float = Field(default=0, ge=0)
    category: Literal["food", "transport", "lodging", "activities", "shopping", "other"] = "other"
    note: str = ""
    spentAt: str = ""


class Memory(TWModel):
    id: str = ""
    key: str
    value: str
    sourceTripId: Optional[str] = None
    confidence: float = Field(default=0.7, ge=0, le=1)
    userEdited: bool = False
    enabled: bool = True


class Claim(TWModel):
    id: str = ""
    tripId: str = ""
    field: str
    value: str
    sourceType: Literal["live", "official", "estimate", "unknown"] = "estimate"
    sourceUrl: Optional[str] = None
    checkedAt: Optional[str] = None
    method: str = ""


class DecisionOption(TWModel):
    id: str
    label: str
    impacts: dict[str, Any] = Field(default_factory=dict)


class DecisionRequest(TWModel):
    id: str
    tripId: str
    prompt: str
    options: list[DecisionOption] = Field(min_length=2, max_length=3)
    timeoutSec: int = 30
    defaultOptionId: str
    status: Literal["pending", "resolved", "timed_out", "cancelled"] = "pending"


class WorkflowEvent(TWModel):
    stepId: str
    parentId: Optional[str] = None
    agentId: str
    agentName: str
    role: str
    status: Literal["queued", "running", "done", "rejected", "approved"]
    summary: str = ""
    tools: list[str] = Field(default_factory=list)
    elapsedMs: Optional[int] = None
    tokens: Optional[int] = None
    output: Optional[dict[str, Any]] = None


class RunMetrics(TWModel):
    id: str = ""
    tripId: Optional[str] = None
    mode: Literal["deep", "quick", "sample"]
    source: Literal["live", "replayed", "sample"] = "sample"
    agents: list[str] = Field(default_factory=list)
    toolsCount: int = 0
    elapsedMs: int = 0
    tokensIn: Optional[int] = None
    tokensOut: Optional[int] = None
    costUsd: Optional[float] = None
    tokensReported: bool = False
    costReported: bool = False
    criticRevisions: int = 0
    jsonValid: bool = True
    constraintsMet: dict[str, Any] = Field(default_factory=dict)
    schemaVersion: int = 2
    createdAt: str = ""
