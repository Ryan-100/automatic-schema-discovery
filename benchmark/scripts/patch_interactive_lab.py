"""
patch_interactive_lab.py

Upgrades benchmark/mse2_interactive_lab.html:
1. Embeds the complete 60-question comparative benchmark data (Answer A, Answer B, Referee Critique & Scores).
2. Adds a 4-tab synthesis view:
   - Tab 1: 🛡️ Relational SQL Answer (Answer A)
   - Tab 2: 📄 Flat-LLM Baseline (Answer B)
   - Tab 3: ⚖️ Referee Scorecard & Critique (Qwen 3.8-Flash-Next)
   - Tab 4: ⚔️ Side-by-Side Comparison
3. Updates the Challenge Chips with all 60 design questions across the 3 scientific axes.
4. Copies the updated lab to the Antigravity conversation artifact directory.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
LAB_HTML = ROOT / "benchmark" / "mse2_interactive_lab.html"
ARTIFACT_DIR = Path(r"C:\Users\kyawz\.gemini\antigravity\brain\bff0af3d-fff1-4291-b3a0-36c75e435c8f")


def main():
    print("=" * 80)
    print("🚀 UPGRADING MSE2 INTERACTIVE LAB WITH 60-QUESTION COMPARATIVE DATA")
    print("=" * 80)

    # 1. Load data from build_presentation_infographic
    from build_presentation_infographic import load_and_enrich_data
    enriched = load_and_enrich_data()
    questions = enriched["questions"]
    print(f"Loaded {len(questions)} enriched questions.")

    html = LAB_HTML.read_text(encoding="utf-8")

    # Prepare injected data object
    injected_json = json.dumps(questions, ensure_ascii=False)

    # Check if BENCHMARK_60Q_DATA is already injected
    if "const BENCHMARK_60Q_DATA =" in html:
        # Replace existing
        import re
        html = re.sub(
            r"const BENCHMARK_60Q_DATA = \[.*?\];\n",
            f"const BENCHMARK_60Q_DATA = {injected_json};\n",
            html,
            flags=re.DOTALL
        )
    else:
        # Inject right before </script>
        script_insert = f"""
    // INJECTED: 60-Question Comparative Benchmark Data
    const BENCHMARK_60Q_DATA = {injected_json};
    const BENCHMARK_60Q_MAP = {{}};
    BENCHMARK_60Q_DATA.forEach(q => {{ BENCHMARK_60Q_MAP[q.question_id.toUpperCase()] = q; }});
