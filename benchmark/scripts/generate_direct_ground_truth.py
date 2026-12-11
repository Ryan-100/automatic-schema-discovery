"""
generate_direct_ground_truth.py

Generates direct-paper Ground Truth Reference Answers for the 60 MSE2 Design Questions.
Follows PI Supawit Chockchowwat's directive:
Extracts full text from each holdout paper PDF and prompts Qwen 27B directly
WITHOUT schemas, databases, or SQL intermediaries.

This artifact serves two vital research roles:
1. Gold Standard Reference Answer: Scientifically authoritative baseline extracted from the paper.
2. Flat-LLM Baseline: Pure LLM direct-retrieval QA benchmark to rigorously evaluate the value
   added by our Question-Guided Relational Schema Discovery & SQL Execution pipeline.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import time
from typing import Any, Dict, List, Optional

import fitz  # PyMuPDF
import httpx
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "https://api.orion.cmkl.ai/v1"
DEFAULT_MODEL = "Qwen 3.8-27B"
MAX_OUTPUT_TOKENS = 4096

PAPER_PDF_MAP = {
    1: "1,2,4-Trimethylbenzene disproportionation over large-pore zeolites_ An experimental and theoretical study.pdf",
    2: "0.7 wt% Pt_beta-Al2O3 as a highly efficient catalyst for the hydrodeoxygenation of FAMEs to diesel-range alkanes.pdf",
    3: "13C MAS NMR mechanistic study of benzene alkylation with propane over Ga-modified H-ZSM-5 catalyst.pdf",
    4: "13C MAS NMR mechanistic study of the initial stages of propane activation over H-ZSM-5 zeolite.pdf",
    5: "A 13CO isotopic study on the CO promotion effect in methane dehydroaromatization reaction over a Mo_HMCM-49 catalyst.pdf",
    6: "A computational and conceptual DFT approach to the kinetics of acid zeolite catalyzed electrophilic aromatic substitution reactions.pdf",
    7: "A computational investigation of the decomposition of acetic acid in H-SSZ-13 and its role in the initiation of the MTO process.pdf",
    8: "A computational study of alkane hydrogen-exchange reactions on zeolites.pdf",
    9: "A computational study of methane catalytic reactions on zeolites.pdf",
    10: "A computational study of the formation of surface methoxy species in H-SSZ-13 and H-SAPO-34 frameworks.pdf",
    11: "A convenient synthesis of core-shell ZSM-5@ZnO catalysts for methane co-aromatization with propane.pdf",
    12: "A DFT Study for Catalytic Deoxygenation of Methyl Butyrate on a Lewis Acid Site of ZSM-5 Zeolite.pdf",
    13: "A DFT study on Zr-SBA-15 catalyzed ethanol to 1,3-butadiene.pdf",
    14: "A Mechanistic Study of the Brønsted-Acid Catalysis of n-Hexane to Propane + Propene, Featuring Carbonium Ions.pdf",
    15: "A modified group contribution method for estimating thermodynamic parameters of methanol-to-olefins over a SAPO-34 catalyst.pdf",
    16: "A New Mechanism for the First Carbon-Carbon Bond Formation in the MTG Process_ A Theoretical Study.pdf",
    17: "A novel BEA-type zeolite core-shell multiple catalyst for hydrogen-rich gas production from ethanol steam reforming.pdf",
    18: "A Periodic Density Functional Theory Analysis of Direct Methane Conversion into Ethylene and Aromatic Hydrocarbons Catalyzed by Mo4C2_ZSM-5.pdf",
    19: "Cu2O2+ Active Site Formation in Cu-ZSM-5 Geometric and Electronic Structure Requirements for N2O Activation.pdf",
    20: "Copper Nanoparticles Catalyst for 3-Methylindole Synthesis.pdf",
}

_CLIENT_LOCK = None
_GLOBAL_CLIENT = None
_GLOBAL_API_KEY = None


def get_client(api_key: str) -> OpenAI:
    """Thread-safe persistent OpenAI client for Orion."""
    global _GLOBAL_CLIENT, _GLOBAL_API_KEY
    if _GLOBAL_CLIENT is None or _GLOBAL_API_KEY != api_key:
        http_client = httpx.Client(
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20, keepalive_expiry=120.0),
            timeout=httpx.Timeout(900.0, connect=60.0),
        )
        _GLOBAL_CLIENT = OpenAI(
            base_url=BASE_URL,
            api_key=api_key,
            http_client=http_client,
            max_retries=0,
        )
        _GLOBAL_API_KEY = api_key
    return _GLOBAL_CLIENT


def strip_references(text: str) -> str:
    """Trim reference/bibliography sections to save context tokens."""
    match = re.search(r'\n\s*(?:references|literature cited|bibliography)\s*\n', text, re.IGNORECASE)
    if match and match.start() > len(text) * 0.4:
        return text[:match.start()].strip()
    return text.strip()


def extract_pdf_clean_text(pdf_path: Path, cache_dir: Path) -> str:
    """Extract clean text from PDF with disk caching and reference removal."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{pdf_path.stem}.txt"
    if cache_file.exists():
        return cache_file.read_text(encoding="utf-8")

    pages: List[str] = []
    with fitz.open(pdf_path) as doc:
        for idx, page in enumerate(doc, 1):
            t = page.get_text("text").strip()
            if t:
                pages.append(f"--- [Page {idx}] ---\n{t}")
    raw_full = "\n\n".join(pages)
    cleaned = strip_references(raw_full)
    cache_file.write_text(cleaned, encoding="utf-8")
    return cleaned


