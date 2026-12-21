# AGENTS.md

## 1. Project Overview

commercePilot is an AI-powered e-commerce intelligence
platform focused on product trend tracking, market analysis,
and commercial decision support across multiple platforms.

The project is initially developed as a personal learning
and open-source project, with potential for future
commercialisation.

## 2. Initial Scope

- Initial platform: TikTok Shop.
- Initial markets: Philippines, Thailand, and Malaysia.
- Prioritise the V0.0.1 MVP before expanding functionality.
- Keep monthly operating costs within $20.

## 3. Technology Stack

- Backend: Python and FastAPI.
- Frontend: React and TypeScript.
- Database: SQLite initially, PostgreSQL in later versions.
- AI Agent Framework: LangGraph is under evaluation.
- Architecture: Modular Monolith.

## 4. Development Principles

- Follow incremental and milestone-based development.
- Keep the architecture simple and maintainable.
- Avoid premature optimisation and overengineering.
- Separate data collection, processing, storage,
  analytics, and presentation.
- Follow SOLID principles where appropriate.
- Do not introduce unnecessary dependencies.

## 5. Coding Standards

- Follow PEP 8 for Python code.
- Use meaningful variable, function, and class names.
- Use type hints where appropriate.
- Write clear docstrings for important functions and classes.
- Handle errors explicitly.
- Avoid duplicated code and hardcoded credentials.

## 6. Data Collection and Security

- Respect platform policies and data access restrictions.
- Prefer authorised APIs and permitted data sources.
- Use simulated data when real data is unavailable.
- Clearly distinguish simulated data from real data.
- Never fabricate product performance metrics.
- Store sensitive credentials in environment variables.
- Never commit API keys, passwords, or secrets.

## 7. Testing and Quality

- Write unit tests for core business logic.
- Validate data processing and analytical calculations.
- Test edge cases and error handling.
- Run relevant tests before considering a task complete.
- Clearly report failed or unexecuted tests.

## 8. AI Agent Behaviour

- Read the relevant project documentation before coding.
- Follow the current milestone and approved requirements.
- Explain significant technical decisions.
- Ask before making major architectural changes.
- Ask before introducing paid services.
- Do not invent dependencies, APIs, or data sources.
- Do not add functionality outside the approved scope.
- Do not commit or push changes without user authorisation.

## 9. Learning Objectives

The project owner is developing software engineering skills.

AI agents should:

- Explain important concepts when requested.
- Produce readable and understandable code.
- Encourage incremental implementation.
- Help the project owner understand technical decisions
  rather than simply generating a complete solution.