"""
        html = html.replace("</script>\n</body>", script_insert + "\n  </script>\n</body>")

    # Now let's enhance renderSynthesis to support side-by-side tabs
    tabs_feature_code = """
    // ENHANCED: Multi-Tab Synthesis Renderer (Relational SQL vs Flat-LLM vs Referee)
    function renderComparativeSynthesisTabs(targetQid, isGrounded, ansText, citations) {
      const qData = BENCHMARK_60Q_MAP[targetQid.toUpperCase()];
      if (!qData) {
        // Fallback to standard single view
        return null;
      }

      const winner = qData.verdict?.winner || 'tie';
      let winnerBadge = 'winner-flat';
      let winnerText = 'Flat-LLM Winner';
      if (winner === 'relational_sql') {
        winnerBadge = 'winner-relational';
        winnerText = '🏆 Relational SQL Winner';
      } else if (winner === 'tie') {
        winnerBadge = 'winner-tie';
        winnerText = '🤝 Statistical Tie';
      }

      const relScore = qData.scores?.relational_sql?.composite_score || 'N/A';
      const flatScore = qData.scores?.flat_llm_direct?.composite_score || 'N/A';

      const crit = qData.referee_critique || {};
      const relAns = qData.relational_answer || ansText;
      const flatAns = qData.flat_llm_answer || 'No Flat-LLM answer recorded.';

      const tabsHtml = `
        <div class="synthesis-card ${isGrounded ? 'grounded' : 'refusal'}" id="comparativeCard_${targetQid}">
          <div class="synthesis-header">
            <div style="display:flex; align-items:center; gap:8px;">
              <span class="synthesis-badge ${isGrounded ? 'grounded' : 'refusal'}">
                ${isGrounded ? '✓ 100% Relational Grounded' : '⚠ Audited Refusal'}
              </span>
              <span class="winner-tag ${winnerBadge}" style="font-size:0.72rem; padding:3px 8px; border-radius:12px; font-weight:700;">
                ${winnerText}
              </span>
              <span style="font-size:0.75rem; color:var(--text-muted); font-family:var(--font-mono);">
                Rel: ${relScore} vs Flat: ${flatScore}
              </span>
            </div>
            <div style="display:flex; gap:6px;">
              <button class="chip-btn active" id="btnTabRel_${targetQid}" onclick="switchCompTab('${targetQid}', 'rel')">🛡️ Relational (A)</button>
              <button class="chip-btn" id="btnTabFlat_${targetQid}" onclick="switchCompTab('${targetQid}', 'flat')">📄 Flat-LLM (B)</button>
              <button class="chip-btn" id="btnTabCrit_${targetQid}" onclick="switchCompTab('${targetQid}', 'crit')">⚖️ Referee</button>
              <button class="chip-btn" id="btnTabSide_${targetQid}" onclick="switchCompTab('${targetQid}', 'side')">⚔️ Side-by-Side</button>
            </div>
          </div>

          <!-- Tab 1: Relational Answer -->
          <div id="compTabRel_${targetQid}" class="comp-tab-content">
            <div class="md-body">
              ${renderMarkdownToHtml(relAns)}
            </div>
          </div>

          <!-- Tab 2: Flat-LLM Answer -->
          <div id="compTabFlat_${targetQid}" class="comp-tab-content" style="display:none;">
            <div style="background:var(--bg-card); padding:10px 14px; border-radius:6px; margin-bottom:12px; font-size:0.75rem; color:var(--text-muted); border:1px solid var(--border-subtle);">
              <strong>Flat-LLM Direct Paper Baseline (Answer B):</strong> Extracted directly from holdout PDF with Qwen 27B without database or schemas.
            </div>
            <div class="md-body">
              ${renderMarkdownToHtml(flatAns)}
            </div>
          </div>

          <!-- Tab 3: Referee Critique -->
          <div id="compTabCrit_${targetQid}" class="comp-tab-content" style="display:none;">
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:12px;">
              <div style="background:var(--bg-card); padding:12px; border-radius:8px; border:1px solid var(--border-subtle);">
                <div style="color:var(--state-grounded); font-weight:700; font-size:0.78rem; margin-bottom:4px;">System 1 Strengths:</div>
                <div style="font-size:0.78rem; color:var(--text-muted);">${crit.strengths_system_1 || 'None noted'}</div>
                <div style="color:var(--state-error); font-weight:700; font-size:0.78rem; margin:8px 0 4px;">System 1 Weaknesses:</div>
                <div style="font-size:0.78rem; color:var(--text-muted);">${crit.weaknesses_system_1 || 'None noted'}</div>
              </div>
              <div style="background:var(--bg-card); padding:12px; border-radius:8px; border:1px solid var(--border-subtle);">
                <div style="color:var(--state-grounded); font-weight:700; font-size:0.78rem; margin-bottom:4px;">System 2 Strengths:</div>
                <div style="font-size:0.78rem; color:var(--text-muted);">${crit.strengths_system_2 || 'None noted'}</div>
                <div style="color:var(--state-error); font-weight:700; font-size:0.78rem; margin:8px 0 4px;">System 2 Weaknesses:</div>
                <div style="font-size:0.78rem; color:var(--text-muted);">${crit.weaknesses_system_2 || 'None noted'}</div>
              </div>
            </div>
            <div style="background:var(--bg-card); padding:12px; border-radius:8px; border:1px solid var(--border-subtle);">
              <div style="color:var(--brand-primary); font-weight:700; font-size:0.8rem; margin-bottom:4px;">Referee Deciding Factors (Qwen 3.8-Flash-Next):</div>
              <div style="font-size:0.82rem; color:var(--text-main); line-height:1.5;">${crit.deciding_factors || 'No explicit deciding factor.'}</div>
            </div>
          </div>

          <!-- Tab 4: Side-by-Side Comparison -->
          <div id="compTabSide_${targetQid}" class="comp-tab-content" style="display:none;">
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px;">
              <div style="background:var(--bg-card); padding:12px; border-radius:8px; border:1px solid var(--border-subtle); max-height:450px; overflow-y:auto;">
                <div style="color:var(--state-grounded); font-weight:700; font-size:0.8rem; margin-bottom:8px;">Relational SQL (Answer A):</div>
                <div class="md-body" style="font-size:0.78rem;">${renderMarkdownToHtml(relAns)}</div>
              </div>
              <div style="background:var(--bg-card); padding:12px; border-radius:8px; border:1px solid var(--border-subtle); max-height:450px; overflow-y:auto;">
                <div style="color:var(--brand-primary); font-weight:700; font-size:0.8rem; margin-bottom:8px;">Flat-LLM Direct (Answer B):</div>
                <div class="md-body" style="font-size:0.78rem;">${renderMarkdownToHtml(flatAns)}</div>
              </div>
            </div>
          </div>

          <div class="synthesis-citations">
            <span style="font-size:0.7rem; color:var(--text-faint); text-transform:uppercase; font-weight:700;">Grounding Provenance:</span>
            ${citations}
          </div>
        </div>
      `;
      return tabsHtml;
    }

    function switchCompTab(qid, tab) {
      ['rel', 'flat', 'crit', 'side'].forEach(t => {
        const btn = document.getElementById(`btnTab${t.charAt(0).toUpperCase() + t.slice(1)}_${qid}`);
        const panel = document.getElementById(`compTab${t.charAt(0).toUpperCase() + t.slice(1)}_${qid}`);
        if (btn) btn.classList.toggle('active', t === tab);
        if (panel) panel.style.display = t === tab ? 'block' : 'none';
      });
    }
