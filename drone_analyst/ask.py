"""`ask` command: answer a question using the tool - with a model if one is
configured, otherwise by calling the tool directly (and saying so clearly)."""

import json
import os

from .tools import build_tool

# Used by --demo. In direct mode a HUMAN (this table) picks the arguments;
# with a chat model, the MODEL picks them.
DEMO = [
    ("How many times did truck T-201 visit?", {"object_filter": "T-201"}),
    ("Was there a loitering alert at the main gate?", {"location": "main_gate"}),
]

MODEL_NAME = os.environ.get("DRONE_ANALYST_MODEL", "anthropic:claude-sonnet-5-5")
SYSTEM = ("You are a drone security analyst. Answer ONLY from the tool's results. "
          "Quote timestamps, locations and frame ids. If the tool returns nothing, say so.")


def model_available():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def ask_with_model(tool, question):
    from langchain.chat_models import init_chat_model
    from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

    llm = init_chat_model(MODEL_NAME).bind_tools([tool])
    messages = [SystemMessage(SYSTEM), HumanMessage(question)]
    reply = llm.invoke(messages)
    messages.append(reply)
    if not reply.tool_calls:
        print("  Model did NOT call the tool. Its answer is therefore not grounded in the database:")
        print("  " + str(reply.content))
        return None
    for call in reply.tool_calls:
        print(f"  MODEL CHOSE TOOL: {call['name']}  args={call['args']}")
        result = tool.invoke(call["args"])
        messages.append(ToolMessage(content=result, tool_call_id=call["id"]))
    final = llm.invoke(messages)
    print("  MODEL ANSWER: " + str(final.content))
    return json.loads(result)


def ask_direct(tool, args):
    print("  [DIRECT TOOL CALL - no chat model was involved. The arguments below were "
          "chosen by this script, not by an AI.]")
    print(f"  tool={tool.name}  args={args}")
    return json.loads(tool.invoke(args))


def run(db_path, question, demo, direct, object_filter, location):
    tool = build_tool(db_path)
    use_model = model_available() and not direct
    mode = f"MODEL ({MODEL_NAME})" if use_model else "DIRECT TOOL CALL (no model, no API key used)"
    print(f"Mode: {mode}\n")

    if not use_model and not demo and not (object_filter or location):
        print("No chat model is configured (ANTHROPIC_API_KEY not set), so free-text questions "
              "can't be answered.\nUse --demo, or direct mode: --object T-201 and/or --location main_gate.")
        return 1
    jobs = DEMO if demo else [(question, {"object_filter": object_filter or "",
                                          "location": location or ""})]
    for q, args in jobs:
        print(f"Q: {q}")
        if use_model:
            result = ask_with_model(tool, q)
        else:
            result = ask_direct(tool, args)
        if result is not None:
            print("  TOOL RESULT:")
            print("\n".join("    " + line for line in json.dumps(result, indent=2).splitlines()))
        print()
    return 0
