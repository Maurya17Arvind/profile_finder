MASTER DEVELOPMENT PROMPT
PROFILEFINDER AI — SOCIAL PROFILE DISCOVERY SAAS
1. PROJECT OVERVIEW

Build a complete, modern, production-oriented SaaS web application named "ProfileFinder AI".

The platform will allow individuals to discover and organize their own publicly available social media accounts using an automated, consent-based AI research agent.

Users can:

Register and log in.
Verify their email address.
Upload an optional photograph.
Provide explicit consent and authorization.
Enter their name, usernames, and personal website.
Connect social media accounts using official OAuth integrations.
Select supported social media platforms.
Start an automated AI discovery process.
View discovered public social media profiles.
Review the evidence supporting each profile.
Confirm or reject possible matches.
Generate downloadable PDF reports.
Manage subscriptions and discovery history.

IMPORTANT PRIVACY RESTRICTION:

Do not implement facial recognition, face embeddings, reverse face search, biometric identification, or identification of individuals through their photographs.

Photographs must only be used for optional visual analysis and upload validation, never as an identity-search key.

Discovery must rely on identifiers voluntarily provided by the account owner, authorized OAuth connections, platform-approved APIs, and permitted public cross-links.

Never assume that two accounts belong to the same person simply because their names or photographs look similar.

The product must be designed for users searching for themselves or individuals who have explicitly authorized the process.

2. TECHNOLOGY STACK
Frontend

Use Angular as the exclusive frontend framework.

Required technologies:

Angular latest stable release.
TypeScript.
Angular Standalone Components.
Angular Signals.
Angular Router.
Angular Reactive Forms.
Angular HttpClient.
Angular Material.
Tailwind CSS.
RxJS.
Lucide Angular icons.

Do not use React, Next.js, or Vue.js.

Backend
Python.
FastAPI.
SQLAlchemy.
Pydantic.
Alembic database migrations.
Celery.
AI
OpenAI API.
AI agent orchestration.
Structured outputs.
Evidence evaluation.
AI-assisted report generation.
Database
PostgreSQL.
PostgreSQL Row-Level Security.
UUID primary keys.
JSONB for flexible metadata.
Background Processing
Redis.
Celery workers.
Retry handling.
Background job tracking.
Storage
AWS S3.
Encrypted temporary uploads.
Secure PDF report storage.
Automatic retention and deletion.
Authentication
Secure email/password authentication.
Email verification.
OAuth 2.0.
Optional multi-factor authentication.
Secure session management.
Deployment
Docker.
Docker Compose.
AWS.
CI/CD pipeline.
Environment-based configuration.
3. APPLICATION ARCHITECTURE

Create a modular architecture.

ANGULAR FRONTEND | | FASTAPI BACKEND | | AI AGENT ORCHESTRATOR | | DISCOVERY ENGINE | | PLATFORM ADAPTERS | | POSTGRESQL + REDIS + AWS S3

The application must separate frontend, backend, AI orchestration, platform integrations, and background workers.

All communication between Angular and FastAPI must use REST APIs.

4. ANGULAR FRONTEND ARCHITECTURE

Build the frontend using Angular standalone components.

Use lazy-loaded feature routes.

Recommended folder structure:

frontend/ src/ app/

  core/
    auth/
    guards/
    interceptors/
    services/
    models/

  shared/
    components/
    directives/
    pipes/

  features/
    landing/
    authentication/
    dashboard/
    discovery/
    profiles/
    reports/
    integrations/
    subscriptions/
    settings/
    admin/

  layout/
    main-layout/
    auth-layout/
    sidebar/
    navbar/

  app.component.ts
  app.config.ts
  app.routes.ts

assets/
environments/
styles/

Angular Development Requirements
Use standalone components.
Use lazy-loaded feature modules or routes.
Use Angular Signals for shared reactive state.
Use Reactive Forms for complex forms.
Use HttpClient for API communication.
Create reusable UI components.
Implement HTTP interceptors.
Implement authentication guards.
Use environment configuration.
Implement responsive layouts.
Use TypeScript interfaces for API responses.
Follow Angular security best practices.
Implement error handling and loading states.
Use accessible UI components.
Avoid unnecessary dependencies.

Use Angular Material for forms, dialogs, menus, tables, and navigation.

Use Tailwind CSS for layout and custom styling.

5. UI AND UX DESIGN

Create a premium commercial SaaS interface.

Design style:

Clean modern SaaS dashboard.
White and light-grey backgrounds.
Blue and indigo accents.
Rounded cards.
Subtle shadows.
Professional typography.
Responsive navigation.
Mobile-friendly design.
Accessible forms.
Modern icons.
Smooth transitions.
Required pages
A. Landing Page

