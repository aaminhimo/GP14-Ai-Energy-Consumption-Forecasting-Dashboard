# Prompt Record: Create Use Case and Data Flow Diagrams – Group 14

## Project information
- **Group:** 14
- **Project:** AI Energy Consumption Forecasting Dashboard
- **Course:** Software Engineering (CS13477), Fall 2026
- **AI tool:** ChatGPT
- **Version / increment:** Design documentation for Oral Examination 1
- **Status:** Prompt record

## Goal
Prepare the missing use case and data flow diagrams for Group 14's project so the team can include and explain them during Oral Examination 1.

## Relevant requirements and design references
- Group 14's assigned case study is the **AI Energy Consumption Forecasting Dashboard**.
- The system analyzes building/environmental measurements and predicts appliance energy use.
- The expected dashboard supports historical measurements, predicted consumption, comparison of actual and predicted values, and simulated new-input / what-if predictions.
- Use the course project instructions as the basis for the diagrams. The instructions require a Use Case Diagram and identify DFD as an appropriate behavioral/data model for strongly data-driven workflows.
- Dataset named in the case study: **UCI Appliances Energy Prediction**.

## Prompt / instructions given to the AI
> We are Group 14. Create the use case diagram and data flow diagrams for our AI Energy Consumption Forecasting Dashboard. These diagrams are missing from the material we need for Oral Examination 1. Base them on our assigned case study and project instructions, and provide them as Markdown (`.md`) files. Keep the diagrams consistent with the stated project scope and clearly identify any assumptions that need confirmation.

## Intended output
- A Markdown file documenting the Use Case Diagram.
- A separate Markdown file documenting the Data Flow Diagrams, including Level 0 (context) and Level 1 where appropriate.
- Brief descriptions of actors, processes, data flows, and assumptions so the team can explain the diagrams.

## Acceptance criteria
- [ ] The use case diagram represents the dashboard user's interactions with the system.
- [ ] The DFD Level 0 shows the system boundary and external entities/data flows.
- [ ] The DFD Level 1 decomposes the main data processing and prediction workflow.
- [ ] The diagrams reflect the Group 14 case-study scope rather than unrelated features.
- [ ] Assumptions are stated clearly and are not presented as confirmed implementation facts.
- [ ] The diagrams are provided in readable, editable Markdown source.
- [ ] The team reviews the diagrams against its actual requirements and implementation before submission.

## Results and review
- **Output files:** `uml/use case/use_case_diagram.md` and `uml/data flow diagrams/data_flow_diagrams.md`
- **Pull request:** https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/12 and https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/16
- **Reviewer:** No review was recorded for PR #12 and PR #16.
- **Review findings / corrections:** The final diagrams are SVG files with editable sources. Missing prediction flows were added to the data flow diagrams in https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/40. The users, and the use case numbers, did not match `docs/requirements.md`; this was corrected in https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/65 (use case diagram) and https://github.com/aaminhimo/GP14-Ai-Energy-Consumption-Forecasting-Dashboard/pull/69 (data flow diagrams).
