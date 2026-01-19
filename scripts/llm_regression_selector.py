import os
import json
import argparse
import subprocess
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ART = Path("artifacts")
ART.mkdir(exist_ok=True)

OUT_PATH = ART / "selected_plan.json"


# -------------------------
# Helpers
# -------------------------
def run(cmd):
    """Run command and return stdout text."""
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def truncate(text: str, max_chars: int = 4500) -> str:
    if not text:
        return ""
    return text if len(text) <= max_chars else text[:max_chars] + "\n...\n(TRUNCATED)"


# -------------------------
# Git diff collectors
# -------------------------
def get_local_diff_data():
    """
    Local changes = working tree diff.
    """
    changed_files = run(["git", "diff", "--name-only"]).splitlines()
    stat = run(["git", "diff", "--stat"])
    patch = run(["git", "diff", "--unified=1"])
    return {
        "mode": "local",
        "compare": "Working Tree",
        "changed_files": [x for x in changed_files if x.strip()],
        "diff_stat": stat,
        "diff_patch_snippet": truncate(patch),
    }


def get_compare_diff_data(base_ref: str, target_ref: str):
    """
    Branch compare diff = base..target
    Example:
      remotes/origin/main..remotes/origin/release/week_3
    """
    compare_range = f"{base_ref}..{target_ref}"
    changed_files = run(["git", "diff", "--name-only", compare_range]).splitlines()
    stat = run(["git", "diff", "--stat", compare_range])
    patch = run(["git", "diff", "--unified=1", compare_range])
    return {
        "mode": "branch_compare",
        "compare": compare_range,
        "changed_files": [x for x in changed_files if x.strip()],
        "diff_stat": stat,
        "diff_patch_snippet": truncate(patch),
    }


# -------------------------
# Enterprise-safe rules (fallback + guardrails)
# -------------------------
def rule_based_suite(changed_files, diff_stat_text=""):
    """
    Safe enterprise defaults:
    - config/framework change => full_regression
    - checkout/cart/inventory => regression
    - login only => smoke
    - huge change => full_regression
    - no change => smoke
    """

    joined = " ".join(changed_files).lower()

    # If nothing changed, still run smoke as gate
    if not changed_files:
        return {
            "recommended_marker": "smoke",
            "risk": "low",
            "reasoning": "No changes detected. Running smoke gate as safe default."
        }

    # If major framework config touched
    if any(x in joined for x in ["conftest.py", "config.py", "pytest.ini", "requirements", "requirement.txt"]):
        return {
            "recommended_marker": "full_regression",
            "risk": "high",
            "reasoning": "Framework/config changes detected → full regression required."
        }

    # If core payment flow areas changed
    if any(x in joined for x in ["checkout", "cart", "inventory_page.py"]):
        return {
            "recommended_marker": "regression",
            "risk": "medium",
            "reasoning": "Core payment flow modules changed (checkout/cart/inventory) → regression recommended."
        }

    # If only login related
    if "login" in joined:
        return {
            "recommended_marker": "smoke",
            "risk": "low",
            "reasoning": "Login-related change only → smoke suite recommended."
        }

    # If change set looks large (volume-based guardrail)
    # Example heuristic: many files changed OR big diff_stat size
    if len(changed_files) >= 15 or diff_stat_text.count("\n") >= 15:
        return {
            "recommended_marker": "full_regression",
            "risk": "high",
            "reasoning": "Large change set detected → full regression for release safety."
        }

    return {
        "recommended_marker": "smoke",
        "risk": "low",
        "reasoning": "Low-risk change detected → smoke suite recommended."
    }


# -------------------------
# Main
# -------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref", type=str, default="")
    parser.add_argument("--target-ref", type=str, default="")
    args = parser.parse_args()

    # Decide mode
    if args.base_ref and args.target_ref:
        diff_data = get_compare_diff_data(args.base_ref, args.target_ref)
    else:
        diff_data = get_local_diff_data()

    changed_files = diff_data["changed_files"]
    diff_stat = diff_data["diff_stat"]
    diff_patch = diff_data["diff_patch_snippet"]

    # If OPENAI key missing -> rule-based plan only
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini-2024-07-18").strip()

    if not api_key:
        rb = rule_based_suite(changed_files, diff_stat)
        payload = {
            "engine": "rule_based",
            "model": "n/a",
            "mode": diff_data["mode"],
            "compare": diff_data["compare"],
            "changed_files": changed_files,
            "recommended_markers": [rb["recommended_marker"]],
            "risk": rb["risk"],
            "reason": rb["reasoning"]
        }
        OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"✅ PLAN GENERATED (Rule Based) [{diff_data['compare']}]")
        print("Recommended:", rb["recommended_marker"])
        print("Risk:", rb["risk"])
        return

    # LLM plan
    from openai import OpenAI
    from pydantic import BaseModel
    from typing import Literal

    client = OpenAI()

    class Plan(BaseModel):
        recommended_marker: Literal["smoke", "regression", "full_regression"]
        risk: Literal["low", "medium", "high"]
        reasoning: str

    prompt = f"""
You are a QA Regression Impact Analyzer for a Banking Payments UI automation suite.
We use SauceDemo as a Payments UI simulation.

You must output ONE recommended suite:
- smoke (fast gate)
- regression (all functional flows)
- full_regression (release week / highest safety)

Enterprise guardrails:
- If framework/config changes exist => full_regression
- If core payment flow modules changed (checkout/cart/inventory) => regression
- If huge change set => full_regression
- If only login changes => smoke
- If unsure => regression (safety)

Diff mode: {diff_data["mode"]}
Compare range: {diff_data["compare"]}

Changed files:
{changed_files}

Diff stat:
{diff_stat}

Diff snippet:
{diff_patch}
"""

    resp = client.responses.parse(
        model=model,
        input=[
            {"role": "system", "content": "Return strict regression suite plan JSON."},
            {"role": "user", "content": prompt},
        ],
        text_format=Plan,
    )

    plan = resp.output_parsed

    payload = {
        "engine": "llm",
        "model": model,
        "mode": diff_data["mode"],
        "compare": diff_data["compare"],
        "changed_files": changed_files,
        "recommended_markers": [plan.recommended_marker],
        "risk": plan.risk,
        "reason": plan.reasoning,
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"✅ PLAN GENERATED (LLM) [{diff_data['compare']}]")
    print("Recommended:", plan.recommended_marker)
    print("Risk:", plan.risk)
    print("Reason:", plan.reasoning)


if __name__ == "__main__":
    main()