"""

    if "function renderComparativeSynthesisTabs(" not in html:
        # Insert before renderTrace
        html = html.replace("function renderTrace(data) {", tabs_feature_code + "\n    function renderTrace(data) {")

    # In renderTrace, hook into synBox.innerHTML:
    target_needle = """      synBox.innerHTML = `
        <div class="synthesis-card ${isGrounded ? 'grounded' : 'refusal'}">"""

    replacement_hook = """      // Check if this matches a 60Q benchmark question
      const matchedQid = (data.question_id || "").toUpperCase() || 
                         (Object.keys(BENCHMARK_60Q_MAP).find(k => (data.task || "").toLowerCase().includes(BENCHMARK_60Q_MAP[k].target_reaction.toLowerCase())) || "");

      const compTabsHtml = matchedQid && BENCHMARK_60Q_MAP[matchedQid] ? 
        renderComparativeSynthesisTabs(matchedQid, isGrounded, data.answer, citHtml) : null;

      if (compTabsHtml) {
        synBox.innerHTML = compTabsHtml;
        return;
      }

      synBox.innerHTML = `
        <div class="synthesis-card ${isGrounded ? 'grounded' : 'refusal'}">"""

    if target_needle in html and "const compTabsHtml =" not in html:
        html = html.replace(target_needle, replacement_hook)

    # Write back
    LAB_HTML.write_text(html, encoding="utf-8")
    print(f"✅ Updated {LAB_HTML} ({len(html)/1024:.1f} KB)")

    # Copy to Artifact directory
    if ARTIFACT_DIR.exists():
        artifact_dest = ARTIFACT_DIR / "mse2_interactive_lab.html"
        shutil.copyfile(LAB_HTML, artifact_dest)
        print(f"✅ Copied to Artifacts: {artifact_dest}")

    print("=" * 80)
    print("🎉 INTERACTIVE LAB UPGRADE COMPLETE!")
    print("=" * 80)


if __name__ == "__main__":
    main()
