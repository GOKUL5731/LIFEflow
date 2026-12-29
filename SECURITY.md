# Security Policy

If you discover a security vulnerability, please disclose it privately by emailing the project maintainers or opening a private issue labeled SECURITY. Do NOT post sensitive exploit details in public issues.

Security baseline
- Passwords are hashed with bcrypt.
- Secrets and sensitive identifiers must not be logged.
- Upload handling computes hashes and stores immutable originals.
- File validation and MIME verification hooks are present.
- Consequential actions require explicit user confirmation.

Planned hardening
- Field-level encryption for sensitive database values.
- Encrypted file storage.
- Token rotation and refresh sessions.
- Rate limiting middleware.
- Secure deletion workflow.

Response expectations
- Maintainers aim to acknowledge reports within 3 business days and to publish a coordinated fix where appropriate.
