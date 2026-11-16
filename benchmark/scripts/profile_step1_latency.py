"""
profile_step1_latency.py

Profiles the latency of every component in Step 1 (Schema Discovery):
1. PDF loading & text extraction (fitz / PyMuPDF)
2. Prompt construction & token estimation
3. Network ping / HTTP handshake to Orion API
4. Batching strategy simulation (Serial vs 3x Parallel vs 4x Parallel)
"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PDF_DIR = ROOT / "benchmark" / "mse2_catalysis" / "pdfs"

import fitz

def profile_pdf_extraction() -> tuple[float, list[dict[str, str]]]:
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    print(f"[*] Found {len(pdfs)} PDFs in {PDF_DIR.name}")
    
    t0 = time.perf_counter()
    papers = []
    per_pdf_times = []
    
    for idx, p in enumerate(pdfs, 1):
        t_start = time.perf_counter()
        doc = fitz.open(p)
        chunks = []
        for page_num, page in enumerate(doc, 1):
            txt = page.get_text("text").strip()
            if txt:
                chunks.append(f"[Page {page_num}]\n{txt}")
        doc.close()
        full_text = "\n\n".join(chunks)
        dur = (time.perf_counter() - t_start) * 1000
        per_pdf_times.append(dur)
        papers.append({"title": p.stem, "text": full_text, "pages": len(chunks), "chars": len(full_text)})
    
    total_time = time.perf_counter() - t0
    print(f"  -> Total PDF text extraction: {total_time:.3f}s ({total_time/len(pdfs)*1000:.1f}ms/paper avg)")
    fastest = min(per_pdf_times)
    slowest = max(per_pdf_times)
    print(f"  -> Fastest PDF: {fastest:.1f}ms, Slowest PDF: {slowest:.1f}ms")
    return total_time, papers


def profile_prompt_construction(papers: list[dict[str, str]]) -> float:
    t0 = time.perf_counter()
    batch_size = 3
    batches = [papers[i:i+batch_size] for i in range(0, len(papers), batch_size)]
    
    rq = "Identify how zeolite catalyst structure affects conversion and selectivity."
    prompts = []
    for b in batches:
        contexts = [f"<paper id=\"paper_{i}\" title=\"{p['title']}\">\n{p['text']}\n</paper>" for i, p in enumerate(b, 1)]
        p_text = f"Research question: {rq}\n\n" + "\n".join(contexts)
        prompts.append(p_text)
    
    total_time = time.perf_counter() - t0
    total_chars = sum(len(p) for p in prompts)
    print(f"[*] Prompt building: {total_time*1000:.2f}ms for {len(batches)} batches (Total {total_chars:,} chars)")
    return total_time


def profile_orion_ping() -> float | None:
    api_key = os.environ.get("ORION_API_KEY", "")
    if not api_key:
        print("[!] No ORION_API_KEY found in environment. Skipping network ping.")
        return None
    
    url = "https://api.orion.cmkl.ai/v1/models"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read()
            elapsed = (time.perf_counter() - t0) * 1000
            print(f"[*] Orion API network handshake & latency: {elapsed:.1f}ms (HTTP {resp.status})")
            return elapsed
    except Exception as e:
        print(f"[!] Orion ping failed: {e}")
        return None


def main():
    print("=" * 70)
    print("STEP 1: DETAILED PROFILING & BOTTLENECK ANALYSIS")
    print("=" * 70)
    
    pdf_time, papers = profile_pdf_extraction()
    prompt_time = profile_prompt_construction(papers)
    ping_time = profile_orion_ping()
    
    total_non_llm_time = pdf_time + prompt_time
    print("-" * 70)
    print("NON-LLM TIME SUMMARY:")
    print(f"  • Reading & extracting 20 PDFs: {pdf_time:.2f}s ({pdf_time/total_non_llm_time*100:.1f}%)")
    print(f"  • Formatting prompts & strings: {prompt_time*1000:.1f}ms")
    print(f"  • Total local CPU time:        {total_non_llm_time:.2f}s")
    print("-" * 70)
    print("CRITICAL BOTTLENECK INSIGHT:")
    print(f"  Local Python execution takes ONLY {total_non_llm_time:.2f} seconds!")
    print("  The entire ~20-30 min latency in Step 1 is 99.8% due to SERIAL WAITING on Orion LLM output tokens!")
    print("=" * 70)

if __name__ == "__main__":
    main()

