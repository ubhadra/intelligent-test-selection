import pytest
from src.core.fake_bank_backend import FakeBankBackend


@pytest.fixture()
def backend():
    return FakeBankBackend()


@pytest.fixture()
def token(backend):
    return backend.generate_token("demo_user")


# ---------------- Shared Services (5) ----------------

@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.shared
def test_TC01_Shared_AuthTokenGeneration(backend):
    tok = backend.generate_token("upahar")
    assert tok.startswith("tok_")

@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.shared
def test_TC02_Shared_CustomerProfileSync(backend, token):
    profile = backend.sync_customer_profile(token, "CUST_001")
    assert profile["id"] == "CUST_001"
    assert profile["profile_version"] >= 1

@pytest.mark.full_regression
@pytest.mark.shared
def test_TC03_Shared_FraudRulesEvaluation(backend, token):
    verdict1 = backend.fraud_rules_evaluation(token, 1000)
    verdict2 = backend.fraud_rules_evaluation(token, 8000)
    assert verdict1 == "PASS"
    assert verdict2 == "REVIEW"

@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.shared
def test_TC04_Shared_NotificationDispatch(backend, token):
    ok = backend.send_notification(token, "Payment Created")
    assert ok is True
    assert len(backend.notifications) >= 1

@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.shared
def test_TC05_Shared_AuditTrailWrite(backend, token):
    ok = backend.write_audit(token, "USER_LOGIN_AUDIT")
    assert ok is True
    assert "USER_LOGIN_AUDIT" in backend.audit


# ---------------- Payments Services (5) ----------------

@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.payments
# TC06 CHANGE: Payment initiation validation updated in this sprints
def test_TC06_Payments_CreatePaymentInitiation(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 75000)
    assert pid.startswith("pay_")
    assert backend.payments[pid]["status"] == "CREATED"

@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.payments
def test_TC07_Payments_PaymentApprovalWorkflow(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 2000)
    ok = backend.approve_payment(token, pid)
    assert ok is True
    assert backend.payments[pid]["status"] == "APPROVED"

@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.payments
def test_TC08_Payments_PaymentStatusUpdate(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 500)
    backend.approve_payment(token, pid)
    backend.update_payment_status(token, pid, "COMPLETED")
    assert backend.payments[pid]["status"] == "COMPLETED"

@pytest.mark.full_regression
@pytest.mark.payments
def test_TC09_Payments_PaymentReconciliation(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 1500)
    backend.approve_payment(token, pid)

    # interlink: ledger posting happens in Ledger
    backend.ledger_posting(token, pid)

    ok = backend.reconcile_payment(token, pid)
    assert ok is True

@pytest.mark.full_regression
@pytest.mark.payments
def test_TC10_Payments_ChargebackProcessing(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 9000)

    # interlink: fraud review affects chargeback flows
    verdict = backend.fraud_rules_evaluation(token, 9000)
    assert verdict == "REVIEW"

    backend.process_chargeback(token, pid)
    assert backend.payments[pid]["status"] == "CHARGEBACK"


# ---------------- Ledger Services (5) ----------------

@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.ledger
def test_TC11_Ledger_LedgerPosting(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 777)
    ok = backend.ledger_posting(token, pid)
    assert ok is True
    assert len(backend.ledger) == 1

@pytest.mark.full_regression
@pytest.mark.ledger
def test_TC12_Ledger_LedgerBalanceValidation(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid1 = backend.create_payment(token, "CUST_001", 100)
    pid2 = backend.create_payment(token, "CUST_001", 200)
    backend.ledger_posting(token, pid1)
    backend.ledger_posting(token, pid2)

    bal = backend.ledger_balance_check(token)
    assert bal == 2

@pytest.mark.full_regression
@pytest.mark.ledger
def test_TC13_Ledger_EndOfDayBatchSettlement(backend, token):
    backend.sync_customer_profile(token, "CUST_001")
    pid = backend.create_payment(token, "CUST_001", 300)
    backend.approve_payment(token, pid)
    backend.ledger_posting(token, pid)

    ok = backend.eod_batch_settlement(token)
    assert ok is True
    assert "EOD batch settlement executed" in backend.audit

@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.ledger
def test_TC14_Ledger_GLExportGeneration(backend, token):
    ok = backend.gl_export(token)
    assert ok is True
    assert "GL export generated" in backend.audit

@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.full_regression
@pytest.mark.ledger
def test_TC15_Ledger_ReferenceDataSync(backend, token):
    ok = backend.reference_data_sync(token)
    assert ok is True
    assert "Reference data synced" in backend.audit