def build_direct_qa_prompt(q_spec: Dict[str, Any], paper_text: str) -> tuple[str, str]:
    """Build system and user prompts for direct-paper QA baseline."""
    system_prompt = (
        "You are an expert heterogeneous catalysis researcher. "
        "Answer the technical catalyst design question based strictly and comprehensively "
        "on the provided scientific research paper text.\n\n"
        "Ground all answers with precise chemical mechanisms, catalyst compositions, active sites, "
        "operating conditions (temperatures, pressures, flow rates), and quantitative metrics "
        "(conversions, selectivities, yields, activation energies) directly reported in the text. "
        "Do not invent or extrapolate metrics not supported by the document."
    )

    key_params = q_spec.get("key_design_parameters", [])
    if isinstance(key_params, list):
        params_str = "; ".join(str(p) for p in key_params)
    else:
        params_str = str(key_params)

    user_prompt = f"""SCIENTIFIC PAPER CONTEXT:
Title: {q_spec.get('source_paper_title', 'Catalysis Paper')}
DOI: {q_spec.get('doi', 'N/A')} | Journal: {q_spec.get('journal', 'N/A')} ({q_spec.get('publication_year', 'N/A')})

--- FULL PAPER TEXT ---
{paper_text}
--- END PAPER TEXT ---

================================================================================
CATALYST DESIGN CHALLENGE:
- Question ID:            {q_spec['question_id']} (Paper {q_spec['paper_id']:02d}, Q{q_spec.get('question_number', 1)})
- Scientific Design Axis: {q_spec.get('design_axis', '')}
- Target Reaction:        {q_spec.get('target_reaction', '')}
- Catalytic System:       {q_spec.get('catalytic_system', '')}
- Key Design Parameters:  {params_str}

QUESTION:
{q_spec['design_question']}

================================================================================
ANSWER REQUIREMENTS:
Provide a rigorous, comprehensive, and well-structured scientific answer organized into:
1. Executive Design Conclusion (direct answer to the question with key engineering recommendations)
2. Catalytic Materials & Active Sites (exact formulations, metal loadings, acid site densities, support topology)
3. Operating Conditions & Thermodynamic Boundaries (exact temperatures, pressures, feed ratios, contact times)
4. Reaction Mechanism, Intermediates & Kinetic Barriers (step-by-step pathways, transition states, activation energies in kJ/mol or kcal/mol)
5. Quantitative Performance & Validation (exact conversions %, product selectivities %, yields %, and stability/deactivation rates with units)

Ensure every stated fact is grounded directly in the paper text above.
"""
    return system_prompt, user_prompt


