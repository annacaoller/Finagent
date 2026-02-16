FinAgent

FinAgent is a local-first personal and small business finance agent designed to transform raw transaction data into structured financial insight. It provides deterministic categorization, budget monitoring, analytics, and baseline forecasting through a clean command-line interface.

The project is intentionally structured around transparency and reproducibility. Every execution produces traceable artifacts, and all logic is deterministic by default. FinAgent is designed as a foundation for more advanced agentic finance systems while remaining stable, testable, and production-oriented.

Version 0.3.0

Version 0.3.0 introduces baseline expense forecasting. In addition to ingestion, categorization, metrics computation, and budget alerts, FinAgent can now estimate next-month expenses per category using a conservative historical mean approach. The forecasting logic is transparent, rule-based, and free of external dependencies.

Core Capabilities

FinAgent ingests CSV transaction statements, normalizes them into a structured internal format, applies rule-based categorization, computes financial metrics, evaluates budget adherence, and generates a deterministic forecast for the next month’s expenses.

The categorization engine prioritizes merchant-based rules, supports keyword matching, and allows regular expression rules defined through YAML configuration. The system is deterministic and confidence-scored.

The analytics pipeline computes totals, net balance, expenses by category, top categories, and top merchants. Budget alerts are generated when spending exceeds configured monthly thresholds.

The forecasting module computes monthly historical totals by category and estimates next-month expenses using the mean of the most recent months available, up to a maximum of three. This baseline model is intentionally simple and auditable.

Architecture

FinAgent follows a modular pipeline structure composed of ingestion, normalization, categorization, analysis, and forecasting stages. Each stage produces artifacts stored in a run directory, ensuring traceability and reproducibility.

The project structure follows a clean separation of concerns:

core contains domain models and rule engines.

pipelines contains normalization, categorization, analysis, and forecasting logic.

providers handles input sources.

cli exposes the application interface.

configs stores rule and budget configuration.

tests ensures behavioral correctness.

All domain objects are validated using Pydantic models. Business logic remains independent from the CLI layer.

Installation

FinAgent is designed to run locally inside a Python virtual environment.

Create and activate a virtual environment, then install in editable mode:

pip install -e .

Usage

A typical workflow consists of running ingestion and categorization, analyzing results, and optionally generating a forecast.

Run ingestion and categorization:

finagent run csv --csv path/to/statement.csv --mode personal


Analyze metrics and budgets:

finagent analyze --run-id <RUN_ID> --mode personal


Generate a forecast for the next month:

finagent forecast --run-id <RUN_ID> --mode personal


Each command produces structured artifacts inside the corresponding run directory.

Forecasting Model

The forecasting engine aggregates historical monthly expenses by category and computes the mean of the most recent months available, up to three months. The result is a deterministic projection of next-month expenses per category.

The model makes no probabilistic assumptions and does not depend on machine learning. Its purpose is to provide a transparent and conservative baseline forecast suitable for future extension.

Configuration

Rules and budgets are configured through YAML files located in the configs directory. Rule definitions support merchant maps, keyword rules, and regular expressions. Budget files define monthly limits per category.

All configuration is versioned and human-readable.

Testing

FinAgent includes automated tests covering categorization logic, metrics computation, alerts, CLI behavior, and forecasting. The test suite ensures deterministic behavior across versions.

Run tests with:

pytest -q

Versioning

FinAgent follows semantic versioning. Major features and behavioral changes are reflected in version tags.

Current release: v0.3.0