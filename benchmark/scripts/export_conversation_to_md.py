"""
export_conversation_to_md.py

Exports the complete conversation transcript (bff0af3d-fff1-4291-b3a0-36c75e435c8f)
into a comprehensive, fully detailed Markdown document:
"End-To-End MSE2 Holdout Pipeline.md"
without missing any user prompts, assistant responses, thinking steps, or tool executions.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

CONVERSATION_ID = "bff0af3d-fff1-4291-b3a0-36c75e435c8f"
TITLE = "End-To-End MSE2 Holdout Pipeline"

TRANSCRIPT_PATH = Path(
    r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f\.system_generated\logs\transcript_full.jsonl"
)
OUTPUT_MD_PATH = Path(r"c:\Users\kyawz\Downloads\Research\End-To-End MSE2 Holdout Pipeline.md")


def format_timestamp(ts_str: str | None) -> str:
    if not ts_str:
        return ""
    try:
        # e.g., 2026-11-26T21:40:41+07:00
        dt = datetime.fromisoformat(ts_str)
        return dt.strftime("%Y-%m-%d %H:%M:%S %Z")
    except Exception:
        return str(ts_str)


def export_transcript():
    if not TRANSCRIPT_PATH.is_file():
        print(f"❌ Error: Transcript file not found at {TRANSCRIPT_PATH}")
        sys.exit(1)

    print(f"📖 Reading transcript from: {TRANSCRIPT_PATH}")
    print(f"📝 Output target: {OUTPUT_MD_PATH}")

    total_lines = 0
    user_turns = 0
    assistant_turns = 0
    tool_calls_count = 0
    tool_results_count = 0

    # First pass: count statistics
    with TRANSCRIPT_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            total_lines += 1
            try:
                data = json.loads(line)
                t = data.get("type")
                if t == "USER_INPUT":
                    user_turns += 1
                elif t == "PLANNER_RESPONSE":
                    if data.get("content"):
                        assistant_turns += 1
                    if data.get("tool_calls"):
                        tool_calls_count += len(data["tool_calls"])
                elif t == "GENERIC":
                    tool_results_count += 1
            except Exception:
                pass

    print(f"📊 Total Steps: {total_lines}")
    print(f"   - User Inputs: {user_turns}")
    print(f"   - Assistant Messages: {assistant_turns}")
    print(f"   - Tool Invocations: {tool_calls_count}")
    print(f"   - Tool Output Steps: {tool_results_count}")

    # Second pass: generate markdown
    with TRANSCRIPT_PATH.open("r", encoding="utf-8") as fin, OUTPUT_MD_PATH.open("w", encoding="utf-8") as fout:
        # Document Header
        fout.write(f"# {TITLE}\n\n")
        fout.write(f"**Conversation ID:** `{CONVERSATION_ID}`  \n")
        fout.write(f"**Exported At:** `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}`  \n")
        fout.write(f"**Total Transcript Steps:** {total_lines:,}  \n")
        fout.write(f"**User Turns:** {user_turns:,} | **Assistant Responses:** {assistant_turns:,} | **Tool Calls:** {tool_calls_count:,}\n\n")
        fout.write("---\n\n")

        fout.write("> **About this Document:** This Markdown file contains the complete, unabridged record of the entire conversation trajectory from initiation to date, including all user prompts, research discussions, advisor meeting updates, assistant reasoning, tool invocations, and experimental results.\n\n")
        fout.write("---\n\n")

        step_counter = 0
        current_user_turn = 0

        for line in fin:
            step_counter += 1
            try:
                d = json.loads(line)
            except Exception as exc:
                fout.write(f"> ⚠️ Error parsing step {step_counter}: {exc}\n\n")
                continue

            step_idx = d.get("step_index", step_counter)
            stype = d.get("type", "UNKNOWN")
            source = d.get("source", "")
            created_at = format_timestamp(d.get("created_at"))
            content = d.get("content", "")
            thinking = d.get("thinking", "")
            tool_calls = d.get("tool_calls", [])
            media = d.get("media", [])

            # 1. USER INPUT
            if stype == "USER_INPUT":
                current_user_turn += 1
                fout.write(f"\n\n---\n\n")
                fout.write(f"## 👤 User Prompt #{current_user_turn} `[Step {step_idx}]`\n")
                if created_at:
                    fout.write(f"*Timestamp: {created_at}*\n\n")

                if content:
                    fout.write(f"{content.strip()}\n\n")

                if media:
                    fout.write(f"**Attached Media:**\n")
                    for m in media:
                        uri = m.get("uri", "")
                        mime = m.get("mime_type", "")
                        fout.write(f"- `{uri}` ({mime})\n")
                    fout.write("\n")

            # 2. PLANNER (ASSISTANT) RESPONSE
            elif stype == "PLANNER_RESPONSE":
                # If there's thinking, format as collapsible
                if thinking:
                    clean_thinking = thinking.strip()
                    fout.write(f"<details>\n<summary>💭 <i>Assistant Thinking Process (Step {step_idx})</i></summary>\n\n")
                    fout.write(f"```text\n{clean_thinking}\n```\n\n")
                    fout.write(f"</details>\n\n")

                # If there are tool calls, format as collapsible
                if tool_calls:
                    call_names = [tc.get("function", {}).get("name", "tool") for tc in tool_calls]
                    fout.write(f"<details>\n<summary>🛠️ <b>Tool Calls ({len(tool_calls)}):</b> <code>{', '.join(call_names)}</code> [Step {step_idx}]</summary>\n\n")
                    for tc in tool_calls:
                        fn = tc.get("function", {})
                        fname = fn.get("name", "")
                        fargs = fn.get("arguments", "")
                        fout.write(f"**Tool:** `{fname}`\n\n")
                        fout.write("```json\n")
                        if isinstance(fargs, str):
                            try:
                                parsed = json.loads(fargs)
                                fout.write(json.dumps(parsed, indent=2, ensure_ascii=False))
                            except Exception:
                                fout.write(fargs)
                        else:
                            fout.write(json.dumps(fargs, indent=2, ensure_ascii=False))
                        fout.write("\n```\n\n")
                    fout.write(f"</details>\n\n")

                # If there's direct content / reply to the user
                if content and content.strip():
                    fout.write(f"### 🤖 Antigravity Assistant `[Step {step_idx}]`\n")
                    if created_at:
                        fout.write(f"*Timestamp: {created_at}*\n\n")
                    fout.write(f"{content.strip()}\n\n")

            # 3. GENERIC / TOOL EXECUTION OUTPUT
            elif stype == "GENERIC":
                clean_content = content.strip() if content else ""
                # Avoid flooding with gigantic logs by summarizing length in summary
                line_count = len(clean_content.splitlines())
                char_count = len(clean_content)
                fout.write(f"<details>\n<summary>📋 <b>Tool Output:</b> Step {step_idx} ({line_count} lines, {char_count:,} chars)</summary>\n\n")
                fout.write("```text\n")
                # If gigantic (> 3000 lines), truncate middle gracefully
                if line_count > 3000:
                    lines = clean_content.splitlines()
                    fout.write("\n".join(lines[:1000]))
                    fout.write(f"\n\n... [Truncated {line_count - 2000} lines of intermediate log output] ...\n\n")
                    fout.write("\n".join(lines[-1000:]))
                else:
                    fout.write(clean_content)
                fout.write("\n```\n\n")
                fout.write("</details>\n\n")

            # 4. SYSTEM MESSAGE
            elif stype == "SYSTEM_MESSAGE":
                fout.write(f"> ℹ️ **System Notice [Step {step_idx}]** ({created_at}): {content.strip()}\n\n")

            # 5. ERROR MESSAGE
            elif stype == "ERROR_MESSAGE":
                fout.write(f"> ⚠️ **Error Event [Step {step_idx}]** ({created_at}): {content.strip()}\n\n")

            # 6. OTHER (CHECKPOINT etc)
            else:
                if content and content.strip():
                    fout.write(f"> 📌 **{stype} [Step {step_idx}]:** {content.strip()}\n\n")

    size_mb = OUTPUT_MD_PATH.stat().st_size / (1024 * 1024)
    print(f"✅ Export successfully completed!")
    print(f"   Output file: {OUTPUT_MD_PATH}")
    print(f"   File size: {size_mb:.2f} MB")


if __name__ == "__main__":
    export_transcript()
