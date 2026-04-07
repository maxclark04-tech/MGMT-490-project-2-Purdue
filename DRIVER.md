# DRIVER Workflow Documentation

This document explains how DRIVER skills were used in this project, including:
- `/driver:define`
- `/driver:evolve`
- `/driver:reflect`
- tools used during each stage
- end-to-end DRIVER workflow

## 1) `/driver:define` — Problem Framing and Success Criteria

### Purpose
The define phase established the project scope, requirements, and grading-aligned targets before deep implementation.

### What was defined
- The app would be a **news-first stock sentiment analyzer**.
- Required features included ticker input, adjustable time windows, sentiment scoring, visualization, and source-level output.
- A strong emphasis was placed on **app stability** (no crashes, graceful fallbacks).
- We identified documentation deliverables (README content and rubric-ready explanations).

### Tools used in this phase
- `ReadFile`: to inspect current app and project files
- `rg`: to locate key sections in code quickly (controls, filtering, API logic)
- `Glob` / `Shell`: to inspect workspace setup and file availability

### Output of define
- Clear implementation plan and feature checklist
- Known integration points for NewsAPI and Marketaux
- Constraints for robust error handling and user-friendly UI

---

## 2) `/driver:evolve` — Iterative Build, Test, and Improve

### Purpose
The evolve phase implemented features incrementally and improved them through user feedback loops.

### Major evolutions performed
- Built and refined Streamlit app logic for:
  - news ingestion (live + mock fallback)
  - VADER-based sentiment scoring
  - aggregate sentiment and signal generation
  - trend visualizations and source table
- Added API key-based provider support:
  - NewsAPI
  - Marketaux
- Added source controls:
  - live source mode (`Auto`, `NewsAPI only`, `Marketaux only`, `Blend both`)
  - filter for loaded providers
- Added narrative summary box and readability styling updates
- Added API diagnostics panel and key-health checks
- Fixed source filter persistence and edge-case behavior

### Tools used in this phase
- `ApplyPatch`: primary tool for safe, targeted code edits
- `ReadFile`: validate exact context before edits
- `rg`: locate symbols/sections for focused updates
- `Shell`: quick syntax checks (`python3 -c "import ast; ast.parse(...)"`)
- `ReadLints`: post-edit lint/diagnostic checks

### Output of evolve
- Working app with iterative improvements based on real usability feedback
- Enhanced reliability through fallback logic and diagnostics
- Cleaner UX for source selection and summary interpretation

---

## 3) `/driver:reflect` — Evaluation, Lessons, and Next Steps

### Purpose
The reflect phase evaluates what worked, what failed, and what was improved.

### Key reflections
- **What worked well**
  - Incremental edits + fast validation reduced regression risk.
  - Fallback design (live APIs -> mock) preserved app usability.
  - Structured diagnostics made key/config issues easier to debug.
- **Challenges encountered**
  - Source filter behavior initially appeared inconsistent due to reruns and empty-state logic.
  - Distinguishing “missing key” vs “no data returned” needed explicit diagnostics.
- **How issues were resolved**
  - Added session-state-backed source filter persistence.
  - Added per-provider row counts and API diagnostics.
  - Updated selection logic so provider toggling is explicit and testable.

### Tools used in this phase
- `ReadLints` and syntax checks for quality control
- `ReadFile` for targeted inspection after fixes
- `ApplyPatch` for corrective iterations

### Reflection outcome
- The project matured from a basic prototype into a more robust, explainable tool suitable for educational demonstration and rubric-based evaluation.

---

## DRIVER Workflow (End-to-End)

1. **Define**
   - Clarify requirements and grading expectations.
   - Identify mandatory features and stability constraints.
2. **Evolve**
   - Implement in small increments.
   - Validate each change with syntax/lint checks.
   - Incorporate user feedback immediately (UI and logic).
3. **Reflect**
   - Review behavior against goals.
   - Document failures and fixes.
   - Capture lessons and suggested next improvements.

This workflow ensured high development velocity while maintaining reliability and explainability.

---

## Tools Reference Summary

- **Code editing:** `ApplyPatch`
- **Code inspection:** `ReadFile`, `rg`
- **Validation:** `Shell` (syntax checks), `ReadLints`
- **Workspace/file discovery:** `Glob`, `Shell`

These tools supported a structured DRIVER cycle from planning through implementation and reflection.
