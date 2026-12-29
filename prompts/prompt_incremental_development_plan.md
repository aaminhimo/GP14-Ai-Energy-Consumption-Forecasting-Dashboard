# Prompt Record: Revise Incremental Development Plan – Group 14

## Project information
- **Group:** 14
- **Project:** AI Energy Consumption Forecasting Dashboard
- **Course:** Software Engineering (CS13477), Fall 2026
- **AI tool:** ChatGPT
- **Version / increment:** Existing Increment 0.1 (to be split into design and working checkpoints)
- **Status:** Prompt record

## Goal
Revise the existing incremental development plan by separating Increment 0.1 into a design phase and a working phase, while preserving all other content.

## Relevant requirements and design references
- Follow the course project instructions for the case-specific incremental development plan.
- Use the required distinction between a design checkpoint (`v0.x.0-design`) and its corresponding working increment (`v0.x.0`).
- Keep the plan specific to Group 14's AI Energy Consumption Forecasting Dashboard.
- Source document: the team's existing `incremental_development_plan.md` (to be supplied to the coding assistant).

## Prompt / instructions given to the AI
> We are Group 14. I have an incremental development plan and I want you to revise Increment 0.1 by splitting it into a design phase and a working phase. Keep everything else the same. Do not rewrite, remove, reorder, or otherwise change the other increments or sections. Make the revised plan a Markdown (`.md`) file.

## Intended output
- A revised `incremental_development_plan.md`.
- Increment 0.1 represented as two separate entries:
  - `v0.1.0-design` – design checkpoint for the capability covered by the original 0.1.
  - `v0.1.0` – corresponding working and tested increment for the same capability.
- All other existing plan content retained unchanged.

## Acceptance criteria
- [ ] The original Increment 0.1 is split into design and working phases.
- [ ] The two new entries describe the same capability, with design evidence in the design entry and implementation/testing evidence in the working entry.
- [ ] Every other increment and section remains unchanged.
- [ ] The output is valid, readable Markdown.
- [ ] The revised plan follows the course's versioning convention.

## Results and review
- **Output file:** `docs/incremental_development_plan.md`
- **Pull request:** https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/13
- **Reviewer:** No review was recorded for PR #13.
- **Review findings / corrections:** The plan was later shortened, and the file was renamed from `incremental_development_plan (2).md` in https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/23.
