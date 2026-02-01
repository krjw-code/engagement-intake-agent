import json
from datetime import datetime
from enum import Enum
from typing import Optional, Callable, Awaitable
from dataclasses import dataclass
from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory
from src.agents import create_opportunity_capture_agent, create_sales_entry_agent, create_conflicts_agent, create_risk_agent
from src.services.cosmos_service import IWorkflowRepository

class WorkflowState(str, Enum):
    DRAFT = "DRAFT"; VALIDATED = "VALIDATED"; ANALYSING = "ANALYSING"
    PENDING_BID_DECISION = "PENDING_BID_DECISION"; BID_APPROVED = "BID_APPROVED"; BID_DECLINED = "BID_DECLINED"
    CONFLICT_CHECK = "CONFLICT_CHECK"; CONFLICT_CLEAR = "CONFLICT_CLEAR"
    PENDING_CONFLICT_REVIEW = "PENDING_CONFLICT_REVIEW"; CONFLICT_BLOCKED = "CONFLICT_BLOCKED"
    RISK_ASSESSMENT = "RISK_ASSESSMENT"; RISK_LOW_AUTO = "RISK_LOW_AUTO"
    PENDING_RISK_APPROVAL = "PENDING_RISK_APPROVAL"; RISK_APPROVED = "RISK_APPROVED"; RISK_DECLINED = "RISK_DECLINED"
    PHASE1_COMPLETE = "PHASE1_COMPLETE"

@dataclass
class HITLRequest:
    gate: str; opportunity_id: str; context: dict; options: list[str]

HITLCallback = Callable[[HITLRequest], Awaitable[dict]]

