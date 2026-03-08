# Contributing to Legacy-to-Logic (L2L)

Thank you for your interest in contributing! L2L thrives on community input—whether it's code, documentation, bug reports, or ideas.

---

## How to Contribute

### Star the Project

If L2L is useful to you, **star the repo** to help others discover it:

**[→ Star on GitHub](https://github.com/cloudbadal007/legacy-to-logic)**

### Report Bugs

Found a bug? **Create an issue** so we can fix it:

**[→ Create a Bug Report](https://github.com/cloudbadal007/legacy-to-logic/issues/new?template=bug_report.md)**

### Ask Questions

Have a question? **Open a Discussion** or **create an issue**:

- **[Discussions (Q&A)](https://github.com/cloudbadal007/legacy-to-logic/discussions)** — Questions, ideas, show-and-tell
- **[Create a Question Issue](https://github.com/cloudbadal007/legacy-to-logic/issues/new?template=question.md)**

### Suggest Features

Have an idea? **Share it**:

**[→ Suggest a Feature](https://github.com/cloudbadal007/legacy-to-logic/issues/new?template=feature_request.md)**

### Submit Code

1. **Fork** the repository
2. **Create a branch**: `git checkout -b feature/your-feature-name`
3. **Make changes** following our [Code Standards](#code-standards)
4. **Run tests**: `pytest tests/ -v`
5. **Commit**: Use clear, descriptive messages
6. **Push** and open a **Pull Request**

**[→ Open a Pull Request](https://github.com/cloudbadal007/legacy-to-logic/compare)**

---

## Code Standards

- **Python 3.11+** with type hints
- **Black** formatting (100 char line length)
- **Ruff** for linting
- **Docstrings** in Google format
- **Tests** for new functionality

```bash
# Before submitting
black l2l/ tests/
ruff check l2l/ tests/
pytest tests/ -v
```

---

## Project Structure

```
l2l/
├── inspector/   # Schema parsing
├── mapper/      # Semantic inference (LLM)
├── ontology/    # OWL generation
├── mcp/         # MCP server builder
├── guard/       # OntoGuard policy engine
├── cli.py       # CLI entry point
└── models.py    # Pydantic models
```

See [PROJECT_PROMPT.md](PROJECT_PROMPT.md) for detailed specs.

---

## Getting Help

- **Documentation**: [README](README.md), [Architecture](docs/ARCHITECTURE.md)
- **Support**: [SUPPORT.md](SUPPORT.md)
- **Sponsor**: [SPONSOR.md](SPONSOR.md)

---

## Code of Conduct

We follow a [Code of Conduct](CODE_OF_CONDUCT.md). Be respectful and constructive—we're here to build tools that help people work with legacy data.
