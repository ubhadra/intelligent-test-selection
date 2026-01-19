from __future__ import annotations

import time
import uuid


class FakeBankBackend:
    """
    In-memory backend to simulate Banking services.
    This is only for client demo (no real API calls).
    """

    def __init__(self):
        self.tokens = {}
        self.customers = {}
        self.payments = {}
        self.ledger = []
        self.audit = []
        self.notifications = []

    # ---------------- Shared ----------------
    def generate_token(self, user: str) -> str:
        token = f"tok_{uuid.uuid4().hex[:10]}"
        self.tokens[token] = {"user": user, "ts": time.time()}
        self.audit.append(f"Token generated for {user}")
        return token

    def sync_customer_profile(self, token: str, customer_id: str) -> dict:
        self._require_token(token)
        if customer_id not in self.customers:
            self.customers[customer_id] = {"id": customer_id, "profile_version": 1}
        else:
            self.customers[customer_id]["profile_version"] += 1
        self.audit.append(f"Customer profile synced: {customer_id}")
        return self.customers[customer_id]

    def fraud_rules_evaluation(self, token: str, amount: float) -> str:
        self._require_token(token)
        # simple fraud demo logic
        verdict = "PASS" if amount <= 5000 else "REVIEW"
        self.audit.append(f"Fraud rules evaluated: {verdict} for amount={amount}")
        return verdict

    def send_notification(self, token: str, message: str) -> bool:
        self._require_token(token)
        self.notifications.append({"msg": message, "ts": time.time()})
        self.audit.append(f"Notification sent: {message}")
        return True

    def write_audit(self, token: str, action: str) -> bool:
        self._require_token(token)
        self.audit.append(action)
        return True

    # ---------------- Payments ----------------
    def create_payment(self, token: str, customer_id: str, amount: float) -> str:
        self._require_token(token)
        pid = f"pay_{uuid.uuid4().hex[:8]}"
        self.payments[pid] = {
            "id": pid,
            "customer_id": customer_id,
            "amount": amount,
            "status": "CREATED",
            "approved": False,
        }
        self.audit.append(f"Payment created: {pid}")
        return pid

    def approve_payment(self, token: str, payment_id: str) -> bool:
        self._require_token(token)
        self._require_payment(payment_id)
        self.payments[payment_id]["approved"] = True
        self.payments[payment_id]["status"] = "APPROVED"
        self.audit.append(f"Payment approved: {payment_id}")
        return True

    def update_payment_status(self, token: str, payment_id: str, status: str) -> bool:
        self._require_token(token)
        self._require_payment(payment_id)
        self.payments[payment_id]["status"] = status
        self.audit.append(f"Payment status updated: {payment_id} -> {status}")
        return True

    def reconcile_payment(self, token: str, payment_id: str) -> bool:
        self._require_token(token)
        self._require_payment(payment_id)
        # reconciliation requires approved or completed state
        if self.payments[payment_id]["status"] not in {"APPROVED", "COMPLETED"}:
            return False
        self.audit.append(f"Payment reconciled: {payment_id}")
        return True

    def process_chargeback(self, token: str, payment_id: str) -> bool:
        self._require_token(token)
        self._require_payment(payment_id)
        self.payments[payment_id]["status"] = "CHARGEBACK"
        self.audit.append(f"Chargeback processed: {payment_id}")
        return True

    # ---------------- Ledger ----------------
    def ledger_posting(self, token: str, payment_id: str) -> bool:
        self._require_token(token)
        self._require_payment(payment_id)
        self.ledger.append({"payment_id": payment_id, "ts": time.time()})
        self.audit.append(f"Ledger posted for payment: {payment_id}")
        return True

    def ledger_balance_check(self, token: str) -> int:
        self._require_token(token)
        # demo balance = count of ledger postings
        return len(self.ledger)

    def eod_batch_settlement(self, token: str) -> bool:
        self._require_token(token)
        self.audit.append("EOD batch settlement executed")
        return True

    def gl_export(self, token: str) -> bool:
        self._require_token(token)
        self.audit.append("GL export generated")
        return True

    def reference_data_sync(self, token: str) -> bool:
        self._require_token(token)
        self.audit.append("Reference data synced")
        return True

    # ---------------- Helpers ----------------
    def _require_token(self, token: str):
        if token not in self.tokens:
            raise ValueError("Invalid token")

    def _require_payment(self, payment_id: str):
        if payment_id not in self.payments:
            raise ValueError("Payment not found")
