# Proposed SQL Detective Agent State Machine

## Goal and scope

The agent helps the player investigate SQL Detective by translating questions into database queries, analyzing the results, and producing useful investigation notes. The player decides which lead to explore next.

This design uses a generative LLM, an optional decision model, a deterministic state controller, and SQLite/note tools. It does not include autonomous lead execution, a task queue, or a multi-agent coordinator.

## Architecture

The system has three kinds of executor:

- **LLM**: Generates text and semantically rich structured outputs. It interprets user intent, reasons about tables, builds a query specification, analyzes evidence, and drafts leads and notes.
- **DECISION**: Answers constrained, typed selection questions and returns probabilities for the available options; it does not generate natural-language text. A candidate for quick table selection is `nace-ai/drex-v2.0` through DeepInfra.
- **CODE/TOOL**: Runs the state controller, reads the database schema, validates plans and SQL, builds parameterized SQL, executes read-only queries, and persists notes.

For table selection, `S3_1_QUICK_TABLE_DECISION` is a fast path for simple, single-table requests. If its top option does not meet the empirically selected confidence threshold `T` and margin `M`, or the request requires multiple tables, continue to `S3_2_FULL_LLM_TABLE_REASONING`. The DECISION model cannot ask the user a question; the generative LLM can clarify within its own state.

Do not treat a generative LLM's self-reported confidence as a calibrated probability. Although the decision model returns probabilities, evaluate them on representative table-selection examples before choosing `T` and `M`. Measure incorrect automatic selections, unnecessary fallbacks, and missed ambiguities.

## State flow

```mermaid
flowchart TD
    S0_READ_USER_INPUT --> S1_UNDERSTAND_INTENT
    S1_UNDERSTAND_INTENT --> S2_FETCH_DB_SCHEMA
    S1_UNDERSTAND_INTENT -->|Need key information: ask, wait, update intent| S1_UNDERSTAND_INTENT

    S2_FETCH_DB_SCHEMA --> S3_1_QUICK_TABLE_DECISION
    S3_1_QUICK_TABLE_DECISION -->|Simple choice, p1 >= T and p1-p2 >= M| S4_VALIDATE_TABLE_DECISION
    S3_1_QUICK_TABLE_DECISION -->|Low confidence, small margin, or multiple tables| S3_2_FULL_LLM_TABLE_REASONING
    S3_2_FULL_LLM_TABLE_REASONING --> S4_VALIDATE_TABLE_DECISION
    S3_2_FULL_LLM_TABLE_REASONING -->|Material ambiguity: ask, wait, update context| S3_2_FULL_LLM_TABLE_REASONING
    S4_VALIDATE_TABLE_DECISION -->|Valid and sufficiently clear| S5_BUILD_QUERY_SPEC
    S4_VALIDATE_TABLE_DECISION -->|Semantic decision still needed| S3_2_FULL_LLM_TABLE_REASONING

    S5_BUILD_QUERY_SPEC --> S6_VALIDATE_QUERY_SPEC
    S5_BUILD_QUERY_SPEC -->|Missing material condition: ask, wait, update spec| S5_BUILD_QUERY_SPEC
    S6_VALIDATE_QUERY_SPEC -->|Valid specification| S7_BUILD_SQL
    S6_VALIDATE_QUERY_SPEC -->|Repairable error| S5_BUILD_QUERY_SPEC
    S6_VALIDATE_QUERY_SPEC -->|Missing information changes the result| S5_BUILD_QUERY_SPEC
    S7_BUILD_SQL --> S8_VALIDATE_SQL_READ_ONLY
    S8_VALIDATE_SQL_READ_ONLY -->|Allowed query| S9_EXECUTE_SQL
    S8_VALIDATE_SQL_READ_ONLY -->|Specification error| S5_BUILD_QUERY_SPEC
    S8_VALIDATE_SQL_READ_ONLY -->|Unrecoverable error| S_REPORT_ERROR

    S9_EXECUTE_SQL -->|Rows returned| S11_ANALYZE_EVIDENCE
    S9_EXECUTE_SQL -->|No rows| S10_HANDLE_EMPTY_RESULT
    S10_HANDLE_EMPTY_RESULT -->|No safe correction: clarify within this state| S10_HANDLE_EMPTY_RESULT
    S10_HANDLE_EMPTY_RESULT -->|Safe correction| S5_BUILD_QUERY_SPEC

    S11_ANALYZE_EVIDENCE --> S12_VALIDATE_EVIDENCE_REFERENCES
    S12_VALIDATE_EVIDENCE_REFERENCES --> S13_IDENTIFY_NEXT_LEADS
    S12_VALIDATE_EVIDENCE_REFERENCES -->|Unsupported claims| S11_ANALYZE_EVIDENCE
    S13_IDENTIFY_NEXT_LEADS --> S14_WRITE_LEAD_NOTES
    S14_WRITE_LEAD_NOTES --> S15_RESPOND_TO_USER
    S15_RESPOND_TO_USER -->|New question from the player| S0_READ_USER_INPUT
```

