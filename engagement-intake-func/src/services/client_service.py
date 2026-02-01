from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from src.models.client import Client, EntityRelationship

class IClientService(ABC):
    @abstractmethod
    async def search_clients_by_name(self, search_term: str) -> list[Client]: pass
    @abstractmethod
    async def get_client_by_id(self, client_id: str) -> Optional[Client]: pass
    @abstractmethod
    async def get_entity_relationships(self, entity_name: str) -> list[EntityRelationship]: pass

class MockClientService(IClientService):
    def __init__(self):
        self._clients = [
            Client(client_id="CLI-001", client_name="Sterling Logistics Plc", client_type="Corporate",
                   sector="Transport & Logistics", relationship_tier="Platinum", annual_revenue_gbp=850000,
                   client_since=datetime(2018, 4, 1), services_provided="Tax Advisory; Transaction Services",
                   is_listed=True, kyc_status="Cleared", notes="Long-standing relationship, IPO planned"),
            Client(client_id="CLI-007", client_name="Meridian Asset Management", client_type="Corporate",
                   sector="Financial Services", relationship_tier="Gold", annual_revenue_gbp=280000,
                   client_since=datetime(2019, 11, 1), services_provided="Tax Advisory",
                   is_listed=True, risk_rating="Enhanced", kyc_status="Cleared", notes="Subsidiary of Meridian Bank"),
            Client(client_id="CLI-004", client_name="Riverside Developments Plc", client_type="Corporate",
                   sector="Real Estate", relationship_tier="Silver", annual_revenue_gbp=180000,
                   client_since=datetime(2021, 3, 15), services_provided="Transaction Services",
                   is_listed=True, kyc_status="Cleared", notes="Currently advising on asset sale"),
        ]
        self._relationships = [
            EntityRelationship(relationship_id="REL-001", entity_1_name="Meridian Bank Plc", entity_1_type="Prospect",
                              relationship_type="Parent of", entity_2_name="Meridian Asset Management",
                              entity_2_id="CLI-007", entity_2_type="Client", notes="Bank is parent company"),
            EntityRelationship(relationship_id="REL-003", entity_1_name="Blackwood Properties Ltd", entity_1_type="Prospect",
                              relationship_type="Buyer in transaction with", entity_2_name="Riverside Developments Plc",
                              entity_2_id="CLI-004", entity_2_type="Client", notes="We advise Riverside as vendor"),
        ]

    async def search_clients_by_name(self, search_term: str) -> list[Client]:
        term = search_term.lower()
        return [c for c in self._clients if term in c.client_name.lower()]

    async def get_client_by_id(self, client_id: str) -> Optional[Client]:
        return next((c for c in self._clients if c.client_id.lower() == client_id.lower()), None)

    async def get_entity_relationships(self, entity_name: str) -> list[EntityRelationship]:
        term = entity_name.lower()
        return [r for r in self._relationships if term in r.entity_1_name.lower() or term in r.entity_2_name.lower()]
