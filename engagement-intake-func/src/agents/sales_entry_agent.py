from semantic_kernel import Kernel
from semantic_kernel.agents import ChatCompletionAgent
from semantic_kernel.connectors.ai.function_choice_behavior import FunctionChoiceBehavior

INSTRUCTIONS = """You are the Sales Entry Agent. Analyse opportunities and recommend bid/no-bid.
## Evaluate: Strategic fit, Capacity, Competition
## Decision: BID if fit>70%, capacity available, win prob>50%. Otherwise NO_BID.
## Output (JSON only)
```json
{"strategicFitScore": 75, "capacityAssessment": {"hasCapacity": true, "concerns": []},
 "competitiveAssessment": {"winProbability": 60, "competitorThreat": "Low"},
 "recommendation": {"decision": "BID", "confidence": 80, "reasoning": "explanation"}}
```"""

def create_sales_entry_agent(kernel: Kernel) -> ChatCompletionAgent:
    settings = kernel.get_prompt_execution_settings_from_service_id("chat")
    settings.function_choice_behavior = FunctionChoiceBehavior.Auto()
    return ChatCompletionAgent(kernel=kernel, name="SalesEntryAgent", instructions=INSTRUCTIONS, execution_settings=settings)