def call_orion_with_backoff(
    client: OpenAI,
    model: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    max_retries: int = 8
) -> Dict[str, Any]:
    """Call Orion API with robust exponential backoff on 429 throttling."""
    for attempt in range(1, max_retries + 1):
        try:
            content_parts: List[str] = []
            reasoning_parts: List[str] = []
            usage_dict: Dict[str, Any] = {}
            stream = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tokens,
                temperature=0.1,
                stream=True,
                extra_body={"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
            )
            for chunk in stream:
                if getattr(chunk, "usage", None):
                    u = chunk.usage
                    usage_dict = u.model_dump() if hasattr(u, "model_dump") else dict(u)
                for choice in getattr(chunk, "choices", []):
                    delta = getattr(choice, "delta", None)
                    if delta:
                        c = getattr(delta, "content", None)
                        if c:
                            content_parts.append(c)
                        r = getattr(delta, "reasoning_content", None)
                        if r:
                            reasoning_parts.append(r)
            stream.close()

            full_answer = "".join(content_parts).strip()
            if not full_answer and reasoning_parts:
                full_answer = "".join(reasoning_parts).strip()

            if not full_answer:
                raise RuntimeError("Empty response received from Orion.")
            return {"content": full_answer, "usage": usage_dict}

        except Exception as exc:
            err_str = str(exc).lower()
            is_429 = "429" in err_str or "rate" in err_str or "limit" in err_str or "busy" in err_str or "overloaded" in err_str
            if is_429 and attempt < max_retries:
                backoff = min(60.0, 5.0 * (1.7 ** attempt) + random.uniform(1.0, 4.0))
                print(f"   [!] [Orion Throttling] Attempt {attempt}/{max_retries}: Hit limit. Pausing {backoff:.1f}s before retry...")
                time.sleep(backoff)
            elif attempt == max_retries:
                raise RuntimeError(f"Orion call failed after {max_retries} attempts: {exc}") from exc
            else:
                time.sleep(2.0 * attempt)


