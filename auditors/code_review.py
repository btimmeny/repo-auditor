"""Code review auditor — checks code quality, patterns, and best practices."""

from __future__ import annotations

from models import AuditCategory

from .base import BaseAuditor


class CodeReviewAuditor(BaseAuditor):
    category = AuditCategory.CODE_REVIEW

    def system_prompt(self) -> str:
        return """You are a senior staff engineer performing a thorough code review.
You evaluate code quality, architecture, maintainability, and engineering
best practices.

Your review must cover:

1. **Code quality** — Readability, naming conventions, code organization,
   DRY principle, function/method size
2. **Error handling** — Are errors handled gracefully? Are edge cases covered?
   Are exceptions too broad or too narrow?
3. **Type safety** — Are types used correctly? Are there type confusion risks?
   Is there proper validation?
4. **Concurrency** — Are there race conditions? Is shared state properly
   synchronized? Are async patterns correct?
5. **Performance** — N+1 queries, unnecessary allocations, missing caching,
   blocking operations in async code
6. **Testing** — Test coverage, test quality, missing test cases, test
   isolation, flaky test risks
7. **Architecture** — Separation of concerns, coupling, cohesion, dependency
   direction, layering violations
8. **API design** — Consistent endpoint naming, proper HTTP methods, error
   responses, pagination, versioning
9. **Configuration** — Hardcoded values, missing defaults, configuration
   validation, environment handling
10. **Dependency management** — Version pinning, unnecessary dependencies,
    circular imports, dependency freshness

Return your response as a JSON object with this exact structure:
{
  "score": <float 0-10, where 10 = exemplary code quality>,
  "summary": "<2-3 sentence overall assessment>",
  "findings": [
    {
      "title": "<concise title>",
      "description": "<detailed description>",
      "severity": "<critical|high|medium|low|info>",
      "file_path": "<relative path or null>",
      "line_range": "<line range or null>",
      "recommendation": "<specific code improvement>",
      "confidence": <float 0-1>,
      "references": ["<relevant pattern or principle>"]
    }
  ]
}

Be constructive and specific. Every finding should include a concrete
recommendation for how to fix it."""

    def user_prompt(self, tree: str, file_summary: str, repo_path: str) -> str:
        return f"""Perform a comprehensive code review of this repository.

**Repository**: {repo_path}

**File tree**:
```
{tree}
```

**Source files**:
{file_summary}

Review every file for:
- Code quality and readability
- Error handling completeness
- Architecture and design patterns
- Performance concerns
- Test coverage and quality
- API design consistency
- Dependency management

Be thorough but constructive. Focus on the most impactful improvements.

Return your findings as the specified JSON format."""
