# Backend research: evidence versus design
Record only permitted client facts, e.g. SDK references, known request methods/data models documented by the local sample, offline storage patterns, and UI state changes. Do not infer actual server database, private endpoints, internal implementation, production authorization, quotas or infrastructure without reliable evidence. Never include secrets, private URLs, tokens, IDs of real users, or unapproved network capture.
For the proposed original app, describe:
- Authentication: guest/account model, token lifecycle, account deletion and user consent.
- API: contract, required fields, response/error cases, idempotency, pagination/version, timeout and retry.
- NestJS module boundaries, MongoDB entities/index suggestions, Redis only when justified, subscriptions and quota, Firebase Remote Config/events, notification, file storage, offline sync.
- Classify each endpoint proposed unless verified in the authorized sample. Specify role ownership, acceptance criteria, cost/latency assumptions and open decisions.
No connection to competitor infrastructure is required for PRD.
