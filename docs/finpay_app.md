# FinPay customer application

The independent customer UI lives in finpay_frontend. Django APIs live in finpay_backend. All currency, recipients and accounts are fictional, but authentication, wallet changes, event persistence and restrictions are implemented in backend state.

The UI includes registration/login, home wallet, beneficiary creation, payments, transaction history, devices, security and profile. Presenter device/IP controls select reserved example network addresses. No payment provider is connected.

Payments currently reserve wallet funds into PENDING transactions. Settlement/cancellation workflow is not yet complete. New beneficiaries and payment attempts generate persisted security events. A background delivery command retries unavailable Sentinel ingestion.

Development ports: Sentinel UI 5175, FinPay UI 5176, Sentinel API 8000, Django 8001. Use PostgreSQL for the application; automated tests explicitly select in-memory SQLite. See docker-compose.finpay.yml for the connected stack.
