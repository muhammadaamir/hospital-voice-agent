from typing import Optional, List, Any
from pydantic import BaseModel, Field


class SDPSession(BaseModel):
    sdp: str
    sdp_type: str


class CallEvent(BaseModel):
    id: str
    from_: Optional[str] = Field(None, alias="from")
    to: Optional[str] = None
    event: str
    timestamp: Optional[str] = None
    direction: Optional[str] = None
    session: Optional[SDPSession] = None
    status: Optional[str] = None
    start_time: Optional[int] = None
    end_time: Optional[int] = None
    duration: Optional[int] = None

    model_config = {"populate_by_name": True}


class CallsValue(BaseModel):
    messaging_product: Optional[str] = None
    metadata: Optional[dict] = None
    contacts: Optional[List[Any]] = None
    calls: Optional[List[CallEvent]] = None


class Change(BaseModel):
    value: CallsValue
    field: str


class Entry(BaseModel):
    id: str
    changes: List[Change]


class WhatsAppWebhookPayload(BaseModel):
    object: str
    entry: List[Entry]

    def get_call_events(self) -> List[CallEvent]:
        events = []
        for entry in self.entry:
            for change in entry.changes:
                if change.field == "calls" and change.value.calls:
                    events.extend(change.value.calls)
        return events