Include:

Product hero section.
Product introduction.
How it works.
Features.
Supported platforms.
Pricing.
FAQs.
Registration and login buttons.
Footer with legal links.
B. Registration Page

Fields:

Full name.
Email.
Password.
Confirm password.
Terms acceptance.

Include email verification.

C. Login Page

Features:

Email and password.
Forgot password.
Session management.
Optional MFA.
D. User Dashboard

Display:

Total discovery jobs.
Discovered profile links.
Verified accounts.
Pending confirmations.
Recent activity.
Subscription plan.
Usage statistics.
E. New Discovery Page

Fields:

Person's name.
Known usernames.
Personal website.
Optional photograph.
Platform selection.
Consent confirmation.
Authorized account connections.

The photograph must not be used for facial recognition or identity matching.

F. Discovery Progress Page

Display:

Discovery job ID.
Current status.
Platforms processed.
Completed integrations.
Failed integrations.
Results collected.
Job events.

Use polling or server-sent events for progress updates.

G. Discovery Results Page

Display:

Platform.
Username.
Public profile URL.
Display name where permitted.
Source information.
Evidence.
Ownership status.
User confirmation status.

Actions:

Open profile.
Confirm ownership.
Reject incorrect result.
Download report.
H. Reports Page

Include:

Report history.
Report preview.
PDF download.
Search history.
Delete report.
I. Settings Page

Include:

Personal information.
Connected accounts.
Security.
Privacy preferences.
Consent management.
Data deletion.
Subscription management.
J. Admin Dashboard

Include:

Total registered users.
Active subscriptions.
Discovery jobs.
API usage.
Integration status.
Job failures.
Revenue metrics.
Abuse reports.
Audit logs.

Administrators must not receive unrestricted access to private user information.

6. AI AGENT ARCHITECTURE

Create one central AI orchestrator with six specialized logical agents.

Agent 1: Consent Agent

Responsibilities:

Validate consent.
Verify authorization.
Check discovery scope.
Verify consent expiration and revocation.
Stop jobs when consent is withdrawn.
Record consent audit events.
Agent 2: Discovery Agent

Responsibilities:

Process voluntarily supplied identifiers.
Search authorized public information.
Use approved search providers.
Discover publicly linked social accounts.
Collect source URLs.
Normalize profile information.
Agent 3: Platform Integration Agent

Responsibilities:

Manage platform adapters.
Handle OAuth connections.
Communicate with official APIs.
Respect platform permissions.
Enforce API rate limits.
Handle API failures.
Agent 4: Cross-Link Agent

Responsibilities:

Find links between authorized accounts.
Analyze permitted website links.
Identify reciprocal account links.
Remove duplicate URLs.
Build an evidence relationship graph.
Agent 5: Verification Agent

Responsibilities:

Evaluate ownership evidence.
Verify OAuth-connected accounts.
Classify cross-linked accounts.
Flag uncertain matches.
Request user confirmation when required.

Never use facial appearance as ownership evidence.

Agent 6: Report Agent

Responsibilities:

Organize discovered profiles.
Generate discovery summaries.
Include source URLs.
Include evidence categories.
Generate PDF reports.
Notify users when reports are ready.
7. SOCIAL MEDIA PLATFORM INTEGRATIONS

Create modular adapters for:

Instagram.
Facebook.
LinkedIn.
TikTok.
YouTube.
X / Twitter.
Reddit.
Pinterest.
Threads.

Use official developer APIs and approved permissions.

Developer documentation:

Meta: https://developers.facebook.com/docs/

LinkedIn: https://learn.microsoft.com/en-us/linkedin/

TikTok: https://developers.tiktok.com/

YouTube: https://developers.google.com/youtube/v3

X: https://developer.x.com/en/docs

Reddit: https://www.reddit.com/dev/api/

Pinterest: https://developers.pinterest.com/

Threads: https://developers.facebook.com/docs/threads/

IMPORTANT:

Not all platforms provide public account discovery APIs.

Some platforms require application approval, special permissions, or business accounts.

Do not bypass these restrictions.

If an integration is unavailable, display its status accurately.

Never fabricate discovery results.

Build the adapter architecture so additional platforms can be added without modifying the central orchestrator.

8. DATABASE DESIGN

Use PostgreSQL.

Create SQLAlchemy models and Alembic migrations for:

users
consent_records
discovery_jobs
connected_accounts
discovered_profiles
profile_evidence
audit_logs
reports
subscriptions
platform_integrations
job_events
deletion_requests

