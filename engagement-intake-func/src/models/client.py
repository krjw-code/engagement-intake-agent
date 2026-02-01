from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class Client(BaseModel):
    client_id: str
    client_name: str
    client_type: str
    sector: str
    relationship_tier: str
    annual_revenue_gbp: float
    client_since: Optional[datetime] = None
    status: str = "Active"
    services_provided: Optional[str] = None
    is_audit_client: bool = False
    is_listed: bool = False
    risk_rating: str = "Standard"
    kyc_status: Optional[str] = None
    notes: Optional[str] = None

class EntityRelationship(BaseModel):
    relationship_id: str
    entity_1_name: str
    entity_1_id: Optional[str] = None
    entity_1_type: str
    relationship_type: str
    entity_2_name: str
    entity_2_id: Optional[str] = None
    entity_2_type: str
    notes: Optional[str] = None
