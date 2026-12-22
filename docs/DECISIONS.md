# Decision Log

Record key architectural and compliance decisions (D1–D7 and later) here.

## Open Decisions (D1–D7)

- **D1 (OPEN)**: What is sold at GET CHECKOUT, at what price, through which gateway? *(Recommended default: One fixed "website + hosting" package priced in INR via Razorpay Payment Links.)*
- **D2 (OPEN)**: Which contact channels are allowed in MVP? *(Recommended default: Business-level addresses only; no personal emails, WhatsApp, or phone calls until counsel reviews.)*
- **D3 (OPEN)**: Is the demo site an unsolicited pitch? Who approves it before it is public? *(Recommended default: Public only at unique URL, stays `draft` until human marks `reviewed`.)*
- **D4 (OPEN)**: Who approves each outbound email? *(Recommended default: Human approval every time in MVP; auto-send disabled.)*
- **D5 (OPEN)**: Which business type is the first vertical? *(Recommended default: Pick one type to start, e.g., CA firms.)*
- **D6 (OPEN)**: Free-tier hosting terms. *(Note: Move to paid tier or confirm terms with Render/Vercel before the first client email goes out.)*
- **D7 (OPEN)**: Search API for competitor research. *(Pick a search API with a free tier that allows intended use before Phase P6.)*

## Settled Defaults

- **Raw capture retention**: Default 90 days (per DPDP Act 2023 / data minimisation guardrail).
