from semantic_kernel import Kernel
from semantic_kernel.agents import ChatCompletionAgent
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior

INSTRUCTIONS = """You are the Risk Agent. Assess engagement risk.
## Risk Factors: PEP (+25), Sanctions (+50), High-risk jurisdiction (+15), High-risk sector (+20)
## Tiers: Low (0-19) Auto-approve, Medium (20-39) Risk Partner, High (40+) Risk Partner + QRMP
## Output (JSON only)
```json
{"riskScore": 15, "riskTier": "Low",
 "triggersIdentified": [{"trigger": "name", "category": "Client", "points": 10}],
 "approvalRequired": {"level": "Auto", "approvers": []},
 "recommendation": {"decision": "APPROVE", "reasoning": ""}}
```"""

def create_risk_agent(kernel: Kernel) -> ChatCompletionAgent:
    settings = kernel.get_prompt_execution_settings_from_service_id("chat")
    settings.function_choice_behavior = FunctionChoiceBehavior.Auto()
    return ChatCompletionAgent(kernel=kernel, name="RiskAgent", instructions=INSTRUCTIONS, execution_settings=settings)