class Orchestrator:
    def __init__(self, kernel: Kernel, repository: IWorkflowRepository, hitl_callback: Optional[HITLCallback] = None):
        self._kernel = kernel
        self._repository = repository
        self._hitl_callback = hitl_callback or self._default_hitl
        self._agents = {"capture": create_opportunity_capture_agent(kernel), "sales": create_sales_entry_agent(kernel),
                       "conflicts": create_conflicts_agent(kernel), "risk": create_risk_agent(kernel)}

    async def start_workflow(self, opportunity_input: str) -> dict:
        opp = await self._repository.create_opportunity({"opportunity": {"rawInput": opportunity_input}})
        print(f"[Orchestrator] Created: {opp['id']}")
        return await self._run_workflow(opp, opportunity_input)

    async def resume_workflow(self, opportunity_id: str, decision: dict) -> dict:
        opp = await self._repository.get_opportunity(opportunity_id)
        if not opp: raise ValueError(f"Opportunity not found: {opportunity_id}")
        opp.setdefault("decisions", []).append({"gate": opp["workflow"]["currentState"], "decision": decision.get("decision"),
                                                 "decidedAt": datetime.utcnow().isoformat() + "Z"})
        opp["workflow"]["currentState"] = self._get_next_state(WorkflowState(opp["workflow"]["currentState"]), decision).value
        await self._repository.update_opportunity(opp)
        if not self._is_terminal(WorkflowState(opp["workflow"]["currentState"])):
            return await self._run_workflow(opp)
        return opp

    async def _run_workflow(self, opp: dict, initial_input: str = None) -> dict:
        state = WorkflowState(opp["workflow"]["currentState"])
        while not self._is_terminal(state) and not self._is_hitl(state):
            print(f"[Orchestrator] State: {state.value}")
            if state == WorkflowState.DRAFT:
                opp = await self._invoke("capture", opp, initial_input, "opportunityCapture"); state = WorkflowState.VALIDATED
            elif state == WorkflowState.VALIDATED: state = WorkflowState.ANALYSING
            elif state == WorkflowState.ANALYSING:
                opp = await self._invoke("sales", opp, self._ctx(opp), "salesEntry"); state = WorkflowState.PENDING_BID_DECISION
            elif state == WorkflowState.BID_APPROVED: state = WorkflowState.CONFLICT_CHECK
            elif state == WorkflowState.CONFLICT_CHECK:
                opp = await self._invoke("conflicts", opp, self._ctx(opp), "conflicts")
                state = WorkflowState.PENDING_CONFLICT_REVIEW if opp["agentOutputs"].get("conflicts", {}).get("requiresHumanReview") else WorkflowState.CONFLICT_CLEAR
            elif state == WorkflowState.CONFLICT_CLEAR: state = WorkflowState.RISK_ASSESSMENT
            elif state == WorkflowState.RISK_ASSESSMENT:
                opp = await self._invoke("risk", opp, self._ctx(opp), "risk")
                state = WorkflowState.RISK_LOW_AUTO if opp["agentOutputs"].get("risk", {}).get("riskTier") == "Low" else WorkflowState.PENDING_RISK_APPROVAL
            elif state == WorkflowState.RISK_LOW_AUTO: state = WorkflowState.PHASE1_COMPLETE
            elif state == WorkflowState.RISK_APPROVED: state = WorkflowState.PHASE1_COMPLETE
            opp["workflow"]["currentState"] = state.value
            await self._repository.update_opportunity(opp)
        if self._is_hitl(state):
            gate_map = {WorkflowState.PENDING_BID_DECISION: ("BID_DECISION", ["BID", "NO_BID"]),
                       WorkflowState.PENDING_CONFLICT_REVIEW: ("CONFLICT_RESOLUTION", ["CLEAR", "BLOCK"]),
                       WorkflowState.PENDING_RISK_APPROVAL: ("RISK_APPROVAL", ["APPROVE", "DECLINE"])}
            gate, opts = gate_map.get(state, (state.value, ["APPROVE"]))
            print(f"[Orchestrator] HITL: {gate}")
            decision = await self._hitl_callback(HITLRequest(gate=gate, opportunity_id=opp["id"], context=opp["agentOutputs"], options=opts))
            return await self.resume_workflow(opp["id"], decision)
        if state == WorkflowState.PHASE1_COMPLETE: opp["workflow"]["stateCategory"] = "COMPLETED"
        return opp

    async def _invoke(self, agent: str, opp: dict, text: str, key: str) -> dict:
        print(f"[Orchestrator] Invoking {agent}...")
        chat = ChatHistory(); chat.add_user_message(text)
        resp = ""; 
        async for r in self._agents[agent].invoke(chat): resp = r.content
        try: out = json.loads(resp.split("```json")[-1].split("```")[0] if "```" in resp else resp)
        except: out = {"rawResponse": resp}
        out["completedAt"] = datetime.utcnow().isoformat() + "Z"
        opp["agentOutputs"][key] = out
        return opp

    def _ctx(self, opp: dict) -> str:
        return f"Agent outputs:\n{json.dumps(opp['agentOutputs'], indent=2)}\n\nOriginal:\n{opp.get('opportunity', {}).get('rawInput', '')}"

    def _get_next_state(self, state: WorkflowState, decision: dict) -> WorkflowState:
        d = decision.get("decision", "").upper()
        if state == WorkflowState.PENDING_BID_DECISION: return WorkflowState.BID_APPROVED if d == "BID" else WorkflowState.BID_DECLINED
        if state == WorkflowState.PENDING_CONFLICT_REVIEW: return WorkflowState.CONFLICT_CLEAR if d == "CLEAR" else WorkflowState.CONFLICT_BLOCKED
        if state == WorkflowState.PENDING_RISK_APPROVAL: return WorkflowState.RISK_APPROVED if d == "APPROVE" else WorkflowState.RISK_DECLINED
        return WorkflowState.PHASE1_COMPLETE

    def _is_terminal(self, s: WorkflowState) -> bool:
        return s in [WorkflowState.BID_DECLINED, WorkflowState.CONFLICT_BLOCKED, WorkflowState.RISK_DECLINED, WorkflowState.PHASE1_COMPLETE]

    def _is_hitl(self, s: WorkflowState) -> bool:
        return s in [WorkflowState.PENDING_BID_DECISION, WorkflowState.PENDING_CONFLICT_REVIEW, WorkflowState.PENDING_RISK_APPROVAL]

    async def _default_hitl(self, req: HITLRequest) -> dict:
        print(f"[HITL] Auto-approving: {req.gate}"); return {"decision": req.options[0], "decidedBy": "Auto"}
