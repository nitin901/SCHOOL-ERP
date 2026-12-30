# Security & OWASP Controls

- **Authentication & Lockout**: Custom `User` model (`email` login), PBKDF2-SHA256 hashing, 10-char password policy, 5-attempt lockout for 15 minutes, optional RFC 6238 TOTP 2FA, `LoginHistory` & `AuditLog`.
- **RBAC & IDOR Protection**: Server-side role checks (`is_admin_role`, `HasRolePermission`, `RoleRequiredMixin`) and strict ownership checks on Student profiles, Fee invoices, Fee receipts, and Report cards.
- **Payment Security**: Razorpay orders created server-side; checkout verified via HMAC-SHA256 (`hmac.compare_digest`); webhook verified via `X-Razorpay-Signature`.
- **Cache & Headers**: `SecurityHeadersAndSessionMiddleware` enforces `Cache-Control: no-store, no-cache, must-revalidate, max-age=0, private` on `/erp/`, `/accounts/`, `/api/`, `/admin/`, plus `X-Frame-Options: DENY` and `X-Content-Type-Options: nosniff`.
- **File Uploads**: Extension allowlists (`ALLOWED_IMAGE_EXTENSIONS`, `ALLOWED_DOCUMENT_EXTENSIONS`) and size caps (5 MB images, 10 MB docs).