Database requirements:

UUID primary keys.
Foreign key relationships.
Appropriate indexes.
Tenant-level isolation.
PostgreSQL Row-Level Security.
Encrypted OAuth tokens.
Immutable consent audit history.
Automatic data retention.
Secure deletion workflows.

Never store passwords in plaintext.

Do not permanently store uploaded photographs.

Use managed encryption keys for sensitive credentials.

9. BACKEND API DESIGN

Implement these REST endpoints.

Authentication:

POST /api/v1/auth/register POST /api/v1/auth/login POST /api/v1/auth/logout POST /api/v1/auth/verify-email POST /api/v1/auth/forgot-password

Consent:

POST /api/v1/consent GET /api/v1/consent POST /api/v1/privacy/revoke

Uploads:

POST /api/v1/uploads DELETE /api/v1/uploads/{id}

Discovery:

POST /api/v1/discovery GET /api/v1/discovery GET /api/v1/discovery/{id} DELETE /api/v1/discovery/{id}

Profiles:

GET /api/v1/profiles/{job_id} POST /api/v1/profiles/{id}/confirm POST /api/v1/profiles/{id}/reject

OAuth:

POST /api/v1/oauth/{platform}/connect GET /api/v1/oauth/{platform}/callback DELETE /api/v1/oauth/{platform}/disconnect

Reports:

GET /api/v1/reports/{job_id} GET /api/v1/reports/{job_id}/download

Subscriptions:

GET /api/v1/subscriptions POST /api/v1/subscriptions/checkout POST /api/v1/subscriptions/webhook

Admin:

GET /api/v1/admin/users GET /api/v1/admin/jobs GET /api/v1/admin/analytics

All endpoints must enforce authentication, authorization, tenant isolation, and input validation.

10. AUTOMATED DISCOVERY WORKFLOW

Implement the following workflow:

STEP 1: User registers and verifies email.

STEP 2: User completes consent and authorization.

STEP 3: User enters voluntarily provided identifiers.

STEP 4: User optionally connects authorized social media accounts.

STEP 5: User selects supported platforms.

STEP 6: Backend validates consent and creates a discovery job.

STEP 7: Redis queues the job.

STEP 8: Celery workers execute approved platform integrations.

STEP 9: Collect permitted account links and public information.

STEP 10: Cross-Link Agent analyzes account relationships.

STEP 11: Verification Agent evaluates evidence.

STEP 12: Save results in PostgreSQL.

STEP 13: Report Agent generates a PDF.

STEP 14: Notify the user.

STEP 15: Allow user confirmation, rejection, or deletion.

If consent is revoked, cancel outstanding tasks and initiate deletion according to the retention policy.

11. OWNERSHIP EVIDENCE CLASSIFICATION

Use the following categories:

VERIFIED: The user successfully connected the account through authorized OAuth.

STRONG CROSS-LINK: A verified account or personal website directly links to the discovered account.

USER CONFIRMED: The user explicitly reviewed and approved ownership.

UNCONFIRMED: Available evidence is insufficient.

UNAVAILABLE: The platform does not provide the required approved access.

Do not use a numerical identity confidence score based on photographs or name similarity.

12. BACKGROUND PROCESSING

Use Redis and Celery.

Create background tasks for:

Discovery processing.
Platform API calls.
Cross-link analysis.
Evidence evaluation.
PDF generation.
Email notifications.
Consent revocation.
Data deletion.

Implement:

Automatic retries.
Exponential backoff.
Job timeouts.
Idempotency.
Failure tracking.
Task cancellation.
Job status monitoring.
13. SUBSCRIPTION MANAGEMENT

Implement a freemium subscription model.

FREE:

Limited discovery jobs.
Basic discovery reports.
Limited account connections.

PRO:

Increased discovery limits.
Expanded integrations.
PDF reports.
Discovery history.

BUSINESS:

Multiple authorized users.
Team dashboard.
Higher usage limits.
Business reporting.
API access where permitted.

Requirements:

Configurable pricing.
INR and USD support.
Payment provider integration.
Subscription management.
Usage tracking.
Payment webhooks.
Invoice history.

Do not hardcode payment credentials or prices.

14. ADMINISTRATION

Create a secure admin dashboard.

Features:

User management.
Subscription management.
Discovery job monitoring.
Platform integration monitoring.
API usage analytics.
Failed job tracking.
Revenue dashboard.
Abuse reporting.
Security audit logs.
Data deletion request management.

Implement role-based access control.

Log administrator actions.

Do not provide administrators unrestricted access to private account credentials or user photographs.

15. SECURITY AND PRIVACY

