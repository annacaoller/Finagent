FinAgent

FinAgent is a structured financial analysis agent designed to process, categorize, and analyze personal or small business financial data in a deterministic and extensible way. The project serves as a foundational implementation of an agentic finance system, emphasizing reproducibility, configuration-driven behavior, strong typing, and explicit pipeline orchestration.

The current release establishes a fully functional rule-based pipeline capable of ingesting financial statements in CSV format, normalizing transaction data, applying configurable categorization logic, computing financial metrics, and generating budget alerts. The architecture has been intentionally designed to support future extensions such as forecasting, recommendation systems, and optional LLM-assisted decision layers.

Philosophy and Design Goals

FinAgent is built around clarity and explicitness. Each execution is treated as a reproducible run that generates structured artifacts inside a dedicated run directory. All transformations are deterministic and driven by configuration files rather than embedded heuristics.

The system separates concerns into distinct layers. Ingestion and normalization are isolated from categorization logic. Financial computation is independent from rule evaluation. The command-line interface orchestrates these layers without embedding business logic. This structure enables controlled evolution of the system without breaking core guarantees.

The project prioritizes strong validation through Pydantic models and typed domain entities. Transaction integrity, categorization metadata, and metrics outputs are validated at every stage of the pipeline. This ensures predictable behavior and simplifies debugging and future refactoring.

Architecture

The pipeline follows a sequential but modular execution model.

First, financial data is ingested from a CSV source and normalized into a canonical transaction schema. The normalization stage guarantees consistent types, currency handling, transaction direction, and identifier generation.

Second, the categorization engine applies a rule hierarchy composed of merchant mapping, regular expression rules, keyword-based classification, and fallback defaults. All rules are configuration-driven and loaded from YAML files. The categorization stage produces enriched transactions with category, confidence score, method metadata, and associated tags.

Third, the analysis stage computes aggregated metrics including total income, total expenses, net result, category breakdown, and top merchants. Budget validation is performed against configurable monthly thresholds, generating structured alert objects when limits are exceeded.

Each run produces explicit artifacts that document intermediate and final states of the pipeline. This includes normalized transactions, enriched transactions, computed metrics, and alerts.

Configuration

Categorization rules and budgets are fully externalized.

Rules are defined in YAML configuration files that support merchant maps, regex patterns, keyword sets, and default fallback behavior. This allows behavior changes without modifying application code.

Budget definitions are defined separately and are loaded dynamically depending on the execution mode. When expenses exceed configured thresholds, structured budget alerts are generated as part of the analysis stage.

This configuration-first approach makes the system predictable, testable, and adaptable to new financial domains.

Command Line Interface

FinAgent exposes a structured CLI interface implemented with Typer. The command hierarchy separates ingestion, analysis, and reporting concerns.

The run csv command performs ingestion, normalization, and categorization in a single execution and generates a dedicated run directory. The analyze command processes enriched transactions to compute metrics and alerts. The report command renders a formatted terminal summary of financial results and detected alerts.

Each command is designed to operate on explicit inputs and produce traceable artifacts. No implicit state is used across runs.

Testing and Validation

The project includes a dedicated test suite that validates rule evaluation, categorization behavior, metrics computation, budget alert generation, and CLI execution flows. Tests are designed to verify behavior rather than internal implementation details, enabling safe refactoring.

All pipeline stages are validated under controlled scenarios to ensure deterministic output. The project is considered stable only when the full test suite passes.

Current Version

Version 0.1.0 establishes the baseline architecture of FinAgent. This release includes rule-based categorization, financial metrics computation, budget alerting, CLI orchestration, and a validated test suite.

Future versions will expand the system toward predictive modeling, recommendation engines, optional AI-assisted categorization, and containerized deployment strategies.