Here, `p1` is the highest DECISION probability, `p2` is the second-highest, `T` is the minimum probability threshold, and `M` is the minimum margin. Select `T` and `M` through evaluation rather than by intuition.

## State responsibilities

| State | Executor | Responsibility |
|---|---|---|
| `S0_READ_USER_INPUT` | CODE | Read the player's question, load or create the case, and assign a turn ID. |
| `S1_UNDERSTAND_INTENT` | LLM | Identify the goal, requested facts, time range, conditions, and missing information. Return structured intent grounded in the user's wording. If clarification is needed, keep the dialogue context here and reconsider the intent after the answer. |
| `S2_FETCH_DB_SCHEMA` | CODE/TOOL | Retrieve table, column, type, and relationship descriptions from the actual schema. Exclude the `solution` table. |
| `S3_1_QUICK_TABLE_DECISION` | DECISION | Score typed table-selection options, including abstention/ambiguity. Return probabilities; do not ask the user. Pass uncertain or multi-table requests to `S3_2`. |
| `S3_2_FULL_LLM_TABLE_REASONING` | LLM | For uncertain or multi-table requests, reason about the smallest suitable table set and relationships. If user input is necessary, ask within this state and resume its decision after the answer. |
| `S4_VALIDATE_TABLE_DECISION` | CODE | Check table and relationship names against the schema and apply the confidence/margin and ambiguity-impact gates. Continue without confirmation when clear; return unresolved semantic decisions to `S3_2`. |
| `S5_BUILD_QUERY_SPEC` | LLM | Build a typed plan for columns, filters, sorting, aggregations, limits, and joins. Make assumptions explicit; clarify within this state when a missing condition could change the result. |
| `S6_VALIDATE_QUERY_SPEC` | CODE | Check columns, types, operators, relationships, scope, and limits. Allow a bounded repair attempt; send missing decision-relevant information back to `S5`. |
| `S7_BUILD_SQL` | CODE | Convert a valid query specification into parameterized SQL. |
| `S8_VALIDATE_SQL_READ_ONLY` | CODE | Validate that SQL is a single permitted read-only query with allowed tables, parameters, and a result limit. Use a read-only SQLite connection. |
| `S9_EXECUTE_SQL` | TOOL | Execute the approved query and return the rows/DataFrame with query metadata and record identifiers. |
| `S10_HANDLE_EMPTY_RESULT` | LLM + CODE | Consider why the query returned no rows. Do not silently change conditions that alter the meaning; clarify within this state when the player must choose an interpretation. |
| `S11_ANALYZE_EVIDENCE` | LLM | Summarize findings, distinguish observations from inferences, and cite source record identifiers, conflicts, and uncertainties. |
| `S12_VALIDATE_EVIDENCE_REFERENCES` | CODE | Verify that cited records exist in the query result and detect unsupported claims or duplicate leads. |
| `S13_IDENTIFY_NEXT_LEADS` | LLM + CODE | Propose separate, independent leads for the player to explore. Validate them and associate each with its supporting evidence; do not create an agent task queue. |
| `S14_WRITE_LEAD_NOTES` | LLM + TOOL | Draft and persist a self-contained note for each lead, then make the notes available to the player. |
| `S15_RESPOND_TO_USER` | LLM | Present the verified findings and notes, then let the player choose what to investigate next. |
| `S_REPORT_ERROR` | CODE | Report an explicit error after bounded repair attempts; never return a success-shaped fallback. |

Each state has explicit input and output contracts. A state that needs user input owns the clarification dialogue and resumes its own decision afterward. This is a logical state-local loop, not necessarily a blocking Python `while True`: in Streamlit, persist the pending dialogue state and resume it on the next user interaction. Keep retries for malformed output or repairable errors bounded and separate from user clarification turns.

## Lead note contract

Each note is a self-contained handoff for the player. Include the case goal and relevant shared context; the lead/question; relevant evidence in readable form with table and record identifiers; observations separated from interpretations; uncertainties or contradictions; checks already performed; and a suggested next question or action.

The note must not depend on hidden conversation history or access to the original DataFrame. The agent stores or exports the notes; the player chooses which note to use for the next investigation question.

## Suggested implementation order

1. Define typed contracts and test state transitions without model calls.
2. Add `S3_1` and compare Drex with a simple baseline on labeled questions; evaluate the threshold, margin, and fallback to `S3_2`.
3. Add the full LLM for `S3_2` and query specifications, then deterministic SQLite validation and read-only execution.
4. Add evidence-reference checks and one exportable note per independent lead.
5. Present findings and notes to the player; the player chooses the next lead.

## Current repository status

The existing `agent/` experiment selects tables and asks clarifying questions. It does not yet execute SQL, analyze results, or save notes. This document describes a proposed architecture, not implemented behavior.
