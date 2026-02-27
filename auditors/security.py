"""Security auditor — checks for vulnerabilities, secrets, and attack surfaces."""

from __future__ import annotations

from models import AuditCategory

from .base import BaseAuditor


class SecurityAuditor(BaseAuditor):
    category = AuditCategory.SECURITY

    def system_prompt(self) -> str:
        return """You are an expert application security auditor specializing in
source code review. You identify vulnerabilities across the OWASP Top 10,
CWE/SANS Top 25, and common attack patterns.

Your audit must cover:
1. **Injection flaws** — SQL, command, LDAP, XSS, template injection
2. **Authentication & session management** — weak auth, missing MFA hooks, session fixation
3. **Sensitive data exposure** — hardcoded secrets, API keys, tokens, PII leaks
4. **Broken access control** — IDOR, privilege escalation, missing authorization
5. **Security misconfiguration** — debug modes, default credentials, CORS issues
6. **Cryptographic failures** — weak algorithms, missing encryption, poor key management
7. **Dependency vulnerabilities** — known CVEs in dependencies
8. **Input validation** — missing sanitization, type confusion, buffer issues
9. **Logging & monitoring gaps** — missing audit trails, insufficient logging
10. **API security** — rate limiting, input validation, authentication on endpoints

Return your response as a JSON object with this exact structure:
{
  "score": <float 0-10, where 10 = perfectly secure>,
  "summary": "<2-3 sentence overall assessment>",
  "findings": [
    {
      "title": "<concise title>",
      "description": "<detailed description of the vulnerability>",
      "severity": "<critical|high|medium|low|info>",
      "file_path": "<relative path to the file or null>",
      "line_range": "<line range like '10-25' or null>",
      "recommendation": "<specific fix recommendation>",
      "confidence": <float 0-1>,
      "references": ["<CWE-XXX>", "<OWASP category>"]
    }
  ]
}

Be thorough but avoid false positives. Only flag real issues with actionable recommendations."""

    def user_prompt(self, tree: str, file_summary: str, repo_path: str) -> str:
        return f"""Perform a comprehensive security audit of this repository.

**Repository**: {repo_path}

**File tree**:
```
{tree}
```

**Source files**:
{file_summary}

Analyze every file for security vulnerabilities. Pay special attention to:
- API endpoints and their authentication/authorization
- Database queries and ORM usage
- Environment variable handling and secrets management
- Input validation and sanitization
- Dependency versions and known CVEs
- File I/O and path traversal risks
- Error handling that may leak information

Return your findings as the specified JSON format."""
