from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict


@dataclass(frozen=True)
class TestMeta:
    tc_id: str
    service: str
    functionality: str
    nodeid: str
    markers: List[str]  # smoke/regression/full_regression + shared/payments/ledger
    depends_on: List[str]  # list of tc_ids this TC depends on


TEST_FILE = "tests/services/test_bank_services.py"

# ✅ 15 Test Cases: 5 Shared, 5 Payments, 5 Ledger
TESTS: List[TestMeta] = [
    # ---------------- Shared Services (5) ----------------
    TestMeta(
        "TC01", "Shared", "AuthTokenGeneration",
        f"{TEST_FILE}::test_TC01_Shared_AuthTokenGeneration",
        ["smoke", "regression", "full_regression", "shared"],
        depends_on=[],
    ),
    TestMeta(
        "TC02", "Shared", "CustomerProfileSync",
        f"{TEST_FILE}::test_TC02_Shared_CustomerProfileSync",
        ["regression", "full_regression", "shared"],
        depends_on=["TC01"],
    ),
    TestMeta(
        "TC03", "Shared", "FraudRulesEvaluation",
        f"{TEST_FILE}::test_TC03_Shared_FraudRulesEvaluation",
        ["full_regression", "shared"],
        depends_on=["TC01", "TC02"],
    ),
    TestMeta(
        "TC04", "Shared", "NotificationDispatch",
        f"{TEST_FILE}::test_TC04_Shared_NotificationDispatch",
        ["smoke", "regression", "full_regression", "shared"],
        depends_on=["TC01"],
    ),
    TestMeta(
        "TC05", "Shared", "AuditTrailWrite",
        f"{TEST_FILE}::test_TC05_Shared_AuditTrailWrite",
        ["regression", "full_regression", "shared"],
        depends_on=["TC01", "TC02"],
    ),

    # ---------------- Payments Services (5) ----------------
    TestMeta(
        "TC06", "Payments", "CreatePaymentInitiation",
        f"{TEST_FILE}::test_TC06_Payments_CreatePaymentInitiation",
        ["smoke", "regression", "full_regression", "payments"],
        depends_on=["TC01", "TC02"],
    ),
    TestMeta(
        "TC07", "Payments", "PaymentApprovalWorkflow",
        f"{TEST_FILE}::test_TC07_Payments_PaymentApprovalWorkflow",
        ["regression", "full_regression", "payments"],
        depends_on=["TC06", "TC01"],
    ),
    TestMeta(
        "TC08", "Payments", "PaymentStatusUpdate",
        f"{TEST_FILE}::test_TC08_Payments_PaymentStatusUpdate",
        ["regression", "full_regression", "payments"],
        depends_on=["TC06", "TC07"],
    ),
    TestMeta(
        "TC09", "Payments", "PaymentReconciliation",
        f"{TEST_FILE}::test_TC09_Payments_PaymentReconciliation",
        ["full_regression", "payments"],
        depends_on=["TC06", "TC11"],  # linked to ledger
    ),
    TestMeta(
        "TC10", "Payments", "ChargebackProcessing",
        f"{TEST_FILE}::test_TC10_Payments_ChargebackProcessing",
        ["full_regression", "payments"],
        depends_on=["TC06", "TC03"],  # fraud rules impacts chargeback safety
    ),

    # ---------------- Ledger Services (5) ----------------
    TestMeta(
        "TC11", "Ledger", "LedgerPosting",
        f"{TEST_FILE}::test_TC11_Ledger_LedgerPosting",
        ["regression", "full_regression", "ledger"],
        depends_on=["TC06"],  # payment triggers ledger posting
    ),
    TestMeta(
        "TC12", "Ledger", "LedgerBalanceValidation",
        f"{TEST_FILE}::test_TC12_Ledger_LedgerBalanceValidation",
        ["full_regression", "ledger"],
        depends_on=["TC11"],
    ),
    TestMeta(
        "TC13", "Ledger", "EndOfDayBatchSettlement",
        f"{TEST_FILE}::test_TC13_Ledger_EndOfDayBatchSettlement",
        ["full_regression", "ledger"],
        depends_on=["TC09", "TC11"],
    ),
    TestMeta(
        "TC14", "Ledger", "GLExportGeneration",
        f"{TEST_FILE}::test_TC14_Ledger_GLExportGeneration",
        ["regression", "full_regression", "ledger"],
        depends_on=["TC11", "TC05"],
    ),
    TestMeta(
        "TC15", "Ledger", "ReferenceDataSync",
        f"{TEST_FILE}::test_TC15_Ledger_ReferenceDataSync",
        ["smoke", "regression", "full_regression", "ledger"],
        depends_on=["TC02"],
    ),
]


def test_catalog_dict() -> List[Dict]:
    """For dashboard display."""
    out = []
    for t in TESTS:
        out.append({
            "tc_id": t.tc_id,
            "service": t.service,
            "functionality": t.functionality,
            "nodeid": t.nodeid,
            "markers": t.markers,
            "depends_on": t.depends_on,
        })
    return out


def build_reverse_dependency_map() -> Dict[str, List[str]]:
    """Given depends_on edges, compute dependents for impact fanout."""
    dependents: Dict[str, List[str]] = {t.tc_id: [] for t in TESTS}
    for t in TESTS:
        for dep in t.depends_on:
            dependents.setdefault(dep, []).append(t.tc_id)
    return dependents


def tcid_to_nodeid(tc_id: str) -> str | None:
    for t in TESTS:
        if t.tc_id == tc_id:
            return t.nodeid
    return None


def tcid_to_name(tc_id: str) -> str:
    for t in TESTS:
        if t.tc_id == tc_id:
            return f"{t.tc_id}_{t.service}_{t.functionality}"
    return tc_id