Implement:

HTTPS.
Secure password hashing.
Secure OAuth state validation.
CSRF protection where applicable.
XSS protection.
SQL injection prevention.
API rate limiting.
OAuth token encryption.
Managed secret storage.
Signed temporary upload URLs.
File validation.
Malware scanning.
Tenant isolation.
Audit logs.
Data retention policies.
Secure deletion.

Follow OWASP security recommendations.

Design the application for applicable privacy regulations, including India's Digital Personal Data Protection framework.

Users must be able to:

View their consent records.
Revoke authorization.
Disconnect accounts.
Delete discovery jobs.
Request account deletion.
Request deletion of their personal data.
16. PROJECT FOLDER STRUCTURE

Create:

profilefinder-ai/

frontend/ Angular application

backend/ app/ api/ agents/ integrations/ services/ models/ schemas/ workers/ security/ migrations/ tests/

infrastructure/ docker/ deployment/ monitoring/

docs/ architecture/ api/ privacy/ deployment/

docker-compose.yml README.md .env.example

Keep frontend and backend separate.

17. TESTING REQUIREMENTS

Create automated tests for:

Authentication.
Authorization.
Consent validation.
Consent revocation.
Tenant isolation.
Database operations.
OAuth callbacks.
Platform adapters.
Background tasks.
Discovery workflow.
Evidence classification.
PDF reports.
Subscription webhooks.
Data deletion.

Test unauthorized access.

Test expired consent.

Test revoked consent.

Test failed platform integrations.

Test duplicate results.

Test API rate limits.

Test that one user cannot retrieve another user's discovery results.

18. DEVELOPMENT ROADMAP

PHASE 1 — FOUNDATION

Angular project setup.
FastAPI setup.
PostgreSQL.
Authentication.
Consent management.
Dashboard UI.

PHASE 2 — AI ENGINE

Agent orchestrator.
Discovery workflow.
Redis and Celery.
Platform adapter framework.

PHASE 3 — INTEGRATIONS

YouTube API.
Authorized LinkedIn integration, subject to approval.
OAuth framework.
Cross-link discovery.

PHASE 4 — VERIFICATION

Evidence engine.
Profile verification.
User confirmation.
Duplicate removal.

PHASE 5 — REPORTING

Results dashboard.
PDF reports.
Email notifications.
Discovery history.

PHASE 6 — SAAS FEATURES

Subscription system.
Billing.
Admin dashboard.
Usage tracking.

PHASE 7 — PRODUCTION

Security testing.
Performance testing.
Docker deployment.
CI/CD.
Monitoring.
Production launch.

Third-party platform approvals may extend the implementation schedule.

19. CODING INSTRUCTIONS

This must be a real working software project, not just a frontend prototype.

Follow these instructions:

Generate actual working code.
Use Angular exclusively for the frontend.
Use Python FastAPI for the backend.
Create database migrations.
Implement real authentication.
Implement actual API communication.
Create reusable Angular components.
Create modular backend services.
Use environment variables.
Provide a complete .env.example.
Create Docker Compose configuration.
Add automated tests.
Include API documentation.
Implement real error handling.
Never fabricate API results.
Clearly display unavailable integrations.
Never bypass platform API restrictions.
Never implement facial recognition.
Implement working consent revocation and deletion.
Do not leave critical functions as decorative buttons.

When a third-party API requires approval, build the adapter interface and show its actual integration status. Do not claim an integration is working until it has been tested with approved credentials.

20. FINAL DELIVERABLES

Deliver:

Complete Angular frontend.
Complete FastAPI backend.
PostgreSQL schema.
Alembic migrations.
AI agent orchestration.
Platform adapter framework.
OAuth integration framework.
Consent management.
Discovery job processing.
Profile results dashboard.
PDF report generator.
Subscription system.
Admin dashboard.
Docker configuration.
Automated tests.
Environment configuration template.
Installation documentation.
API documentation.
Deployment documentation.
Privacy and security documentation.
FINAL EXECUTION INSTRUCTION

Start by creating the complete project structure and technical architecture.

Then develop the application phase by phase.

Do not generate the entire project as one untested code dump.

After each development phase:

Run the application.
Run automated tests.
Fix compilation errors.
Verify API communication.
Verify database migrations.
Test the actual functionality.
Update the documentation.

Maintain a DEVELOPMENT_STATUS.md file that records completed work, pending work, known issues, and required external API approvals.

Do not claim features are completed unless they have been implemented and tested.

The final goal is a secure, responsive, production-oriented Angular + FastAPI SaaS application called ProfileFinder AI.

Begin with PHASE 1 immediately.