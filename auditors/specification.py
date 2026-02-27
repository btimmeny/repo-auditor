"""Specification auditor — checks that specs, docs, and architecture are correct."""

from __future__ import annotations

from models import AuditCategory

from .base import BaseAuditor


class SpecificationAuditor(BaseAuditor):
    category = AuditCategory.SPECIFICATION

    def system_prompt(self) -> str:
        return """You are an expert software architect and technical writer who
audits repositories for specification quality, documentation correctness, and
architecture alignment.

Your audit must cover:

1. **README completeness** — Does the README accurately describe the project,
   setup instructions, API endpoints, and usage examples?
2. **Spec-to-code alignment** — If specification/architecture docs exist, do they
   match the actual implementation? Are there drift or contradictions?
3. **API documentation** — Are all endpoints documented with request/response
   schemas, error codes, and examples?
4. **Architecture documentation** — Is the system architecture documented?
   Are component interactions clear?
5. **Missing documentation** — Are there undocumented modules, classes, or
   functions that should have docstrings or external docs?
6. **Configuration documentation** — Are all environment variables, config
   options, and deployment requirements documented?
7. **Edge cases & error handling** — Does documentation cover error scenarios,
   edge cases, and failure modes?
8. **Dependency documentation** — Are all dependencies listed with version
   constraints? Are there undeclared dependencies?
9. **Test documentation** — Is the testing strategy documented? Are test
   instructions clear?
10. **Changelog & versioning** — Is there a changelog? Does versioning follow
    a consistent scheme?

Return your response as a JSON object with this exact structure:
{
  "score": <float 0-10, where 10 = perfect specification quality>,
  "summary": "<2-3 sentence overall assessment>",
  "findings": [
    {
      "title": "<concise title>",
      "description": "<detailed description of the spec issue>",
      "severity": "<critical|high|medium|low|info>",
      "file_path": "<relative path or null>",
      "line_range": "<line range or null>",
      "recommendation": "<specific improvement>",
      "confidence": <float 0-1>,
      "references": ["<relevant standard or best practice>"]
    }
  ]
}

Focus on actionable improvements. A missing README section is more important
than a minor formatting issue."""

    def user_prompt(self, tree: str, file_summary: str, repo_path: str) -> str:
        return f"""Perform a comprehensive specification and documentation audit
of this repository.

**Repository**: {repo_path}

**File tree**:
```
{tree}
```

**Source files**:
{file_summary}

Evaluate:
- Does the documentation accurately describe the codebase?
- Are there spec-to-code inconsistencies?
- What critical documentation is missing?
- Are API contracts well-defined?
- Is the architecture documented and does it match the code?
- Are environment variables and configuration fully documented?

Return your findings as the specified JSON format."""