def process_question(
    q_spec: Dict[str, Any],
    pdf_dir: Path,
    cache_dir: Path,
    api_key: str,
    model: str,
    force: bool = False
) -> Dict[str, Any]:
    """Process a single question and generate its direct ground truth answer."""
    qid = q_spec["question_id"].upper()
    pid = q_spec["paper_id"]
    out_dir = ROOT / "benchmark" / "results" / "design_eval" / qid
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"ground_truth_direct_{qid}.json"

    if out_file.exists() and not force:
        try:
            cached_data = json.loads(out_file.read_text(encoding="utf-8"))
            print(f"[*] Reusing completed Ground Truth for {qid} ({len(cached_data.get('ground_truth_answer', ''))} chars)")
            return cached_data
        except Exception:
            pass

    # Find PDF
    pdf_filename = PAPER_PDF_MAP.get(pid)
    if not pdf_filename:
        raise ValueError(f"No PDF mapping configured for Paper ID {pid} ({qid})")
    pdf_path = pdf_dir / pdf_filename
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    t0 = time.time()
    paper_text = extract_pdf_clean_text(pdf_path, cache_dir)
    sys_prompt, user_prompt = build_direct_qa_prompt(q_spec, paper_text)

    client = get_client(api_key)
    res = call_orion_with_backoff(client, model, sys_prompt, user_prompt)
    dur = round(time.time() - t0, 2)

    result_payload = {
        "question_id": qid,
        "paper_id": pid,
        "paper_title": q_spec.get("source_paper_title", ""),
        "design_axis": q_spec.get("design_axis", ""),
        "design_question": q_spec.get("design_question", ""),
        "target_reaction": q_spec.get("target_reaction", ""),
        "catalytic_system": q_spec.get("catalytic_system", ""),
        "ground_truth_answer": res["content"],
        "model": model,
        "usage": res.get("usage", {}),
        "runtime_seconds": dur,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    out_file.write_text(json.dumps(result_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✅ [{qid}] Ground Truth Generated in {dur}s ({len(res['content'])} chars)")
    return result_payload


def main():
    parser = argparse.ArgumentParser(description="Generate Direct-Paper Ground Truth / Flat-LLM Baseline.")
    parser.add_argument("--question-id", type=str, default=None, help="Specific question ID (e.g. P01_Q1)")
    parser.add_argument("--paper-id", type=int, default=None, help="Paper ID (1 to 20)")
    parser.add_argument("--all", action="store_true", help="Process all 60 design questions")
    parser.add_argument("--concurrency", type=int, default=3, help="Max parallel workers (recommended: 3)")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help="Model name")
    parser.add_argument("--api-key", type=str, default=None, help="Orion API key (or $env:ORION_API_KEY)")
    parser.add_argument("--force", action="store_true", help="Force regenerate existing ground truth files")

    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("ORION_API_KEY", "").strip()
    if not api_key:
        print("❌ Error: ORION_API_KEY is not set in environment or passed via --api-key.")
        print("   Set it in PowerShell via: $env:ORION_API_KEY = 'your_key'")
        sys.exit(1)

    dq_file = ROOT / "benchmark" / "data" / "mse2_design_questions.json"
    if not dq_file.exists():
        print(f"❌ Error: {dq_file} not found.")
        sys.exit(1)

    data = json.loads(dq_file.read_text(encoding="utf-8"))
    questions = data.get("design_questions", [])

    # Filter targets
    if args.question_id:
        target_qid = args.question_id.strip().upper()
        targets = [q for q in questions if q["question_id"].upper() == target_qid]
        if not targets:
            print(f"❌ Question ID {target_qid} not found in {dq_file.name}")
            sys.exit(1)
    elif args.paper_id is not None:
        targets = [q for q in questions if q["paper_id"] == args.paper_id]
        if not targets:
            print(f"❌ No questions found for Paper ID {args.paper_id}")
            sys.exit(1)
    elif args.all:
        targets = questions
    else:
        print("Please specify --question-id <ID>, --paper-id <N>, or --all")
        sys.exit(0)

    pdf_dir = ROOT / "benchmark" / "mse2_catalysis" / "pdfs"
    cache_dir = ROOT / "benchmark" / "results" / "design_eval" / "_pdf_text_cache"

    print("=" * 80)
    print("🚀 DIRECT-PAPER GROUND TRUTH BASELINE GENERATOR")
    print(f"   Target Questions: {len(targets)} question(s)")
    print(f"   Model:            {args.model}")
    print(f"   Concurrency:      {args.concurrency} worker(s)")
    print(f"   Force Rerun:      {args.force}")
    print("=" * 80)

    t_start = time.time()
    completed = 0
    failed = 0

    if args.concurrency > 1 and len(targets) > 1:
        with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
            futures = {
                executor.submit(process_question, q, pdf_dir, cache_dir, api_key, args.model, args.force): q["question_id"]
                for q in targets
            }
            for future in as_completed(futures):
                qid = futures[future]
                try:
                    future.result()
                    completed += 1
                except Exception as exc:
                    print(f"❌ [{qid}] Failed: {exc}")
                    failed += 1
    else:
        for idx, q in enumerate(targets, 1):
            qid = q["question_id"]
            print(f"\n>>> [{idx}/{len(targets)}] Processing {qid} (Paper {q['paper_id']:02d})...")
            try:
                process_question(q, pdf_dir, cache_dir, api_key, args.model, args.force)
                completed += 1
            except Exception as exc:
                print(f"❌ [{qid}] Failed: {exc}")
                failed += 1

    total_time = round((time.time() - t_start) / 60, 2)
    print("\n" + "=" * 80)
    print(f"🏁 FINISHED: {completed} Succeeded, {failed} Failed across {len(targets)} questions in {total_time} min.")
    print("=" * 80)
    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
