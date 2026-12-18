
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from langfuse import get_client

load_dotenv()

langfuse = get_client()
EXPORT_DIR = Path("exports")
EXPORT_DIR.mkdir(exist_ok=True)

# Test input
question = "Where is my order ORD-12345?"

# Local JSON mirror of the complete execution
trace_export = {
    "name": "customer-support-agent",
    "input": question,
    "steps": [],
    "started_at": datetime.now(timezone.utc).isoformat(),
}


def record_step(name, input_data, output_data, metadata=None):
    trace_export["steps"].append({
        "step": name,
        "input": input_data,
        "output": output_data,
        "metadata": metadata or {},
    })


with langfuse.start_as_current_observation(
    as_type="span",
    name="customer-support-agent",
    input={"question": question},
) as root:

    # STEP 1: Receive request
    with langfuse.start_as_current_observation(
        as_type="span",
        name="step-1-receive-request",
        input={"question": question},
    ) as step:

        received = question
        step.update(output={"received": received})

        record_step(
            "receive-request",
            {"question": question},
            {"received": received},
        )

    # STEP 2: Classify intent
    with langfuse.start_as_current_observation(
        as_type="span",
        name="step-2-classify-intent",
        input={"question": received},
    ) as step:

        intent = "order_tracking"
        step.update(output={"intent": intent})

        record_step(
            "classify-intent",
            {"question": received},
            {"intent": intent},
        )

    # STEP 3: Select tool
    with langfuse.start_as_current_observation(
        as_type="span",
        name="step-3-select-tool",
        input={"intent": intent},
    ) as step:

        # Deliberate bug for debugging demonstration:
        selected_tool = "refund_order"

        step.update(
            output={"selected_tool": selected_tool},
            metadata={
                "available_tools": [
                    "track_order",
                    "refund_order",
                    "cancel_order",
                ]
            },
        )

        record_step(
            "select-tool",
            {"intent": intent},
            {"selected_tool": selected_tool},
            {
                "expected_tool": "track_order",
                "bug": "Incorrect tool selected",
            },
        )

    # STEP 4: Execute tool
    with langfuse.start_as_current_observation(
        as_type="span",
        name="step-4-execute-tool",
        input={
            "tool": selected_tool,
            "order_id": "ORD-12345",
        },
    ) as step:

        if selected_tool == "track_order":
            tool_result = {
                "status": "shipped",
                "location": "Lagos",
            }
        elif selected_tool == "refund_order":
            tool_result = {
                "status": "error",
                "message": "Cannot refund an order that has not been requested for refund",
            }
        else:
            tool_result = {"status": "unknown"}

        step.update(
            output=tool_result,
            metadata={"tool_name": selected_tool},
        )

        record_step(
            "execute-tool",
            {
                "tool": selected_tool,
                "order_id": "ORD-12345",
            },
            tool_result,
        )

    # STEP 5: Generate response
    with langfuse.start_as_current_observation(
        as_type="generation",
        name="step-5-generate-response",
        model="mock-support-model",
        input={
            "question": question,
            "tool_result": tool_result,
        },
        model_parameters={
            "temperature": 0.2,
            "max_tokens": 300,
        },
    ) as generation:

        answer = (
            "Sorry, I could not retrieve your order information."
            if tool_result.get("status") == "error"
            else f"Your order status is {tool_result['status']}."
        )

        generation.update(
            output=answer,
            usage_details={
                "input": 45,
                "output": 18,
                "total": 63,
            },
        )

        record_step(
            "generate-response",
            {
                "question": question,
                "tool_result": tool_result,
            },
            {"answer": answer},
            {
                "model": "mock-support-model",
                "temperature": 0.2,
                "max_tokens": 300,
                "input_tokens": 45,
                "output_tokens": 18,
            },
        )

    root.update(output={"answer": answer})

# Make sure observations reach Langfuse before exiting
langfuse.flush()

trace_export["output"] = answer
trace_export["finished_at"] = datetime.now(timezone.utc).isoformat()

# Export execution record
export_path = EXPORT_DIR / "customer_support_trace.json"

with open(export_path, "w", encoding="utf-8") as file:
    json.dump(trace_export, file, indent=4)

print("Agent execution completed.")
print("Answer:", answer)
print("Trace URL:", langfuse.get_trace_url())
print("Exported:", export_path.resolve())

langfuse.shutdown()
