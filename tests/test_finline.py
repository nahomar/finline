from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from finline.api import create_app
from finline.backtest import auc, run
from finline.connectors import CsvLender, InMemoryLender, LenderConnector
from finline.consent import ConsentStore
from finline.identity import MockFayda, fin_key, valid_fin
from finline.models import Instalment, Loan
from finline.pilot import PilotLog, assign_arm
from finline.score import score
from finline.service import FinlineError, FinlineService
from finline.synth import demo_people

TODAY = date(2026, 11, 1)
FIN = "100000000001"


def loan(loan_id="L1", opened_days_ago=200, n=2, late=(0, 0), paid_upto=None, principal=2000.0, lender="lender-a"):
    opened = TODAY - timedelta(days=opened_days_ago)
    inst = []
    for k in range(1, n + 1):
        due = opened + timedelta(days=30 * k)
        is_paid = paid_upto is None or k <= paid_upto
        inst.append(Instalment(due, principal / n, due + timedelta(days=late[k - 1]) if is_paid else None))
    return Loan(loan_id, lender, principal, opened, tuple(inst))


# ---------------------------------------------------------------- score
def test_no_history_is_not_scored():
    r = score([], TODAY)
    assert not r.usable and r.score is None and "starter" in r.note


def test_too_little_history_is_not_scored():
    assert not score([loan(n=2)], TODAY).usable  # only two instalments due


def test_clean_history_scores_strong():
    loans = [loan(f"L{i}", 100 + 90 * i) for i in range(5)]
    r = score(loans, TODAY)
    assert r.usable and r.band == "strong" and r.score >= 75
    assert len(r.reasons) <= 3


def test_late_payer_scores_below_clean_payer():
    clean = score([loan(f"L{i}", 100 + 90 * i) for i in range(3)], TODAY)
    late = score([loan(f"L{i}", 100 + 90 * i, late=(25, 50)) for i in range(3)], TODAY)
    assert late.score < clean.score
    assert any(x.code == "LONGEST_DELAY" and x.points < 0 for x in late.reasons)


def test_overdue_and_many_open_loans_score_weak():
    loans = [loan("L0", 400)] + [loan(f"O{i}", 120, n=3, late=(0, 0, 0), paid_upto=1) for i in range(3)]
    r = score(loans, TODAY)
    assert r.band == "weak"
    assert r.facts["loans_open_now"] == 3 and r.facts["worst_current_overdue_days"] > 30


def test_score_stays_between_0_and_100():
    awful = [loan(f"O{i}", 300, n=4, late=(0, 0, 0, 0), paid_upto=0) for i in range(6)]
    assert 0 <= score(awful, TODAY).score <= 100
    superb = [loan(f"L{i}", 60 + 40 * i) for i in range(15)]
    assert 0 <= score(superb, TODAY).score <= 100


def test_payment_after_the_as_of_date_is_not_counted_as_paid():
    l = loan("L1", 100, n=2, late=(0, 0))
    early = l.instalments[0].due + timedelta(days=1)
    assert not l.is_closed(early)


# ---------------------------------------------------------------- identity and consent
def test_fin_key_hides_the_number_and_is_stable():
    assert fin_key(FIN, "s") == fin_key(FIN, "s") != fin_key(FIN, "t")
    assert FIN not in fin_key(FIN, "s")
    assert valid_fin(FIN) and not valid_fin("123") and not valid_fin("12345678901a")


def test_otp_is_single_use_and_limits_attempts():
    f = MockFayda()
    txn = f.request_otp(FIN)
    code = f.peek_code(txn)
    assert f.verify_otp(FIN, txn, code)
    assert not f.verify_otp(FIN, txn, code)  # already used
    txn = f.request_otp(FIN)
    for _ in range(3):
        assert not f.verify_otp(FIN, txn, "000000" if f.peek_code(txn) != "000000" else "111111")
    assert not f.verify_otp(FIN, txn, f.peek_code(txn) or "x")  # locked out


def test_audit_chain_detects_tampering():
    store = ConsentStore()
    for i in range(4):
        store.log("event", fin_key="k", detail={"i": i})
    assert store.verify_audit_chain()
    store.db.execute("UPDATE audit SET detail = '{\"i\": 99}' WHERE seq = 2")
    assert not store.verify_audit_chain()


def test_consent_needs_purpose_and_sensible_length():
    store = ConsentStore()
    with pytest.raises(ValueError):
        store.start("k", "lender-b", " ", "txn", 7)
    with pytest.raises(ValueError):
        store.start("k", "lender-b", "loan", "txn", 365)


# ---------------------------------------------------------------- service rules
@pytest.fixture
def svc():
    identity = MockFayda()
    s = FinlineService(ConsentStore(), identity, "secret")
    s.register_lender(InMemoryLender("lender-a", "A", {FIN: [loan(f"L{i}", 100 + 90 * i) for i in range(4)]}))
    s.register_lender(InMemoryLender("lender-b", "B"))
    return s, identity


def give_consent(s, identity, lender="lender-b"):
    c = s.request_consent(FIN, lender, "Loan application", 7)
    return s.confirm_consent(c.id, FIN, identity.peek_code(c.txn_id))


def test_check_works_with_consent(svc):
    s, identity = svc
    c = give_consent(s, identity)
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert out.result.usable and out.lenders_asked == 1 and out.lenders_answered == 1


def test_check_refused_without_consent(svc):
    s, _ = svc
    with pytest.raises(FinlineError) as e:
        s.check(FIN, "lender-b", "missing")
    assert e.value.code == "no_consent"


def test_check_refused_until_code_confirmed(svc):
    s, _ = svc
    c = s.request_consent(FIN, "lender-b", "Loan application", 7)
    with pytest.raises(FinlineError) as e:
        s.check(FIN, "lender-b", c.id)
    assert e.value.code == "consent_inactive"


def test_wrong_code_does_not_activate(svc):
    s, identity = svc
    c = s.request_consent(FIN, "lender-b", "Loan application", 7)
    wrong = "000000" if identity.peek_code(c.txn_id) != "000000" else "111111"
    with pytest.raises(FinlineError) as e:
        s.confirm_consent(c.id, FIN, wrong)
    assert e.value.code == "bad_code" and s.store.get(c.id).status == "pending"


def test_consent_is_for_one_lender_only(svc):
    s, identity = svc
    s.register_lender(InMemoryLender("lender-c", "C"))
    c = give_consent(s, identity, "lender-b")
    with pytest.raises(FinlineError):
        s.check(FIN, "lender-c", c.id)


def test_consent_is_for_one_person_only(svc):
    s, identity = svc
    c = give_consent(s, identity)
    with pytest.raises(FinlineError):
        s.check("100000000002", "lender-b", c.id)


def test_withdrawn_consent_stops_checks(svc):
    s, identity = svc
    c = give_consent(s, identity)
    s.withdraw_consent(c.id, FIN)
    with pytest.raises(FinlineError) as e:
        s.check(FIN, "lender-b", c.id)
    assert e.value.code == "consent_inactive"


def test_expired_consent_stops_checks(svc):
    s, identity = svc
    c = give_consent(s, identity)
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    s.store.db.execute("UPDATE consents SET expires_at = ? WHERE id = ?", (past, c.id))
    with pytest.raises(FinlineError) as e:
        s.check(FIN, "lender-b", c.id)
    assert e.value.code == "consent_inactive"


def test_only_lenders_that_answer_may_ask(svc):
    s, _ = svc
    with pytest.raises(FinlineError) as e:
        s.request_consent(FIN, "outsider", "Loan application", 7)
    assert e.value.code == "not_a_member"


def test_one_lender_down_does_not_block_the_rest(svc):
    s, identity = svc

    class Broken(LenderConnector):
        lender_id, name = "lender-x", "X"

        def fetch(self, fin):
            raise RuntimeError("down")

    s.register_lender(Broken())
    s.publish_directory("lender-x", [FIN])
    c = give_consent(s, identity)
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert out.result.usable and out.lenders_failed == ("lender-x",) and out.lenders_answered == 1


def test_no_loan_details_are_stored(svc):
    s, identity = svc
    c = give_consent(s, identity)
    s.check(FIN, "lender-b", c.id, as_of=TODAY)
    dump = "\n".join(s.store.db.iterdump())
    assert FIN not in dump          # the Fayda number is never stored
    assert "principal" not in dump  # nor any loan detail
    assert "L0" not in dump


def test_person_can_see_who_looked_and_dispute(svc):
    s, identity = svc
    c = give_consent(s, identity)
    s.check(FIN, "lender-b", c.id, as_of=TODAY)
    result, loans, history = s.my_record(FIN, as_of=TODAY)
    assert result.usable and len(loans) == 4
    assert any(h["event"] == "check" and h["lender_id"] == "lender-b" for h in history)
    dispute_id = s.dispute(FIN, "lender-a", "L0", "I paid this on time.")
    assert dispute_id and s.store.disputes_for_lender("lender-a")[0]["loan_id"] == "L0"


# ---------------------------------------------------------------- connectors
def test_csv_lender_reads_the_common_file(tmp_path):
    p = tmp_path / "lender.csv"
    p.write_text(
        "fin,loan_id,principal,opened,due,amount,paid\n"
        f"{FIN},X1,3000,2026-05-01,2026-05-31,1000,2026-05-30\n"
        f"{FIN},X1,3000,2026-05-01,2026-06-30,1000,2026-07-20\n"
        f"{FIN},X1,3000,2026-05-01,2026-07-30,1000,\n"
    )
    c = CsvLender("lender-c", "C", p, file_date=date(2026, 10, 31))
    (l,) = c.fetch(FIN)
    assert len(l.instalments) == 3 and l.instalments[2].paid is None
    assert l.worst_delay(TODAY) > 90 and c.fresh_as_of() == date(2026, 10, 31)
    assert c.fetch("999999999999") == []


def test_csv_lender_rejects_a_bad_file(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("fin,loan_id,principal\n1,2,3\n")
    with pytest.raises(ValueError):
        CsvLender("lender-c", "C", p)
    p.write_text("fin,loan_id,principal,opened,due,amount,paid\n1,2,abc,2026-01-01,2026-02-01,10,\n")
    with pytest.raises(ValueError, match="line 2"):
        CsvLender("lender-c", "C", p)


def test_loan_round_trips_through_the_wire_format():
    l = loan("L9", 100, n=3, late=(0, 5, 0), paid_upto=2)
    assert Loan.from_dict(l.to_dict()) == l


# ---------------------------------------------------------------- pilot
def test_assignment_is_stable_and_roughly_even():
    arms = [assign_arm(f"person-{i}", "salt") for i in range(2000)]
    assert assign_arm("person-1", "salt") == arms[1]
    assert 0.45 < arms.count("finline") / len(arms) < 0.55


def test_pilot_metrics():
    log = PilotLog(salt="salt")
    t0 = datetime(2026, 3, 1, 9, tzinfo=timezone.utc)
    for i in range(40):
        app_id, arm = log.open_application(f"p{i}", "lender-b", has_bureau_record=False, applied_at=t0.isoformat())
        in_group = arm == "finline"
        log.record(app_id, consent_started=in_group, consent_completed=in_group, usable_score=in_group,
                   decided_at=(t0 + timedelta(hours=2 if in_group else 48)).isoformat(),
                   approved=in_group or i % 4 == 0)
        if in_group or i % 4 == 0:
            log.record(app_id, first_instalment_on_time=True)
    m = log.metrics()
    assert m["finline"]["approval_rate"] == 1.0 and m["control"]["approval_rate"] < 1.0
    assert m["finline"]["median_hours_to_decision"] == 2.0 and m["control"]["median_hours_to_decision"] == 48.0
    assert m["finline"]["consent_completion_rate"] == 1.0
    assert m["finline"]["no_record_with_usable_score"] == m["finline"]["applicants"]
    # the core metric: approvals for people with no bureau record, and their first repayments as the guardrail
    assert m["finline"]["no_record_approval_rate"] == 1.0 and m["control"]["no_record_approval_rate"] < 1.0
    assert m["finline"]["no_record_first_instalment_on_time_rate"] == 1.0
    with pytest.raises(ValueError):
        log.record(app_id, made_up_field=1)


# ---------------------------------------------------------------- back-test
def test_auc_basics():
    assert auc([1, 2, 3, 4], [False, False, True, True]) == 1.0
    assert auc([1, 2, 3, 4], [True, True, False, False]) == 0.0


def test_backtest_separates_on_made_up_data():
    out = run(n=1500)
    assert out["auc"] > 0.55  # better than chance; the data is invented, so this only checks the plumbing
    bands = {b["band"].split()[0]: b["repaid_share"] for b in out["by_band"]}
    assert bands["strong"] > bands["weak"]


# ---------------------------------------------------------------- HTTP interface
@pytest.fixture
def client():
    return TestClient(create_app(demo=True, secret="test-secret"))


B = {"X-Lender-Key": "demo-key-b"}


def test_full_flow_over_http(client):
    assert client.get("/health").json()["ok"]
    assert client.get("/").status_code == 200
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application", "days": 7}).json()
    cid, code = r["consent_id"], r["demo_code"]
    assert client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": cid}).status_code == 403
    assert client.post(f"/v1/consents/{cid}/confirm", json={"fin": FIN, "code": code}).json()["status"] == "active"
    out = client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": cid}).json()
    assert out["usable"] and out["band"] == "strong" and "advise" in out["advice_only"]
    assert client.get("/health").json()["audit_intact"]


def test_http_refuses_unknown_lender_and_bad_input(client):
    assert client.post("/v1/consents", headers={"X-Lender-Key": "nope"},
                       json={"fin": FIN, "purpose": "Loan"}).status_code == 401
    assert client.post("/v1/consents", headers=B, json={"fin": "123", "purpose": "Loan"}).status_code == 400
    assert client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan", "days": 400}).status_code == 422


def test_http_person_view_needs_fayda_check(client):
    assert client.get("/v1/me/record").status_code == 401
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    assert client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": "wrong"}).status_code == 422
    other = "111111" if otp["demo_code"] != "111111" else "222222"
    assert client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": other}).status_code == 401
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    token = client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    me = client.get("/v1/me/record", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["usable"] and len(me["loans"]) == 6
    d = client.post("/v1/me/disputes", headers={"Authorization": f"Bearer {token}"},
                    json={"lender_id": "lender-a", "loan_id": "A0", "message": "Paid on time"})
    assert d.status_code == 200
    assert len(client.get("/v1/lender/disputes", headers={"X-Lender-Key": "demo-key-a"}).json()) == 1


def test_http_pilot(client):
    r = client.post("/v1/pilot/applications", headers=B, json={"fin": FIN, "has_bureau_record": False}).json()
    assert r["arm"] in ("finline", "control")
    again = client.post("/v1/pilot/applications", headers=B, json={"fin": FIN, "has_bureau_record": False}).json()
    assert again["arm"] == r["arm"]  # same person, same group
    assert client.patch(f"/v1/pilot/applications/{r['application_id']}", headers=B, json={"approved": True}).status_code == 200
    assert client.patch("/v1/pilot/applications/none", headers=B, json={"approved": True}).status_code == 404
    m = client.get("/v1/pilot/metrics", headers=B).json()
    assert m[r["arm"]]["applicants"] == 2


def test_demo_cases_cover_the_range():
    bands = {}
    for fin, p in demo_people(TODAY).items():
        r = score(p["loans"], TODAY)
        bands[fin] = r.band if r.usable else "none"
    assert bands["100000000001"] == "strong"
    assert bands["100000000004"] == "weak"
    assert bands["100000000005"] == "none"


# ================================================================ added with version 0.2
from finline.adapters import superlender
from finline.score import FittedScorecard, PointsTable, load_model


def test_fitted_scorecard_scores_thin_files_and_orders_people():
    v2 = load_model("v2")
    thin = v2.score([loan("L1", 60, n=1, late=(0,))], TODAY)           # one payment only
    assert thin.usable and not PointsTable().score([loan("L1", 60, n=1, late=(0,))], TODAY).usable
    good = v2.score([loan(f"L{i}", 60 + 40 * i, n=1, late=(0,)) for i in range(8)], TODAY)
    bad = v2.score([loan(f"L{i}", 60 + 40 * i, n=1, late=(45,)) for i in range(2)], TODAY)
    assert good.score > thin.score > bad.score
    assert good.band == "strong" and bad.band == "weak"
    assert good.model == "scorecard-v2-reference" and 1 <= len(bad.reasons) <= 3
    assert not v2.score([], TODAY).usable


def test_model_file_must_match_features():
    spec = dict(load_model("v2").spec, features=["something_else"])
    with pytest.raises(ValueError):
        FittedScorecard(spec)


def test_reference_model_reports_how_it_was_checked():
    r = load_model("v2").spec["report"]
    assert r["people_scored"] > 3000 and 0.65 < r["auc_held_out"] < 0.80
    t = r["repaid_share_by_third"]
    assert t["top"] > t["middle"] > t["bottom"]


def test_superlender_adapter_reads_the_public_format(tmp_path):
    (tmp_path / "trainprevloans.csv").write_text(
        "customerid,systemloanid,loannumber,approveddate,creationdate,loanamount,totaldue,termdays,closeddate,referredby,firstduedate,firstrepaiddate\n"
        "c1,1,1,2017-01-01 10:00:00.000000,x,10000,11500,30,2017-01-28 09:00:00.000000,,2017-01-31 00:00:00.000000,2017-01-28 09:00:00.000000\n"
        "c1,2,2,2017-02-05 10:00:00.000000,x,20000,24000,60,2017-05-20 09:00:00.000000,,2017-03-07 00:00:00.000000,2017-03-06 09:00:00.000000\n")
    (tmp_path / "trainperf.csv").write_text(
        "customerid,systemloanid,loannumber,approveddate,creationdate,loanamount,totaldue,termdays,referredby,good_bad_flag\n"
        "c1,3,3,2017-07-01 10:00:00.000000,x,20000,24000,30,,Bad\n"
        "c2,4,1,2017-07-02 10:00:00.000000,x,10000,11500,30,,Good\n")
    c1, c2 = superlender.load(tmp_path)
    assert len(c1.loans) == 2 and not c1.repaid and c2.loans == () and c2.repaid
    late = [l for l in c1.loans if l.loan_id == "2"][0]
    assert len(late.instalments) == 2 and late.worst_delay(c1.as_of) > 30


def test_challenger_is_logged_but_never_shown(svc):
    s, identity = svc
    s.challenger = load_model("v2")
    c = give_consent(s, identity)
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert out.result.model == "points-table-v1"
    import json
    row = s.store.db.execute("SELECT detail FROM audit WHERE event = 'check'").fetchone()
    assert json.loads(row["detail"])["challenger"]["model"] == "scorecard-v2-reference"


def test_locked_record_blocks_requests(svc, monkeypatch):
    s, identity = svc
    s.lock(FIN, True)
    with pytest.raises(FinlineError) as e:
        s.request_consent(FIN, "lender-b", "Loan application", 7)
    assert e.value.code == "locked"
    assert s.lock(FIN, False) and s.is_locked(FIN)          # unlocking only starts a 24-hour wait
    import finline.consent as cm
    real_now = cm.now
    monkeypatch.setattr(cm, "now", lambda: real_now() + timedelta(hours=25))
    assert not s.is_locked(FIN)
    assert give_consent(s, identity).status == "active"


def test_requests_to_one_person_are_limited(svc):
    s, _ = svc
    for _ in range(s.MAX_REQUESTS_PER_PERSON_PER_HOUR):
        s.request_consent(FIN, "lender-b", "Loan application", 7)
    with pytest.raises(FinlineError) as e:
        s.request_consent(FIN, "lender-b", "Loan application", 7)
    assert e.value.code == "too_many"


def test_tips_match_the_record():
    weak = PointsTable().score([loan("L0", 400)] + [loan(f"O{i}", 120, n=3, late=(0, 0, 0), paid_upto=1) for i in range(3)], TODAY)
    tips = " ".join(FinlineService.tips(weak))
    assert "overdue" in tips and "Finish one loan" in tips
    assert "starts your record" in FinlineService.tips(PointsTable().score([], TODAY))[0]
    strong = PointsTable().score([loan(f"L{i}", 100 + 60 * i) for i in range(5)], TODAY)
    assert FinlineService.tips(strong) == ["Keep paying on time. Your record is in good shape."]


def test_dispute_can_be_answered_by_the_lender_only(client):
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    token = client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    did = client.post("/v1/me/disputes", headers=auth,
                      json={"lender_id": "lender-a", "loan_id": "A0", "message": "Paid on time"}).json()["dispute_id"]
    A = {"X-Lender-Key": "demo-key-a"}
    assert client.post(f"/v1/lender/disputes/{did}/answer", headers=B, json={"outcome": "upheld", "answer": "not ours"}).status_code == 404
    assert client.post(f"/v1/lender/disputes/{did}/answer", headers=A, json={"outcome": "maybe", "answer": "hmm"}).status_code == 400
    assert client.post(f"/v1/lender/disputes/{did}/answer", headers=A,
                       json={"outcome": "corrected", "answer": "Fixed the payment date"}).status_code == 200
    d = client.get("/v1/lender/disputes", headers=A).json()[0]
    assert d["status"] == "corrected" and d["answer_due"] and not d["overdue"]


def test_person_can_lock_over_http_and_sees_tips(client):
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    token = client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    me = client.get("/v1/me/record", headers=auth).json()
    assert me["how_to_improve"] and me["locked"] is False and me["model"] == "points-table-v1"
    assert client.post("/v1/me/lock", headers=auth, json={"locked": True}).json()["locked"] is True
    assert client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).status_code == 403


def test_basic_phone_menu_can_approve(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    say = lambda text: client.post("/ussd", json={"sessionId": "s1", "phoneNumber": "+251900000000", "text": text, "fin": FIN, "language": "en"}).json()["reply"]
    assert say("").startswith("CON Bank B asks")
    assert say("1").startswith("CON Enter the 6-digit code")
    assert say("1*000000" if r["demo_code"] != "000000" else "1*111111").startswith("END The code did not match")
    assert say(f"1*{r['demo_code']}").startswith("END Agreed")
    assert client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]}).json()["usable"]


def test_basic_phone_menu_can_refuse_and_lock(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    say = lambda text: client.post("/ussd", json={"sessionId": "s2", "phoneNumber": "+251900000000", "text": text, "fin": FIN, "language": "en"}).json()["reply"]
    assert say("2").startswith("END Refused")
    assert client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]}).status_code == 403
    assert "No lender is asking" in say("")
    assert say("9").startswith("END Your record is locked")
    assert client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).status_code == 403


def test_model_comparison_and_health(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]})
    cmp = client.get("/v1/models/comparison", headers=B).json()
    assert cmp["checks"] == 1 and cmp["challenger"] == "scorecard-v2-reference"
    assert sum(cmp["shown_band / challenger_band"].values()) == 1
    assert client.get("/health").json()["model"] == "points-table-v1"


def test_refuses_to_start_without_a_secret_outside_demo(monkeypatch):
    monkeypatch.delenv("FINLINE_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        create_app(demo=False)


def test_real_lender_keys_are_stored_only_as_hashes():
    app = create_app(demo=False, secret="s", lender_keys={"super-secret-key": "lender-z"}, challenger=None)
    c = TestClient(app)
    assert c.get("/v1/lender/disputes", headers={"X-Lender-Key": "super-secret-key"}).status_code == 200
    assert c.get("/v1/lender/disputes", headers={"X-Lender-Key": "wrong"}).status_code == 401
    assert c.get("/demo/people").status_code == 404


# ================================================================ added with version 0.3
from finline.monitor import drift_status, psi, record_signals, request_signals


def test_psi_is_near_zero_for_same_spread_and_large_for_a_shift():
    import random
    rng = random.Random(1)
    a = [rng.gauss(70, 10) for _ in range(4000)]
    b = [rng.gauss(70, 10) for _ in range(4000)]
    c = [rng.gauss(50, 10) for _ in range(4000)]
    assert psi(a, b) < 0.02 and drift_status(psi(a, b)) == "stable"
    assert psi(a, c) > 0.25 and drift_status(psi(a, c)) == "alarm"


def test_many_new_loans_and_many_lenders_are_flagged():
    quick = [loan(f"N{i}", 20 + 10 * i, n=3, paid_upto=0, lender=f"lender-{i}") for i in range(3)]
    codes = {s.code for s in record_signals(quick, TODAY)}
    assert codes == {"MANY_NEW_LOANS", "OPEN_AT_MANY_LENDERS"}
    assert record_signals([loan("L1", 400), loan("L2", 300)], TODAY) == []


def test_stacking_is_flagged_when_several_lenders_ask(svc):
    s, identity = svc
    for name in ("lender-c", "lender-d"):
        s.register_lender(InMemoryLender(name, name))
    for name in ("lender-b", "lender-c"):
        s.request_consent(FIN, name, "Loan application", 7)
    key = fin_key(FIN, "secret")
    assert request_signals(s.store, key) == []
    c = s.request_consent(FIN, "lender-d", "Loan application", 7)
    assert [x.code for x in request_signals(s.store, key)] == ["STACKING"]
    s.confirm_consent(c.id, FIN, identity.peek_code(c.txn_id))
    out = s.check(FIN, "lender-d", c.id, as_of=TODAY)
    assert any(x.code == "STACKING" for x in out.signals)
    assert out.result.usable  # a signal warns; it never changes the score or refuses anyone


def test_wrong_codes_are_flagged(svc):
    s, identity = svc
    for _ in range(3):
        c = s.request_consent(FIN, "lender-b", "Loan application", 7)
        wrong = "000000" if identity.peek_code(c.txn_id) != "000000" else "111111"
        with pytest.raises(FinlineError):
            s.confirm_consent(c.id, FIN, wrong)
    assert "FAILED_CODES" in [x.code for x in request_signals(s.store, fin_key(FIN, "secret"))]


def test_http_check_carries_signals_and_drift_endpoint(client):
    r = client.post("/v1/consents", headers=B, json={"fin": "100000000004", "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": "100000000004", "code": r["demo_code"]})
    out = client.post("/v1/checks", headers=B, json={"fin": "100000000004", "consent_id": r["consent_id"]}).json()
    assert isinstance(out["signals"], list)
    assert client.get("/v1/models/drift", headers=B).json()["status"] == "not enough checks yet"


def test_large_study_report_is_present_and_consistent():
    import json
    from pathlib import Path
    r = json.loads((Path(__file__).resolve().parent.parent / "docs" / "large_study.json").read_text())
    assert r["people_with_history_at_other_lenders"] > 250_000 and r["monthly_repayment_records"] > 27_000_000
    assert r["auc"]["boosted_28_facts"] > r["auc"]["scorecard_7_facts"] > 0.55
    worst, best = r["default_rate_by_tenth_worst_first"]["boosted"][0], r["default_rate_by_tenth_worst_first"]["boosted"][-1]
    assert worst > 4 * best


# ================================================================ added with version 0.4
from finline.network import HOUSEHOLD, RING_SIZE, Network


def _net():
    store = ConsentStore()
    return Network(store.db, "secret")


def test_household_sharing_is_only_noted_but_many_identities_on_one_phone_is_a_warning():
    n = _net()
    for i in range(HOUSEHOLD):
        n.observe(f"p{i}", device_id="handset-1")
    assert [(s.code, s.level) for s in n.signals("p0")] == [("SHARED_DEVICE", "note")]
    n.observe("p9", device_id="handset-1")
    assert ("SHARED_DEVICE", "warning") in [(s.code, s.level) for s in n.signals("p0")]


def test_only_fingerprints_of_phone_and_device_are_stored():
    n = _net()
    n.observe("p1", device_id="IMEI-356938035643809", phone="+251911234567")
    dump = "\n".join(n.db.iterdump())
    assert "356938035643809" not in dump and "911234567" not in dump
    n.observe("p2", phone="0911 234 567".replace("0911", "+251911"))   # same number, different spacing
    assert ("SHARED_PHONE", "note") in [(s.code, s.level) for s in n.signals("p1")]


def test_one_person_on_many_handsets_is_flagged():
    n = _net()
    for i in range(4):
        n.observe("p1", device_id=f"handset-{i}")
    assert "MANY_DEVICES" in [s.code for s in n.signals("p1")]


def test_ring_is_found_through_chains_of_shared_phones():
    n = _net()
    # a chain: p0-p1 share handset a, p1-p2 share number b, p2-p3 share handset c, and so on
    for i in range(RING_SIZE - 1):
        kind = {"device_id": f"h{i}"} if i % 2 == 0 else {"phone": f"+2519000000{i}"}
        n.observe(f"p{i}", **kind)
        n.observe(f"p{i + 1}", **kind)
    assert n.ring("p0") == {f"p{i}" for i in range(RING_SIZE)}
    assert "RING" in [s.code for s in n.signals("p0")]
    assert n.signals("someone-else") == []


def test_link_to_a_reported_person_is_flagged_even_in_a_small_group():
    n = _net()
    n.observe("p1", phone="+251900000001")
    n.observe("p2", phone="+251900000001")
    n.report_fraud("p2", "lender-a", "Took a loan with a stolen identity")
    codes = [s.code for s in n.signals("p1")]
    assert "RING_HAS_FRAUD" in codes and "RING" not in codes
    assert "REPORTED" in [s.code for s in n.signals("p2")]


def test_recent_sim_change_is_flagged():
    n = _net()
    assert [s.code for s in n.signals("p1", sim_changed_days=2)] == ["NEW_SIM"]
    assert n.signals("p1", sim_changed_days=90) == []


def test_police_case_pattern_is_caught():
    """A small version of the October 2026 case: few handsets, many identities."""
    n = _net()
    suspects = [f"s{i}" for i in range(12)]
    for i, person in enumerate(suspects):
        n.observe(person, device_id=f"handset-{i % 3}", phone=f"+25190000{i:04d}")
    honest = [f"h{i}" for i in range(50)]
    for i, person in enumerate(honest):
        n.observe(person, device_id=f"own-handset-{i // 2}", phone=f"+25191000{i:04d}")   # pairs share a household phone
    flagged = [p for p in suspects + honest if any(s.level == "warning" for s in n.signals(p))]
    assert set(flagged) == set(suspects)


def test_network_signals_reach_the_check_over_http(client):
    for i in range(4):
        fin_i = f"10000000000{i + 1}"
        client.post("/v1/consents", headers=B, json={"fin": fin_i, "purpose": "Loan application", "device_id": "kiosk-7"})
    r = client.post("/v1/consents", headers=B, json={"fin": "100000000005", "purpose": "Loan application",
                                                     "device_id": "kiosk-7", "phone": "+251911000000"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": "100000000005", "code": r["demo_code"]})
    assert client.post("/v1/lender/fraud-reports", headers=B, json={"fin": FIN, "reason": "Forged documents"}).status_code == 200
    out = client.post("/v1/checks", headers=B, json={"fin": "100000000005", "consent_id": r["consent_id"],
                                                     "sim_changed_days": 1}).json()
    codes = {s["code"] for s in out["signals"]}
    assert {"SHARED_DEVICE", "RING_HAS_FRAUD", "NEW_SIM"} <= codes
    assert out["usable"] is False  # no history: still not scored; the warnings stand beside the result


# ================================================================ added with version 0.5
from finline.cases import CaseTracker
from finline.onboarding import Onboarding, check_file

GOOD_FILE = ("fin,loan_id,principal,opened,due,amount,paid\n"
             "100000000001,X1,3000,2026-05-01,2026-05-31,1500,2026-05-30\n"
             "100000000001,X1,3000,2026-05-01,2026-06-30,1500,\n")


def test_case_is_routed_and_followed_under_one_number_across_channels():
    t = CaseTracker(ConsentStore().db)
    t0 = datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
    c = t.open("p1", "fingerprint_failed", "counter", "om", at=t0)
    assert c["route"] == "recapture" and "fingerprints" in c["next_step"] and "fin_key" not in c
    again = t.open("p1", "fingerprint_failed", "menu", "om", at=t0 + timedelta(hours=1))   # same problem, another channel
    assert again["id"] == c["id"] and again["contacts"] == 2 and again["channels_used"] == ["counter", "menu"]
    other = t.open("p1", "record_mismatch", "call", "om", at=t0)
    assert other["id"] != c["id"] and len(t.queue("recapture")) == 1
    t.close(c["id"], "rechecked_ok", "counter", at=t0 + timedelta(hours=5))
    t.close(other["id"], "corrected", "call", at=t0 + timedelta(hours=1))
    m = t.metrics()
    assert m["closed"] == 2 and m["ended_in_correction_or_successful_recheck"] == 1.0
    assert m["resolved_at_first_contact"] == 0.5 and m["cases_followed_across_more_than_one_channel"] == 1
    assert m["median_hours_to_resolution"] == 5.0 and t.queue("recapture") == []
    with pytest.raises(ValueError):
        t.close(c["id"], "corrected", "counter")           # already closed
    with pytest.raises(ValueError):
        t.open("p1", "something_else", "counter")
    with pytest.raises(ValueError):
        t.open("p1", "fin_not_found", "counter", "fr")     # not one of the five languages


def test_file_check_names_every_problem_with_its_line():
    assert check_file(GOOD_FILE) == {"passed": True, "rows": 2, "problems": []}
    bad = ("fin,loan_id,principal,opened,due,amount,paid\n"
           "123,X1,abc,2026-05-01,2026-04-01,1500,31/05/2026\n")
    r = check_file(bad)
    assert not r["passed"] and all(p.startswith("Line 2") for p in r["problems"]) and len(r["problems"]) == 4
    assert check_file("fin,loan_id\n1,2\n")["problems"][0].startswith("Missing columns")
    assert "no rows" in check_file("fin,loan_id,principal,opened,due,amount,paid\n")["problems"][0]


def test_partner_connects_itself_and_measures_come_out():
    o = Onboarding(ConsentStore().db)
    t0 = datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
    p = o.request("Bank Z", "bank", at=t0)
    pid = p["partner_id"]
    assert p["stage"] == "documents" and not p["live"]
    with pytest.raises(ValueError):
        o.run_conformance(pid, GOOD_FILE)                               # not yet at that stage
    first = o.submit_documents(pid, {"licence": "doc-1"}, at=t0 + timedelta(hours=2))
    assert first["accepted"] is False and "technical_contact" in first["missing"]
    docs = {"licence": "doc-1", "data_protection_contact": "a@b.et", "technical_contact": "c@b.et"}
    ok = o.submit_documents(pid, docs, at=t0 + timedelta(hours=3))
    assert ok["accepted"] and ok["stage"] == "conformance" and ok["test_key"].startswith("test-")
    failed = o.run_conformance(pid, "fin,loan_id\n1,2\n", at=t0 + timedelta(days=1))
    assert not failed["live"] and not failed["report"]["passed"]
    done = o.run_conformance(pid, GOOD_FILE, at=t0 + timedelta(days=2))
    assert done["live"] and done["stage"] == "live"

    quick = o.request("Lender Y", "lender", at=t0)
    o.submit_documents(quick["partner_id"], docs, at=t0 + timedelta(hours=1))
    o.run_conformance(quick["partner_id"], GOOD_FILE, at=t0 + timedelta(hours=2))

    a = o.ask(pid, "What columns does the file format need?", at=t0)
    assert a["status"] == "answered at once" and "fin, loan_id" in a["answer"]
    b = o.ask(pid, "Can our parent group sign for three subsidiaries?", at=t0)
    assert b["status"] == "sent to staff" and len(o.open_questions()) == 1
    o.answer(b["question_id"], "Yes, one agreement can cover them.", at=t0 + timedelta(hours=6))
    m = o.metrics()
    assert m["live"] == 2 and m["baseline_days"] == 14 and m["median_days_request_to_live"] <= 2.0
    assert m["completed_right_first_time"] == 0.5 and m["questions_answered_at_once"] == 0.5
    assert m["median_hours_to_answer"] == 6.0 and m["questions_per_partner"] == 1.0


def test_cases_and_onboarding_over_http(client):
    c = client.post("/v1/cases", headers=B, json={"fin": FIN, "kind": "code_not_received", "channel": "counter", "language": "ti"}).json()
    assert c["route"] == "phone_update"
    assert client.post("/v1/cases", headers=B, json={"fin": FIN, "kind": "nope", "channel": "counter"}).status_code == 400
    closed = client.post(f"/v1/cases/{c['id']}", headers=B, json={"channel": "counter", "outcome": "corrected"}).json()
    assert closed["status"] == "closed"
    assert client.get("/v1/cases/metrics", headers=B).json()["resolved_at_first_contact"] == 1.0
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    token = client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    assert len(client.get("/v1/me/cases", headers={"Authorization": f"Bearer {token}"}).json()) == 1

    pid = client.post("/v1/partners", json={"name": "Bank Z", "kind": "bank"}).json()["partner_id"]
    docs = {"licence": "x", "data_protection_contact": "y", "technical_contact": "z"}
    assert client.post(f"/v1/partners/{pid}/documents", json={"documents": docs}).json()["stage"] == "conformance"
    assert client.post(f"/v1/partners/{pid}/conformance", json={"file_text": GOOD_FILE}).json()["live"] is True
    assert client.post(f"/v1/partners/{pid}/questions", json={"question": "How much is the fee?"}).json()["status"] == "answered at once"
    assert client.get("/v1/partners/none").status_code == 404
    assert client.get("/v1/onboarding/metrics", headers=B).json()["live"] == 1


# ================================================================ added with version 0.6
from finline import i18n


def test_ethiopian_calendar_conversion():
    assert i18n.to_ethiopian(date(2023, 9, 12)) == (2016, 1, 1)     # new year after a leap year
    assert i18n.to_ethiopian(date(2026, 9, 11)) == (2019, 1, 1)     # Enkutatash
    assert i18n.to_ethiopian(date(2026, 11, 27)) == (2019, 3, 18)   # Hidar 18
    assert i18n.to_ethiopian(date(2027, 1, 7)) == (2019, 4, 29)     # Genna: Tahsas 29
    assert i18n.to_ethiopian(date(2027, 9, 10)) == (2019, 13, 5)    # last day of Pagume
    assert "ኅዳር 18" in i18n.show_date(date(2026, 11, 27), "am")
    assert i18n.show_date(date(2026, 11, 27)) == "2026-11-27 (Hidar 18, 2019 E.C.)"


def test_every_text_has_english_and_amharic_and_the_same_blanks():
    import re
    for key, entry in i18n.TEXT.items():
        assert "en" in entry and "am" in entry, key
        blanks = lambda s: sorted(re.findall(r"{(\w+)}", s))
        assert blanks(entry["en"]) == blanks(entry["am"]), key
    todo = i18n.missing()
    assert todo["am"] == [] and len(todo["om"]) == len(i18n.TEXT)   # honest: no approved text in three languages yet
    was = i18n.SHOW_DRAFTS
    try:
        i18n.show_drafts(False)                                          # real use: English until a speaker approves
        assert i18n.t("menu.locked", "om") == i18n.t("menu.locked", "en")
        i18n.show_drafts(True)                                           # the demo: the machine draft, where one passed
        assert i18n.t("menu.locked", "om") == i18n.DRAFTS["om"].get("menu.locked", i18n.TEXT["menu.locked"]["en"])
    finally:
        i18n.show_drafts(was)


def test_menu_and_tips_in_amharic(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    assert "አይንገሩ" in r["demo_message"]["am"] and r["demo_code"] in r["demo_message"]["am"]
    assert "Never tell this code" in r["demo_message"]["en"] and "shared" in r["demo_message"]["en"]
    say = lambda text: client.post("/ussd", json={"sessionId": "am1", "phoneNumber": "+2519", "text": text,
                                                  "fin": FIN, "language": "am"}).json()["reply"]
    assert "እስማማለሁ" in say("")
    done = say(f"1*{r['demo_code']}")
    assert done.startswith("END ተስማምተዋል") and "ዓ.ም" in done
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    token = client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    me = client.get("/v1/me/record?language=am", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["how_to_improve"] == [i18n.t("tip.good", "am")]
    langs = client.get("/v1/languages").json()
    assert langs["still_to_translate"]["am"] == 0 and langs["still_to_translate"]["ti"] > 0


def test_lender_that_was_down_is_retried(svc):
    s, identity = svc

    class Flaky(LenderConnector):
        lender_id, name, up = "lender-x", "X", False

        def fetch(self, fin):
            if not self.up:
                raise RuntimeError("down")
            return []

    flaky = Flaky()
    s.register_lender(flaky)
    s.publish_directory("lender-x", [FIN])
    c = give_consent(s, identity)
    assert s.check(FIN, "lender-b", c.id, as_of=TODAY).lenders_failed == ("lender-x",)
    assert s.retry_missed() == []                     # still down: nothing to tell anyone
    flaky.up = True
    assert s.retry_missed() == [{"consent_id": c.id, "asking_lender": "lender-b", "lender_back": "lender-x"}]
    assert s.retry_missed() == []                     # told once
    assert s.check(FIN, "lender-b", c.id, as_of=TODAY).lenders_failed == ()


def test_balance_and_limit_travel_with_the_record(tmp_path):
    l = Loan("L1", "lender-a", 5000.0, TODAY - timedelta(days=40),
             (Instalment(TODAY + timedelta(days=20), 5000.0, None),), balance=3200.0, limit=8000.0)
    assert Loan.from_dict(l.to_dict()) == l
    from finline.score import facts
    f = facts([l], TODAY)
    assert f["debt_now"] == 3200.0 and f["debt_to_limit"] == 0.4
    assert facts([loan("L2", 100)], TODAY)["debt_now"] is None
    p = tmp_path / "f.csv"
    p.write_text("fin,loan_id,principal,opened,due,amount,paid,balance,limit\n"
                 f"{FIN},X1,3000,2026-05-01,2026-12-31,3000,,1200,\n")
    (got,) = CsvLender("lender-c", "C", p).fetch(FIN)
    assert got.balance == 1200.0 and got.limit is None


# ================================================================ added with version 0.7 (national scale)
from finline import policy
from finline.billing import price_for, statement
from finline.monitor import amount_signal, lender_quality, staff_review


def test_old_closed_loans_are_forgotten_but_recent_ones_count():
    old_bad = loan("OLD", 6 * 365 + 200, late=(80, 80))
    recent = [loan(f"L{i}", 100 + 60 * i) for i in range(3)]
    kept, note = policy.apply([old_bad] + recent, TODAY)
    assert note["forgotten"] == 1 and len(kept) == 3
    assert PointsTable().score(kept, TODAY).score > PointsTable().score([old_bad] + recent, TODAY).score


def test_forbearance_period_does_not_count_against_people():
    hit = loan("H1", 200, n=3, late=(0, 40, 0))            # second payment 40 days late
    due = hit.instalments[1].due
    window = policy.Forbearance(due - timedelta(days=5), due + timedelta(days=20), "Network shutdown")
    kept, note = policy.apply([hit, loan("H2", 400), loan("H3", 500)], TODAY, (window,))
    assert note["payments_given_forbearance"] >= 1
    assert facts_of(kept)["longest_delay_days"] == 0 and facts_of([hit])["longest_delay_days"] == 40
    only_a = policy.Forbearance(window.start, window.end, "One lender's outage", lenders=("someone-else",))
    kept, note = policy.apply([hit], TODAY, (only_a,))
    assert note["payments_given_forbearance"] == 0


def facts_of(loans):
    from finline.score import facts
    return facts(loans, TODAY)


def test_disputed_entry_is_left_out_until_answered(svc):
    s, identity = svc
    s.lenders["lender-a"].add(FIN, loan("BAD", 150, late=(60, 60)))
    c = give_consent(s, identity)
    before = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    did = s.dispute(FIN, "lender-a", "BAD", "This loan is not mine.")
    during = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert during.left_out["under_dispute"] == 1 and during.result.score > before.result.score
    s.store.answer_dispute(did, "lender-a", "upheld", "Checked: it is theirs.")
    after = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert after.left_out["under_dispute"] == 0 and after.result.score == before.result.score


def test_directory_means_only_lenders_holding_a_record_are_asked(svc):
    s, identity = svc
    s.MAX_CHECKS_PER_CONSENT = 10        # this test re-checks under one consent; the limit is tested on its own
    calls = []

    class Counting(InMemoryLender):
        def fetch(self, fin):
            calls.append(self.lender_id)
            return super().fetch(fin)

    for i in range(20):                                   # twenty lenders that hold nothing for this person
        s.register_lender(Counting(f"other-{i}", f"Other {i}", {"100000000009": []}))
    c = give_consent(s, identity)
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert calls == [] and out.lenders_asked == 1 and out.result.usable

    class NoDirectory(LenderConnector):                   # a live lender that has sent no customer list
        lender_id, name = "legacy", "Legacy"

        def fetch(self, fin):
            calls.append(fin)
            return []

    s.register_lender(NoDirectory())
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)     # never asked, so it never learns who is applying
    assert out.lenders_asked == 1 and calls == [] and out.not_asked == ("legacy",)
    assert s.publish_directory("legacy", [FIN, "not-a-fin"]) == {"added": 1, "removed": 0, "ignored": 1}
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert out.lenders_asked == 2 and calls == [FIN] and out.not_asked == ()
    s.publish_directory("legacy", [], remove=[FIN])
    assert s.check(FIN, "lender-b", c.id, as_of=TODAY).lenders_asked == 1 and calls == [FIN]


def test_registered_agent_phone_is_not_a_fraud_ring():
    n = _net()
    n.register_shared_point("lender-a", device_id="agent-phone-1")
    for i in range(40):
        n.observe(f"customer-{i}", device_id="agent-phone-1")
    assert n.signals("customer-0") == []
    n.observe("customer-0", device_id="private-phone")
    for i in range(1, 5):
        n.observe(f"customer-{i}", device_id="private-phone")
    assert "SHARED_DEVICE" in [x.code for x in n.signals("customer-0")]


def test_old_phone_links_are_purged():
    n = _net()
    n.observe("p1", device_id="h1", at=datetime.now(timezone.utc) - timedelta(days=500))
    n.observe("p2", device_id="h1")
    assert n.purge(365) == 1 and n.signals("p2") == []


def test_asking_far_above_history_is_noted():
    assert [x.code for x in amount_signal(5000, 50000)] == ["FAR_ABOVE_HISTORY"]
    assert amount_signal(5000, 10000) == [] and amount_signal(0, 10000) == [] and amount_signal(5000, None) == []


def test_price_depends_on_loan_size_and_answering_lender_earns(svc):
    assert price_for(1500) < price_for(15000) < price_for(150000) < price_for(1_500_000)
    s, identity = svc
    c = give_consent(s, identity)
    s.check(FIN, "lender-b", c.id, as_of=TODAY, amount_requested=15000)
    s.check(FIN, "lender-b", c.id, as_of=TODAY, amount_requested=1500)
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    st = statement(s.store, month)
    b, a = st["lenders"]["lender-b"], st["lenders"]["lender-a"]
    assert b["checks_made"] == 2 and b["fees_owed"] == price_for(15000) + price_for(1500)
    assert a["checks_answered"] == 2 and a["earned"] == round(0.4 * b["fees_owed"], 2)
    assert st["kept_by_the_service"] == round(0.6 * b["fees_owed"], 2)


def test_lender_with_many_corrected_disputes_is_flagged():
    store = ConsentStore()
    for i in range(12):
        d = store.open_dispute(f"p{i}", "lender-a", f"L{i}", "wrong")
        store.answer_dispute(d, "lender-a", "corrected" if i < 6 else "upheld", "done")
    d = store.open_dispute("q", "lender-b", "L", "wrong")
    q = lender_quality(store)
    assert q["lender-a"]["status"].startswith("review") and q["lender-a"]["found_wrong_share"] == 0.5
    assert q["lender-b"]["status"] == "ok"


def test_staff_who_keep_looking_without_consent_are_listed(svc):
    s, _ = svc
    for _ in range(5):
        with pytest.raises(FinlineError):
            s.check(FIN, "lender-b", "none", staff="officer-17")
    with pytest.raises(FinlineError):
        s.check(FIN, "lender-b", "none", staff="officer-3")
    assert staff_review(s.store) == [{"lender_id": "lender-b", "staff": "officer-17", "refused_checks": 5}]


def test_roles_and_new_endpoints_over_http():
    app = create_app(demo=True, secret="s", lender_keys={"officer-key": "lender-b:officer", "boss-key": "lender-b:manager"})
    c = TestClient(app)
    officer, boss = {"X-Lender-Key": "officer-key", "X-Staff-Id": "officer-9"}, {"X-Lender-Key": "boss-key"}
    r = c.post("/v1/consents", headers=officer, json={"fin": FIN, "purpose": "Loan application"}).json()
    c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    out = c.post("/v1/checks", headers=officer, json={"fin": FIN, "consent_id": r["consent_id"], "amount_requested": 100000}).json()
    assert out["usable"] and "FAR_ABOVE_HISTORY" in [x["code"] for x in out["signals"]] and "left_out" in out
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    assert c.get(f"/v1/lender/billing/{month}", headers=officer).status_code == 403     # officers do not see money
    bill = c.get(f"/v1/lender/billing/{month}", headers=boss).json()
    assert bill["checks_made"] == 1 and bill["fees_owed"] == price_for(100000)
    assert c.get("/v1/admin/quality", headers=boss).status_code == 200
    assert c.post("/v1/admin/forbearance", headers=boss, json={"start": "2026-08-01", "end": "2026-08-20", "label": "Regional network shutdown"}).json()["periods"] == 1
    assert c.post("/v1/admin/forbearance", headers=boss, json={"start": "2026-08-20", "end": "2026-08-01", "label": "backwards"}).status_code == 400
    assert c.post("/v1/lender/shared-points", headers=boss, json={"device_id": "branch-tablet-4"}).json()["registered"]
    assert c.get("/connect").status_code == 200


# ================================================================ added with version 0.8: safety for real use
import json
import threading
import time

from finline.config import Settings, load_lenders
from finline.connectors import HttpLender
from finline.db import Database
from finline.sessions import Sessions

A = {"X-Lender-Key": "demo-key-a"}
OPS = {"X-Lender-Key": "demo-key-ops"}
MENU = {"sessionId": "x", "phoneNumber": "+251900000000", "text": "9", "fin": FIN, "language": "en"}   # the gateway sends the subscriber's language


def test_phone_menu_answers_only_the_operator_gateway():
    off = TestClient(create_app(demo=False, secret="s"))
    assert off.post("/ussd", json=MENU).status_code == 503            # real mode: off until a gateway key is set
    c = TestClient(create_app(demo=True, secret="s", ussd_key="gw-key"))
    assert c.post("/ussd", json=MENU).status_code == 401
    assert c.post("/ussd", json=MENU, headers={"X-Gateway-Key": "wrong"}).status_code == 401
    gw = {"X-Gateway-Key": "gw-key"}
    assert c.post("/ussd", json=MENU, headers=gw).json()["reply"].startswith("END Your record is locked")
    # nothing is remembered between requests: without the number the caller is not matched to anyone
    assert "could not match" in c.post("/ussd", json={**MENU, "fin": None, "text": "0"}, headers=gw).json()["reply"]


def test_codes_expire_and_old_ones_are_cleared():
    clock = [0.0]
    f = MockFayda(clock=lambda: clock[0])
    txn = f.request_otp(FIN)
    code = f.peek_code(txn)
    f.request_otp(FIN)
    clock[0] += 11 * 60
    assert f.peek_code(txn) is None and not f.verify_otp(FIN, txn, code)
    f.request_otp(FIN)
    assert len(f._pending) == 1


def test_sign_in_codes_are_limited_per_person(svc, client):
    s, _ = svc
    for _ in range(s.MAX_SIGN_INS_PER_PERSON_PER_HOUR):
        s.request_sign_in(FIN)
    with pytest.raises(FinlineError) as err:
        s.request_sign_in(FIN)
    assert err.value.code == "too_many"
    codes = [client.post("/v1/me/otp", json={"fin": FIN}).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429


def test_lenders_see_only_their_own_cases(client):
    case = {"fin": FIN, "kind": "record_dispute", "channel": "counter"}
    c = client.post("/v1/cases", headers=B, json=case).json()
    assert len(c["id"]) == 10
    assert client.post(f"/v1/cases/{c['id']}", headers=A, json={"channel": "counter", "outcome": "corrected"}).status_code == 404
    assert client.post(f"/v1/cases/{c['id']}", headers=A, json={"channel": "counter", "note": "x"}).status_code == 404
    assert client.get("/v1/cases/queue/lender", headers=A).json() == []
    assert [x["id"] for x in client.get("/v1/cases/queue/lender", headers=B).json()] == [c["id"]]
    assert [x["id"] for x in client.get("/v1/cases/queue/lender", headers=OPS).json()] == [c["id"]]
    mine = client.post("/v1/cases", headers=A, json=case).json()
    assert mine["id"] != c["id"] and mine["contacts"] == 1   # lender A does not join, or read, lender B's case


def test_lender_changes_only_its_own_pilot_applications(client):
    a = client.post("/v1/pilot/applications", headers=B, json={"fin": FIN, "has_bureau_record": False}).json()
    path = f"/v1/pilot/applications/{a['application_id']}"
    assert client.patch(path, headers=A, json={"approved": True}).status_code == 404
    assert client.patch(path, headers=B, json={"approved": True}).status_code == 200


def test_forbearance_is_limited_to_own_loans_and_survives_a_restart(tmp_path):
    db = str(tmp_path / "p.db")
    keys = {"boss-b": "lender-b:manager", "officer-b": "lender-b:officer", "ops": "service:operator"}
    c = TestClient(create_app(demo=True, db_path=db, secret="s", lender_keys=keys))
    span = {"start": "2026-08-01", "end": "2026-08-20", "label": "Bank outage"}
    declare = lambda key, **extra: c.post("/v1/admin/forbearance", headers={"X-Lender-Key": key}, json={**span, **extra})
    assert declare("boss-b").json()["applies_to"] == ["lender-b"]
    assert declare("boss-b", lenders=["lender-a"]).status_code == 403     # cannot excuse another lender's loans
    assert declare("officer-b").status_code == 403
    assert declare("ops").json() == {"periods": 2, "applies_to": "every lender"}
    again = create_app(demo=True, db_path=db, secret="s")
    assert [f.lenders for f in again.state.service.forbearance] == [("lender-b",), ()]


def test_sign_in_survives_a_restart_and_keeps_no_fayda_number(tmp_path):
    db = str(tmp_path / "p.db")
    first = TestClient(create_app(demo=True, db_path=db, secret="s"))
    otp = first.post("/v1/me/otp", json={"fin": FIN}).json()
    token = first.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    restarted = create_app(demo=True, db_path=db, secret="s")
    second, auth = TestClient(restarted), {"Authorization": f"Bearer {token}"}
    assert second.get("/v1/me/record", headers=auth).status_code == 200
    assert FIN not in "\n".join(restarted.state.service.store.db.iterdump())
    assert second.delete("/v1/me/session", headers=auth).json()["signed_out"]
    assert second.get("/v1/me/record", headers=auth).status_code == 401


def test_a_session_token_cannot_be_read_without_the_service_secret():
    s = Sessions(Database(), "secret")
    token = s.start(FIN)
    assert s.who(token) == FIN and FIN not in token
    assert Sessions(s.db, "another-secret").who(token) is None
    assert s.who("nonsense") is None and s.who(token + "x") is None


def test_audit_chain_stays_whole_when_many_requests_write_at_once(tmp_path):
    path = str(tmp_path / "a.db")
    stores = [ConsentStore(path), ConsentStore(path)]     # two connections, as two processes would have

    def write(n):
        for i in range(40):
            stores[n % 2].log("event", fin_key=f"k{n}", detail={"i": i})

    threads = [threading.Thread(target=write, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert stores[0].db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"] == 320
    assert stores[0].verify_audit_chain()


def test_old_audit_entries_can_be_removed_and_the_chain_still_checks(monkeypatch):
    import finline.consent as consent_module
    store = ConsentStore()
    long_ago = datetime.now(timezone.utc) - timedelta(days=400)
    monkeypatch.setattr(consent_module, "now", lambda: long_ago)
    for i in range(5):
        store.log("old", fin_key="k", detail={"i": i})
    monkeypatch.undo()
    for i in range(3):
        store.log("new", fin_key="k", detail={"i": i})
    with pytest.raises(ValueError):
        store.purge(5)                                    # never shorter than 30 days
    assert store.purge(365) == 5
    assert [r["event"] for r in store.db.execute("SELECT event FROM audit ORDER BY seq")] == ["new"] * 3 + ["audit_purged"]
    assert store.verify_audit_chain() and store.verify_audit_chain(quick=True)
    store.log("after", fin_key="k")
    assert store.verify_audit_chain()
    store.db.execute("UPDATE audit SET detail = '{}' WHERE event = 'new' AND detail = '{\"i\": 1}'")
    assert not store.verify_audit_chain()


def test_quick_audit_check_reads_only_new_entries():
    store = ConsentStore()
    for i in range(3):
        store.log("e", detail={"i": i})
    assert store.verify_audit_chain(quick=True)
    store.log("e", detail={"i": 3})
    store.db.execute("UPDATE audit SET detail = '{\"i\": 9}' WHERE seq = 4")
    assert not store.verify_audit_chain(quick=True)       # a changed new entry is caught at once
    other = ConsentStore()
    for i in range(3):
        other.log("e", detail={"i": i})
    assert other.verify_audit_chain(quick=True)
    other.db.execute("UPDATE audit SET detail = '{\"i\": 9}' WHERE seq = 1")
    assert other.verify_audit_chain(quick=True)           # honest limit: entries already checked are not re-read
    assert not other.verify_audit_chain()                 # the full check, run by the jobs timer, catches it


def test_lenders_are_asked_at_once_and_slow_ones_count_as_not_reached(svc):
    s, identity = svc

    class Slow(LenderConnector):
        def __init__(self, lender_id, seconds):
            self.lender_id, self.name, self.seconds = lender_id, lender_id, seconds

        def fetch(self, fin):
            time.sleep(self.seconds)
            return []

    for lender in (Slow("slow-1", 0.3), Slow("slow-2", 0.3), Slow("stuck", 1.5)):
        s.register_lender(lender)
        s.publish_directory(lender.lender_id, [FIN])
    s.FETCH_SECONDS = 0.6
    c = give_consent(s, identity)
    started = time.monotonic()
    out = s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert out.lenders_failed == ("stuck",) and out.result.usable
    assert time.monotonic() - started < 1.1              # one after another would take at least 1.2 seconds


def test_live_lender_must_use_https_and_speaks_only_for_itself(monkeypatch):
    import httpx
    with pytest.raises(ValueError):
        HttpLender("lender-z", "Z", "http://records.example.et", "k")

    seen = []
    def answer(request):
        seen.append((str(request.url), request.headers["Host"]))
        return httpx.Response(200, json={"loans": [loan("Z1", lender="lender-a").to_dict()]})   # claims another lender's loan
    public = lambda host, port, **k: [(2, 1, 6, "", ("196.188.1.10", port))]
    got = HttpLender("lender-z", "Z", "https://records.example.et", "k", transport=httpx.MockTransport(answer), resolve=public).fetch(FIN)
    assert seen == [("https://196.188.1.10/records", "records.example.et")]                # sent to the address checked
    private = lambda host, port, **k: [(2, 1, 6, "", ("10.0.0.5", port))]
    with pytest.raises(ValueError):                                                        # a name now pointing inside
        HttpLender("lender-z", "Z", "https://records.example.et", "k", transport=httpx.MockTransport(answer), resolve=private).fetch(FIN)
    assert [l.lender_id for l in got] == ["lender-z"]


def test_settings_choose_the_safe_mode():
    assert Settings.from_env({}).demo is True
    with pytest.raises(RuntimeError):
        Settings.from_env({"FINLINE_SECRET": "s"})                      # a secret means real use: needs a database file
    with pytest.raises(RuntimeError):
        Settings.from_env({"FINLINE_SECRET": "s", "FINLINE_DB": "p.db"})               # too short for real use
    assert Settings.from_env({"FINLINE_SECRET": "s" * 32, "FINLINE_DB": "p.db"}).demo is False
    assert Settings.from_env({"FINLINE_SECRET": "s", "FINLINE_DEMO": "1"}).demo is True
    with pytest.raises(RuntimeError):
        Settings.from_env({"FINLINE_DEMO": "0", "FINLINE_DB": "p.db"})  # real use needs a secret
    with pytest.raises(ValueError):
        create_app(demo=True, secret="s", lender_keys={"k": "lender-a:boss"})
    with pytest.raises(RuntimeError):
        Settings.from_env({"FINLINE_AUDIT_KEEP_DAYS": "7"})             # the audit trail is never cut that short
    assert Settings.from_env({"FINLINE_AUDIT_KEEP_DAYS": "1825"}).audit_keep_days == 1825


def test_lenders_file_connects_lenders_for_real_use(tmp_path):
    csv_path = tmp_path / "bank.csv"
    csv_path.write_text(GOOD_FILE)
    cfg = tmp_path / "lenders.json"
    cfg.write_text(json.dumps([
        {"id": "lender-z", "name": "Z", "kind": "http", "base_url": "https://records.example.et", "api_key_env": "Z_KEY"},
        {"id": "bank-y", "name": "Bank Y", "kind": "file", "path": str(csv_path)}]))
    got = load_lenders(cfg, {"Z_KEY": "k"})
    assert [l.lender_id for l in got] == ["lender-z", "bank-y"] and got[1].fetch(FIN)
    with pytest.raises(ValueError):
        load_lenders(cfg, {})                                             # the key's variable is not set
    with pytest.raises(RuntimeError):            # in real use a daily file stays with the lender (connector_server)
        create_app(demo=False, secret="s", lender_keys={"k": "bank-y"}, lenders=got[1:])
    app = create_app(demo=False, secret="s", lender_keys={"k": "lender-z"}, lenders=got[:1])
    c = TestClient(app)
    r = c.post("/v1/consents", headers={"X-Lender-Key": "k"}, json={"fin": FIN, "purpose": "Loan application"})
    assert r.status_code == 200 and "demo_code" not in r.json()
    assert c.get("/health").json()["lenders"] == 1 and c.get("/health").json()["identity"] == "stand-in"
    cfg.write_text(json.dumps([{"id": "a", "name": "A", "kind": "file", "path": str(csv_path)}] * 2))
    with pytest.raises(ValueError):
        load_lenders(cfg, {})                                             # the same id twice
    cfg.write_text(json.dumps(["lender-a"]))
    with pytest.raises(ValueError):
        load_lenders(cfg, {})                                             # not an object


def test_upkeep_needs_the_service_operator(client):
    assert client.post("/v1/admin/retry", headers=B).status_code == 403
    assert client.post("/v1/admin/retry", headers=OPS).json() == []
    assert client.post("/v1/admin/audit/purge", headers=OPS, json={"older_than_days": 5}).status_code == 422
    assert client.post("/v1/admin/audit/purge", headers=OPS, json={"older_than_days": 400}).json() == {"removed": 0, "audit_intact": True}


def test_person_sees_who_looked_but_not_the_silent_model(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    client.post("/v1/checks", headers={**B, "X-Staff-Id": "officer-4"}, json={"fin": FIN, "consent_id": r["consent_id"]})
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    token = client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    looked = client.get("/v1/me/record", headers={"Authorization": f"Bearer {token}"}).json()["who_has_looked"]
    assert looked and all(h["detail"] == {"purpose": "Loan application"} for h in looked)


def test_safety_headers(client):
    page = client.get("/me")
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert page.headers["x-frame-options"] == "DENY" and page.headers["x-content-type-options"] == "nosniff"
    assert client.get("/v1/languages").headers["cache-control"] == "no-store"


def test_jobs_timer_runs_the_upkeep(tmp_path, monkeypatch, capsys):
    from finline import jobs
    db = str(tmp_path / "p.db")
    c = TestClient(create_app(demo=True, db_path=db, secret="s" * 32))
    otp = c.post("/v1/me/otp", json={"fin": FIN}).json()
    c.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]})
    for name in ("FINLINE_LENDERS", "FINLINE_AUDIT_KEEP_DAYS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FINLINE_DEMO", "1")
    assert jobs.main() == 2                                               # never against the demo
    monkeypatch.setenv("FINLINE_DEMO", "0")
    monkeypatch.setenv("FINLINE_SECRET", "s" * 32)
    monkeypatch.setenv("FINLINE_DB", db)
    capsys.readouterr()
    assert jobs.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out["audit_intact"] and out["lenders_back"] == [] and out["audit_entries_removed"] == 0


# ================================================================ added with version 0.9: closer to US practice
from dataclasses import replace as _replace

from finline.models import STATUSES


def history_with(status):
    """Four loans, all paid on time; the oldest one carries the given status."""
    loans = [loan(f"S{i}", 100 + 90 * i) for i in range(4)]
    return [_replace(loans[-1], status=status)] + loans[:-1]


def test_a_restructured_or_settled_loan_no_longer_looks_spotless():
    clean = score(history_with("normal"), TODAY)
    for status in ("restructured", "settled", "written_off", "in_collection"):
        r = score(history_with(status), TODAY)
        assert r.score < clean.score, status
        assert any(status.split("_")[0] in x.text.lower() or "collections" in x.text for x in r.reasons), status


def test_statuses_change_what_counts_as_repaid_and_open():
    from finline.score import facts
    assert facts(history_with("settled"), TODAY)["loans_repaid"] == 3          # closed, but not repaid in full
    assert facts(history_with("restructured"), TODAY)["loans_repaid"] == 3     # README rule: never repaid in full
    f = facts(history_with("written_off"), TODAY)
    assert f["loans_repaid"] == 3 and f["loans_open_now"] == 1                 # still owed
    assert f["worst_status"] == "written_off"
    with pytest.raises(ValueError):
        _replace(loan("X", 100), status="forgiven")                            # unknown statuses are refused


def test_a_written_off_loan_is_forgotten_after_five_years():
    old = _replace(loan("W", 6 * 365, paid_upto=0), status="written_off")
    kept, note = policy.apply([old, loan("N", 100)], TODAY)
    assert note["forgotten"] == 1 and [l.loan_id for l in kept] == ["N"]


def test_status_travels_in_the_file_the_wire_and_the_conformance_check(tmp_path):
    from finline.onboarding import check_file
    text = GOOD_FILE.replace("paid\n", "paid,status\n").replace("2026-05-30\n", "2026-05-30,restructured\n").replace(",\n", ",,restructured\n")
    path = tmp_path / "f.csv"
    path.write_text(text)
    got = CsvLender("bank-y", "Y", path).fetch(FIN)
    assert got[0].status == "restructured" and Loan.from_dict(got[0].to_dict()).status == "restructured"
    assert check_file(text)["passed"]
    bad = text.replace("restructured", "forgiven", 1)
    assert not check_file(bad)["passed"]
    path.write_text(bad)
    with pytest.raises(ValueError):
        CsvLender("bank-y", "Y", path)
    assert set(STATUSES) == {"normal", "restructured", "settled", "written_off", "in_collection"}


def test_each_band_says_how_people_in_it_repaid_and_where_that_was_measured(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    ev = client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]}).json()["band_evidence"]
    assert ev["band"] == "strong" and ev["did_not_repay_per_100"] == 13 and ev["people_measured"] == 1590
    assert "Nigerian" in ev["measured_on"] and ev["checked_in_ethiopia"] is False
    odds = client.get("/v1/models/odds", headers=B).json()
    assert [odds["shown"][b]["did_not_repay_per_100"] for b in ("strong", "fair", "weak")] == [13, 26, 43]
    assert [odds["challenger"][b]["did_not_repay_per_100"] for b in ("strong", "fair", "weak")] == [11, 18, 39]
    assert odds["challenger"]["strong"]["people_measured"] == 1260


def test_a_refused_applicant_is_told_why_in_their_language(client):
    from finline.i18n import refusal_notice
    late = "100000000004"                                   # a made-up person with late payments
    r = client.post("/v1/consents", headers=B, json={"fin": late, "purpose": "Loan application"}).json()
    assert client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": False}).status_code == 400
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": late, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": late, "consent_id": r["consent_id"]})
    assert client.post(f"/v1/consents/{r['consent_id']}/decision", headers=A, json={"approved": False}).status_code == 403
    d = client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": False}).json()
    assert d["approved"] is False and "Bank B did not approve" in d["notice"]["en"] and "staff decided" in d["notice"]["en"]
    assert "አልተቀበለም" in d["notice"]["am"]
    assert client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": True}).status_code == 409
    otp = client.post("/v1/me/otp", json={"fin": late}).json()
    token = client.post("/v1/me/session", json={"fin": late, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    me = client.get("/v1/me/record?language=am", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["decisions"][0]["approved"] is False and all(x["plain"] for x in me["reasons"])
    assert "nothing in it lowered" in refusal_notice("Bank B", [], "en")
    assert refusal_notice("Bank B", ["ON_TIME_SHARE", "CURRENTLY_OVERDUE"]).count(";") == 1


def test_an_approval_sends_no_notice(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]})
    assert client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": True}).json()["notice"] is None


def test_data_written_under_key_version_1_still_matches_after_version_2_is_added(tmp_path):
    from finline.identity import KeyRing
    db, identity, other = str(tmp_path / "p.db"), MockFayda(), "100000000002"

    def service(secrets):
        s = FinlineService(ConsentStore(db), identity, secrets)
        s.register_lender(InMemoryLender("lender-a", "A", {FIN: [loan(f"L{i}", 100 + 90 * i) for i in range(4)]}))
        s.register_lender(InMemoryLender("lender-b", "B"))
        return s

    v1 = service("first-secret")
    c = give_consent(v1, identity)
    v1.dispute(FIN, "lender-a", "L0", "This loan is not mine")
    v1.lock(other, True)
    v1.network.observe(v1._key(other), phone="+251911000000")
    assert KeyRing("first-secret").key(FIN) == fin_key(FIN, "first-secret")      # version 1 is the old form

    v2 = service({1: "first-secret", 2: "second-secret"})
    assert v2.rows_on_old_keys()["records"] > 0
    assert v2.is_locked(other)                                                    # a lock made under version 1 still holds
    out = v2.check(FIN, "lender-b", c.id, as_of=TODAY)                            # a consent given under version 1 still works
    assert out.result.usable and out.left_out["under_dispute"] == 1               # and the dispute still counts
    events = {h["event"] for h in v2.store.history_for(v2.keyring.all_keys(FIN))}
    assert {"consent_requested", "consent_given", "dispute_opened", "check"} <= events
    assert all(r["fin_key"].startswith("v2:") for r in v2.store.db.execute("SELECT fin_key FROM consents"))
    assert v2.store.verify_audit_chain()                                          # the audit trail was not rewritten
    v2.network.observe(v2._key("100000000003"), phone="+251 911 000 000")         # the same phone, seen again
    assert len(v2.network._people_on("phone", v2.network._hash("phone", "+251911000000"))) == 2
    assert v2.rows_on_old_keys()["records"] == 0 and v2.rows_on_old_keys()["audit"] > 0


def test_new_key_versions_come_from_the_environment():
    s = Settings.from_env({"FINLINE_SECRET": "a" * 32, "FINLINE_SECRET_V2": "b", "FINLINE_DB": "p.db"})
    assert s.secret == {1: "a" * 32, 2: "b"} and s.demo is False
    assert Settings.from_env({"FINLINE_SECRET_V3": "c", "FINLINE_DB": "p.db"}).secret == {3: "c"}
    app = create_app(demo=True, secret={1: "a", 2: "b"})
    assert app.state.service.keyring.key(FIN).startswith("v2:")


def test_a_short_summary_for_apps_and_assistants_holds_nothing_identifying(client):
    from finline.i18n import reason_phrase
    late = "100000000004"
    r = client.post("/v1/consents", headers=B, json={"fin": late, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": late, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": late, "consent_id": r["consent_id"]})
    client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": False})
    otp = client.post("/v1/me/otp", json={"fin": late}).json()
    token = client.post("/v1/me/session", json={"fin": late, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    s = client.get("/v1/me/summary?language=am", headers={"Authorization": f"Bearer {token}"}).json()
    assert set(s) == {"usable", "score", "band", "reasons", "tips", "locked", "lendersLooked90Days", "refusals90Days"}
    assert s["lendersLooked90Days"] == 1 and s["refusals90Days"] == 1 and s["locked"] is False
    text = json.dumps(s, ensure_ascii=False)
    for secret in (late, "lender-a", "lender-b", "Bank B", "principal"):
        assert secret not in text
    assert all(x["plain"] == reason_phrase(x["code"], "am", x["points"]) for x in s["reasons"])
    assert reason_phrase("REPAID_LOANS", "en", 6) == "Loans repaid in full"
    assert reason_phrase("REPAID_LOANS", "en", -2) == "Few loans repaid in full so far"
    assert client.get("/v1/me/summary").status_code == 401


def test_the_lender_screen_can_work_a_case_from_start_to_finish(client):
    opts = client.get("/v1/cases/options", headers=B).json()
    assert {"kinds", "routes", "channels", "outcomes", "languages"} <= set(opts)
    assert "fingerprint_failed" in [k["kind"] for k in opts["kinds"]] and "counter" in opts["channels"]
    assert opts["languages"]["am"] == "አማርኛ" and "corrected" in opts["outcomes"]
    page = client.get("/lender").text
    assert 'id="c-queue"' in page and "/v1/cases/options" in page
    c = client.post("/v1/cases", headers=B, json={"fin": FIN, "kind": "record_mismatch", "channel": "counter", "language": "am"}).json()
    again = client.post("/v1/cases", headers=B, json={"fin": FIN, "kind": "record_mismatch", "channel": "call", "language": "am"}).json()
    assert again["id"] == c["id"] and again["contacts"] == 2
    noted = client.post(f"/v1/cases/{c['id']}", headers=B, json={"channel": "app", "note": "Document uploaded"}).json()
    assert noted["status"] == "in_progress" and noted["channels_used"] == ["app", "call", "counter"]
    assert [x["id"] for x in client.get(f"/v1/cases/queue/{c['route']}", headers=B).json()] == [c["id"]]
    assert client.post(f"/v1/cases/{c['id']}", headers=B, json={"channel": "app", "outcome": "corrected"}).json()["status"] == "closed"
    assert client.get(f"/v1/cases/queue/{c['route']}", headers=OPS).json() == []
    assert client.get("/v1/cases/options").status_code == 401


def test_reasons_and_page_labels_are_shown_in_amharic(client):
    from finline.i18n import TEXT, labels
    late = "100000000004"
    otp = client.post("/v1/me/otp", json={"fin": late}).json()
    token = client.post("/v1/me/session", json={"fin": late, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    am = client.get("/v1/me/record?language=am", headers=auth).json()
    en = client.get("/v1/me/record?language=en", headers=auth).json()
    assert [r["code"] for r in am["reasons"]] == [r["code"] for r in en["reasons"]]
    for r in am["reasons"]:
        assert not any("a" <= ch.lower() <= "z" for ch in r["text"]), r["text"]     # no English left in the Amharic reasons
    assert am["band_label"] == TEXT[f"band.{am['band']}"]["am"]
    nobody = "100000000005"
    otp = client.post("/v1/me/otp", json={"fin": nobody}).json()
    t2 = client.post("/v1/me/session", json={"fin": nobody, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    assert "ገና" in client.get("/v1/me/record?language=am", headers={"Authorization": f"Bearer {t2}"}).json()["note"]
    page = labels("me", "am")
    assert page["title"] == TEXT["me.title"]["am"] and page["status.written_off"] == TEXT["status.written_off"]["am"]
    assert client.get("/v1/labels?page=me&language=am").json() == page
    assert client.get("/v1/labels?page=lender").status_code == 404
    html = client.get("/me").text
    assert "/v1/labels?page=me" in html and "const L = {" not in html
    for key in ("tag", "title", "lead", "who", "lang", "open", "tips", "loans", "looked", "decisions"):
        assert f'data-label="{key}"' in html and key in page


def test_every_reason_the_models_can_give_has_amharic():
    import re
    from finline import score as score_module
    from finline.i18n import TEXT
    used = set(re.findall(r'"(why\.[a-z_]+)"', Path(score_module.__file__).read_text()))
    used |= {f"why.status_{s}" for s in STATUSES if s != "normal"}
    assert used and all(k in TEXT and "am" in TEXT[k] for k in used), sorted(k for k in used if k not in TEXT)


def fake_vault(key: bytes = b"vault-only-key", calls: list | None = None):
    """A stand-in for Vault's Transit HMAC endpoint, with its own key that the service never sees."""
    import base64, hashlib, hmac as _hmac, httpx

    def handle(request):
        body = json.loads(request.content)
        if calls is not None:
            calls.append(len(body["batch_input"]))
        assert request.headers["X-Vault-Token"] == "t" and request.url.path == "/v1/transit/hmac/fp/sha2-256"
        out = [{"hmac": "vault:v%d:" % body["key_version"]
                + base64.b64encode(_hmac.new(key, base64.b64decode(x["input"]), hashlib.sha256).digest()).decode()}
               for x in body["batch_input"]]
        return httpx.Response(200, json={"data": {"batch_results": out}})
    return httpx.MockTransport(handle)


def test_a_vault_held_key_takes_over_and_old_data_still_matches(tmp_path):
    from finline.identity import KeyRing, VaultTransit
    calls: list = []
    vault = VaultTransit("https://vault.example.et", "t", "fp", 1, transport=fake_vault(calls=calls))
    import hashlib, hmac as _hmac
    assert vault.digest_many([FIN]) == [_hmac.new(b"vault-only-key", FIN.encode(), hashlib.sha256).hexdigest()]
    with pytest.raises(ValueError):
        VaultTransit("http://vault.example.et", "t", "fp", 1)                  # never in the clear
    db, identity = str(tmp_path / "p.db"), MockFayda()
    before = FinlineService(ConsentStore(db), identity, "local-secret")
    before.register_lender(InMemoryLender("lender-b", "B"))
    before.lock(FIN, True)
    after = FinlineService(ConsentStore(db), identity, KeyRing({1: "local-secret", 2: vault}))
    assert after.keyring.in_vault and after.keyring.secret == "local-secret"
    assert after.is_locked(FIN)                                                # found under the old key, then moved
    assert after.rows_on_old_keys()["records"] == 0
    calls.clear()
    for _ in range(5):
        after._key(FIN)
    assert calls == []                                                         # remembered: Vault is not asked again
    after.publish_directory("lender-b", [f"{300000000000 + i}" for i in range(2500)])
    assert calls == [1000, 1000, 500]                                          # asked in batches
    dump = "\n".join(after.store.db.iterdump())
    assert "vault-only-key" not in dump and FIN not in dump


def test_vault_settings_and_health(tmp_path):
    from finline.identity import VaultTransit
    env = {"FINLINE_SECRET": "s" * 32, "FINLINE_DB": str(tmp_path / "p.db"), "FINLINE_VAULT_ADDR": "https://vault.example.et",
           "FINLINE_VAULT_TOKEN": "t", "FINLINE_VAULT_KEY": "fp", "FINLINE_VAULT_KEY_VERSION": "3",
           "FINLINE_VAULT_RING_VERSION": "2"}
    s = Settings.from_env(env)
    assert s.secret[1] == "s" * 32 and isinstance(s.secret[2], VaultTransit) and s.secret[2].key_version == 3
    with pytest.raises(RuntimeError):
        Settings.from_env({k: v for k, v in env.items() if k != "FINLINE_SECRET"} | {"FINLINE_DEMO": "0"})
    with pytest.raises(RuntimeError):
        Settings.from_env({k: v for k, v in env.items() if k != "FINLINE_VAULT_RING_VERSION"})   # must be explicit
    with pytest.raises(RuntimeError):
        Settings.from_env(env | {"FINLINE_SECRET_V2": "x"})                    # cannot share a version with a local secret
    vault = VaultTransit("https://vault.example.et", "t", "fp", 1, transport=fake_vault())
    app = create_app(demo=True, secret={1: "s", 2: vault})
    assert TestClient(app).get("/health").json()["fingerprint_key"] == "vault"
    assert TestClient(create_app(demo=True, secret="s")).get("/health").json()["fingerprint_key"] == "held by this service"


# ---------------------------------------------------------------- the Fayda connection, against a fake Fayda
def _cert(name: str):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(datetime(2026, 1, 1))
            .not_valid_after(datetime(2030, 1, 1)).sign(key, hashes.SHA256()))
    key_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return key, key_pem, cert, cert.public_bytes(serialization.Encoding.PEM)


class FakeFayda:
    """Checks what the real Fayda would check: the client token, the JWS signature over the exact
    body, the thumbprint, and the encrypted request block with its hash. Sends no real messages."""

    def __init__(self):
        import httpx
        self.key, _, self.cert, self.cert_pem = _cert("fayda")
        self.codes: dict = {}
        self.client_logins = 0
        self.down = False
        self.transport = httpx.MockTransport(self.handle)

    def handle(self, request):
        import base64, hashlib, httpx
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from finline.fayda import b64url_decode
        if self.down:
            raise httpx.ConnectError("down")
        path = request.url.path
        if path == "/v1/authmanager/authenticate/clientidsecretkey":
            r = json.loads(request.content)["request"]
            if (r["clientId"], r["secretKey"], r["appId"]) != ("cid", "csecret", "app"):
                return httpx.Response(401, json={"errors": [{"errorCode": "KER-ATH-026"}]})
            self.client_logins += 1
            return httpx.Response(200, json={"response": {}}, headers={"set-cookie": "Authorization=tok-1; Path=/"})
        if request.headers.get("Authorization") != "tok-1":
            return httpx.Response(401, json={"errors": [{"errorCode": "KER-ATH-401"}]})
        header, payload, signature = request.headers["Signature"].split(".")
        head = json.loads(b64url_decode(header))
        assert head["alg"] == "RS256" and head["typ"] == "JWS"
        partner = x509.load_der_x509_certificate(base64.b64decode(head["x5c"][0]))
        partner.public_key().verify(b64url_decode(signature), f"{header}.{payload}".encode(), padding.PKCS1v15(), hashes.SHA256())
        assert b64url_decode(payload) == request.content            # signed exactly what was sent
        body = json.loads(request.content)
        assert path.endswith("/LIC/partner-1/api-key-1") and body["env"] == "Staging"
        if body["id"] == "fayda.identity.otp":
            self.codes[(body["individualId"], body["transactionID"])] = "246810"
            return httpx.Response(200, json={"response": {"maskedMobile": "XXXXXXX123"}, "errors": None})
        assert body["id"] == "fayda.identity.auth" and body["requestedAuth"] == {"otp": True, "demo": False, "bio": False}
        assert body["thumbprint"] == hashlib.sha256(self.cert.public_bytes(serialization.Encoding.DER)).hexdigest()
        session_key = self.key.decrypt(b64url_decode(body["requestSessionKey"]),
                                       padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        open_ = lambda blob: AESGCM(session_key).decrypt(blob[-12:], blob[:-12], None)   # ciphertext, tag, then nonce
        block = open_(b64url_decode(body["request"]))
        assert open_(b64url_decode(body["requestHMAC"])).decode() == hashlib.sha256(block).hexdigest().upper()
        want = self.codes.get((body["individualId"], body["transactionID"]))
        ok = want is not None and json.loads(block)["otp"] == want
        return httpx.Response(200, json={"response": {"authStatus": ok, "authToken": "t" if ok else None},
                                         "errors": None if ok else [{"errorCode": "IDA-OTA-004", "errorMessage": "OTP mismatch"}]})


def fayda_platform(fake):
    from finline.fayda import FaydaPlatform, FaydaSettings
    _, key_pem, _, cert_pem = _cert("finline")
    settings = FaydaSettings(base_url="https://fayda.example.et", client_id="cid", secret_key="csecret", app_id="app",
                             licence_key="LIC", partner_id="partner-1", partner_api_key="api-key-1",
                             partner_private_key_pem=key_pem, partner_certificate_pem=cert_pem,
                             fayda_certificate_pem=fake.cert_pem)
    return FaydaPlatform(settings, transport=fake.transport)


def test_the_fayda_connection_signs_encrypts_and_checks_a_code():
    fake = FakeFayda()
    fayda = fayda_platform(fake)
    txn = fayda.request_otp(FIN)
    assert len(txn) == 10 and txn.isdigit()
    assert fayda.verify_otp(FIN, txn, "000000") is False
    assert fayda.verify_otp(FIN, txn, "246810") is True
    assert fayda.verify_otp("100000000002", txn, "246810") is False      # a code is tied to its person
    assert fake.client_logins == 1                                        # the client token is reused
    fake.client_logins, fayda._token = 0, "expired"
    assert fayda.verify_otp(FIN, txn, "246810") is True and fake.client_logins == 1   # signs in again after a 401


def test_the_service_runs_on_the_fayda_connection_and_survives_an_outage():
    from finline.fayda import FaydaPlatform, FaydaSettings
    fake = FakeFayda()
    app = create_app(demo=True, secret="s", identity=fayda_platform(fake))
    c = TestClient(app)
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    assert "demo_code" not in r                                          # only Fayda knows the code
    code = next(v for (fin, _), v in fake.codes.items() if fin == FIN)
    assert c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": code}).json()["status"] == "active"
    assert c.get("/health").json()["identity"] == "fayda"
    fake.down = True
    down = c.post("/v1/consents", headers=B, json={"fin": "100000000002", "purpose": "Loan application"})
    assert down.status_code == 503 and down.json()["detail"]["code"] == "identity_failed"
    with pytest.raises(ValueError):
        FaydaPlatform(FaydaSettings(**{**fayda_platform(FakeFayda()).s.__dict__, "base_url": "http://fayda.example.et"}))
    with pytest.raises(RuntimeError):
        FaydaSettings.from_env({"FINLINE_FAYDA_BASE_URL": "https://x"})


# ---------------------------------------------------------------- checking a lender's live connection
PUBLIC = lambda *a, **k: [(2, 1, 6, "", ("196.188.10.10", 443))]   # a made-up public address


def lender_answers(answer):
    import httpx
    return httpx.MockTransport(lambda request: answer(json.loads(request.content)["fin"], request))


def test_a_live_connection_that_answers_in_the_record_format_passes():
    from finline.onboarding import TEST_FINS, check_live
    import httpx
    good = lender_answers(lambda fin, r: httpx.Response(200, json={"loans": [loan("L1").to_dict()] if fin == FIN else []}))
    report = check_live("https://records.bank.example.et/finline", "k", transport=good, resolve=PUBLIC)
    assert report["passed"] and report["people"] == len(TEST_FINS) == 5
    bad = lender_answers(lambda fin, r: httpx.Response(200, json={"loans": [{"loan_id": "X"}]}))
    assert "does not match the record format" in check_live("https://records.bank.example.et", "k", transport=bad, resolve=PUBLIC)["problems"][0]
    moved = lender_answers(lambda fin, r: httpx.Response(302, headers={"location": "http://10.0.0.5/"}))
    assert "answered 302" in check_live("https://records.bank.example.et", "k", transport=moved, resolve=PUBLIC)["problems"][0]
    huge = lender_answers(lambda fin, r: httpx.Response(200, content=b"x" * 1_100_000))
    assert "larger than 1 MB" in check_live("https://records.bank.example.et", "k", transport=huge, resolve=PUBLIC)["problems"][0]


def test_the_live_check_cannot_be_pointed_inside_the_network():
    from finline.onboarding import check_live
    for ip in ("10.0.0.5", "127.0.0.1", "169.254.169.254", "192.168.1.2", "::1"):
        inside = lambda *a, ip=ip, **k: [(2, 1, 6, "", (ip, 443))]
        assert "private network" in check_live("https://looks-public.example.et", "k", resolve=inside)["problems"][0], ip
    assert "https://" in check_live("http://records.bank.example.et", "k", resolve=PUBLIC)["problems"][0]
    assert "https://" in check_live("http://127.0.0.1:8000/demo/lender-api", "k")["problems"][0]   # local only in demo
    assert not check_live("ftp://user:pw@x", "k")["passed"]


def test_a_lender_goes_live_through_its_live_connection_in_the_demo(client, monkeypatch):
    import httpx
    from finline import onboarding as onb
    via_app = httpx.MockTransport(lambda r: httpx.Response(
        (resp := client.post(r.url.path, content=r.content, headers=dict(r.headers))).status_code, content=resp.content))
    real = onb.check_live
    monkeypatch.setattr(onb, "check_live", lambda url, key, **kw: real(url, key, transport=via_app, **kw))
    pid = client.post("/v1/partners", json={"name": "Bank Z", "kind": "bank"}).json()["partner_id"]
    assert len(pid) == 24
    client.post(f"/v1/partners/{pid}/documents", json={"documents": {"licence": "x", "data_protection_contact": "y", "technical_contact": "z"}})
    wrong = client.post(f"/v1/partners/{pid}/live-check", json={"url": "http://127.0.0.1:8000/demo/lender-api", "api_key": "nope"}).json()
    assert wrong["live"] is False and "answered 401" in wrong["report"]["problems"][0]
    again = client.post(f"/v1/partners/{pid}/live-check", json={"url": "http://127.0.0.1:8000/demo/lender-api", "api_key": "demo-lender-key"})
    assert again.status_code == 429                                             # a minute between checks
    client.app.state.onboarding.db.execute("UPDATE partners SET live_checked_at = '2000-01-01T00:00:00+00:00'")
    ok = client.post(f"/v1/partners/{pid}/live-check", json={"url": "http://127.0.0.1:8000/demo/lender-api", "api_key": "demo-lender-key"}).json()
    assert ok["live"] is True and ok["report"]["passed"] and ok["failed_attempts"] == 1
    assert client.post(f"/v1/partners/{pid}/live-check", json={"url": "http://127.0.0.1:8000/demo/lender-api", "api_key": "demo-lender-key"}).status_code == 400


# ---------------------------------------------------------------- learning approvals in the pilot
def test_learning_approvals_are_off_by_default_opt_in_and_capped():
    log = PilotLog(salt="s")
    app_id, arm = log.open_application("k1", "lender-b", False)
    assert log.pick_for_learning("k1", "lender-b", "c1") is False                 # off by default
    with pytest.raises(ValueError):
        PilotLog(salt="s", explore_share=0.2, explore_lenders=("lender-b",))      # never above 10%
    on = PilotLog(salt="s", explore_share=0.10, explore_lenders=("lender-b",))
    picked = 0
    people = [f"p{i}" for i in range(3000)]
    for p in people:
        on.open_application(p, "lender-b", False)
        picked += on.pick_for_learning(p, "lender-b", "c")
        assert on.pick_for_learning(p, "lender-a", "c") is False                  # a lender that did not agree
    in_finline = sum(1 for r in on.db.execute("SELECT arm FROM applications") if r["arm"] == "finline")
    assert 0.06 < picked / in_finline < 0.14                                     # about one in ten, by chance
    explored = [r["id"] for r in on.db.execute("SELECT id FROM applications WHERE explored = 1")]
    for a in explored[:20]:
        on.record(a, approved=True, decided_at="2027-03-02T10:00:00+00:00", first_instalment_on_time=True)
    m = on.metrics()["finline"]
    assert m["learning_approvals"] == picked and m["learning_first_instalment_on_time_rate"] == 1.0
    assert on.metrics()["control"]["learning_approvals"] == 0                     # only the FINline group


def test_a_weak_check_can_carry_a_learning_approval_when_the_lender_agreed():
    from finline.identity import KeyRing
    late = "100000000004"

    def picked_under(secret):
        key = KeyRing(secret).key(late)
        log = PilotLog(salt=secret, explore_share=0.10, explore_lenders=("lender-b",))
        log.open_application(key, "lender-b", False)
        return assign_arm(key, secret) == "finline" and log.pick_for_learning(key, "lender-b", "c")

    yes = next(f"s{i}" for i in range(2000) if picked_under(f"s{i}"))
    no = next(f"s{i}" for i in range(2000) if assign_arm(fin_key(late, f"s{i}"), f"s{i}") == "finline" and not picked_under(f"s{i}"))
    for secret, expected in ((yes, True), (no, False)):
        app = create_app(demo=True, secret=secret, explore_share=0.10, explore_lenders=("lender-b",))
        c = TestClient(app)
        seen = set()
        for i in range(4):                                   # new applications and consents never re-roll the pick
            assert c.post("/v1/pilot/applications", headers=B, json={"fin": late, "has_bureau_record": False}).json()["arm"] == "finline"
            r = c.post("/v1/consents", headers=B, json={"fin": late, "purpose": f"Loan {i}"}).json()
            c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": late, "code": r["demo_code"]})
            out = c.post("/v1/checks", headers=B, json={"fin": late, "consent_id": r["consent_id"]}).json()
            assert out["band"] == "weak" and out["score"] is not None             # the score itself never changes
            seen.add(out["learning_approval"] is not None)
        assert seen == {expected}
    plain = TestClient(create_app(demo=True, secret=yes))
    r = plain.post("/v1/consents", headers=B, json={"fin": late, "purpose": "Loan"}).json()
    plain.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": late, "code": r["demo_code"]})
    assert plain.post("/v1/checks", headers=B, json={"fin": late, "consent_id": r["consent_id"]}).json()["learning_approval"] is None


# ---------------------------------------------------------------- the 28-fact model as a second silent challenger
def test_the_28_facts_match_the_large_study_and_come_from_the_record_format():
    from finline.adapters.homecredit import BASE as HC_BASE, EXTRA as HC_EXTRA
    from finline.boosted import ALL_FACTS, all_facts, extra_facts
    assert ALL_FACTS == tuple(HC_BASE) + tuple(HC_EXTRA) and len(ALL_FACTS) == 28
    card = _replace(loan("C1", 60, n=2, paid_upto=0), limit=5000.0, balance=4000.0)        # a credit line, unpaid
    old = _replace(loan("O1", 700, n=3, late=(0, 40, 0)), status="restructured")
    f = extra_facts([card, old, loan("N1", 20, n=1, paid_upto=0)], TODAY)
    assert f["opened_last_90d"] == 2 and f["opened_last_365d"] == 2 and f["loans_total"] == 3
    assert f["debt_now"] == 4000.0 and f["times_extended"] == 1 and f["kinds_of_credit"] == 2
    assert f["overdue_amount_now"] == 1000.0 and f["current_overdue_days"] == 30          # one instalment, 30 days late
    assert f["late_share_before_12m"] == 1 / 3 and f["days_since_newest_loan"] == 20
    assert set(all_facts([card], TODAY)) == set(ALL_FACTS)


def test_a_28_fact_model_runs_silently_beside_the_others(tmp_path):
    pytest.importorskip("sklearn")
    import pickle
    from sklearn.ensemble import HistGradientBoostingClassifier
    from finline.boosted import ALL_FACTS, BoostedChallenger, checksum, vector
    from finline.synth import make_people
    people = make_people(400, TODAY, seed=3)
    x = [vector(list(p.loans), TODAY) for p in people if p.loans]
    y = [int(p.repays_next_loan) for p in people if p.loans]
    bundle = {"name": "boosted-28-test", "features": list(ALL_FACTS), "bands": {"strong": 80, "fair": 60},
              "model": HistGradientBoostingClassifier(max_iter=30, random_state=0).fit(x, y)}
    path = tmp_path / "boosted.pkl"
    path.write_bytes(pickle.dumps(bundle))
    with pytest.raises(ValueError):
        BoostedChallenger.from_file(path, "0" * 64)                     # a file that is not the expected one is never loaded
    model = BoostedChallenger.from_file(path, checksum(path))
    app = create_app(demo=True, secret="s", challenger2=model)
    c = TestClient(app)
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    out = c.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]}).json()
    assert out["model"] == "points-table-v1" and "boosted" not in json.dumps(out)            # lenders never see it
    detail = json.loads(app.state.service.store.db.execute("SELECT detail FROM audit WHERE event = 'check'").fetchone()["detail"])
    assert detail["challenger2"]["model"] == "boosted-28-test" and 0 <= detail["challenger2"]["score"] <= 100
    cmp = c.get("/v1/models/comparison", headers=B).json()
    assert cmp["second_challenger"] == "boosted-28-test" and sum(cmp["shown_band / second_challenger_band"].values()) == 1
    assert c.get("/health").json()["second_challenger"] == "boosted-28-test"
    assert TestClient(create_app(demo=True, secret="s")).get("/health").json()["second_challenger"] is None


def test_a_failing_silent_model_never_blocks_a_check(svc):
    s, identity = svc

    class Broken:
        name = "broken"

        def score(self, loans, as_of):
            raise RuntimeError("model file damaged")

    s.challenger2 = Broken()
    c = give_consent(s, identity)
    assert s.check(FIN, "lender-b", c.id, as_of=TODAY).result.usable
    detail = json.loads(s.store.db.execute("SELECT detail FROM audit WHERE event = 'check'").fetchone()["detail"])
    assert detail["challenger2"] == {"model": "broken", "error": "RuntimeError"}


def test_only_the_storage_layer_speaks_sqlite():
    import re
    sqlite_only = re.compile(r"INSERT OR|UPDATE OR|REPLACE INTO|sqlite_master|PRAGMA|SUM\([a-z_]+ = ")
    package = Path(__file__).resolve().parent.parent / "finline"
    offenders = [f"{p.name}:{n}" for p in package.glob("*.py") if p.name != "db.py"
                 for n, line in enumerate(p.read_text().splitlines(), 1) if sqlite_only.search(line)]
    assert offenders == []


def test_keys_move_without_clashing(tmp_path):
    from finline.db import Database
    db = Database(str(tmp_path / "m.db"))
    db.executescript("CREATE TABLE f (fin_key TEXT PRIMARY KEY, since TEXT)")
    db.executemany("INSERT INTO f VALUES (?, ?)", [("old1", "a"), ("old2", "b"), ("new", "c")])
    db.move_key("f", "fin_key", "new", ["old1", "old2"])
    assert [tuple(r) for r in db.execute("SELECT * FROM f")] == [("new", "c")]
    assert "f" in db.tables()



def test_the_live_check_is_bounded_in_time_and_pinned_to_the_checked_address(monkeypatch):
    import httpx
    from finline import onboarding as onb
    from finline.onboarding import Busy, check_live

    seen = []

    def trickle(request):
        seen.append((request.url.host, request.headers.get("host"), request.extensions.get("sni_hostname")))

        class Slow(httpx.SyncByteStream):
            def __iter__(self):
                for _ in range(1000):
                    time.sleep(0.01)
                    yield b" "
        return httpx.Response(200, stream=Slow())

    monkeypatch.setattr(onb, "LIVE_PERSON_SECONDS", 0.1)
    monkeypatch.setattr(onb, "LIVE_TOTAL_SECONDS", 0.3)
    started = time.monotonic()
    report = check_live("https://records.bank.example.et", "k", transport=httpx.MockTransport(trickle), resolve=PUBLIC)
    assert time.monotonic() - started < 1.5                                    # a trickling server cannot hold it
    assert "longer than" in report["problems"][0] and not report["passed"]
    assert seen[0] == ("196.188.10.10", "records.bank.example.et", "records.bank.example.et")   # pinned, name kept for TLS
    for ip in ("64:ff9b::7f00:1", "::7f00:1", "::ffff:10.0.0.1"):
        inside = lambda *a, ip=ip, **k: [(10, 1, 6, "", (ip, 443, 0, 0))]
        assert "private network" in check_live("https://x.example.et", "k", resolve=inside)["problems"][0], ip
    onb.LIVE_AT_ONCE.acquire(); onb.LIVE_AT_ONCE.acquire()
    try:
        with pytest.raises(Busy):
            check_live("https://records.bank.example.et", "k", resolve=PUBLIC)
    finally:
        onb.LIVE_AT_ONCE.release(); onb.LIVE_AT_ONCE.release()


def test_new_partner_requests_are_capped(client, monkeypatch):
    from finline import onboarding as onb
    monkeypatch.setattr(onb, "NEW_PARTNERS_PER_HOUR", 3)
    codes = [client.post("/v1/partners", json={"name": f"Bank {i}", "kind": "bank"}).status_code for i in range(4)]
    assert codes == [200, 200, 200, 429]


# ---------------------------------------------------------------- fixes from the security review
def test_only_plain_digits_make_a_fayda_number(client):
    from finline.identity import valid_code
    for variant in ("１００００００００００１", "١٠٠٠٠٠٠٠٠٠٠١", "፩00000000001", "100000000001 ", " 100000000001", "10000000000१"):
        assert not valid_fin(variant), variant
        assert client.post("/v1/consents", headers=B, json={"fin": variant, "purpose": "Loan"}).status_code in (400, 422)
    assert valid_fin(FIN) and valid_code("123456") and not valid_code("１２３４５６") and not valid_code("12345")
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    assert client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": "１２３４５６"}).status_code == 422
    assert MockFayda().verify_otp(FIN, "x", "１２３４５６") is False                # never a crash


def test_requests_sent_at_the_same_moment_cannot_beat_the_limit():
    class SlowFayda(MockFayda):
        def request_otp(self, fin):
            time.sleep(0.05)
            return super().request_otp(fin)

    s = FinlineService(ConsentStore(), SlowFayda(), "secret")
    s.register_lender(InMemoryLender("lender-b", "B"))
    results = []

    def ask():
        try:
            s.request_consent(FIN, "lender-b", "Loan", 7)
            results.append("sent")
        except FinlineError as exc:
            results.append(exc.code)

    threads = [threading.Thread(target=ask) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count("sent") == s.MAX_REQUESTS_PER_PERSON_PER_HOUR and results.count("too_many") == 15


def test_a_keyed_audit_chain_cannot_be_rewritten_by_someone_with_only_the_database():
    import hashlib as _h
    store = ConsentStore(chain_key=b"held-outside-the-database")
    for i in range(4):
        store.log("event", fin_key="k", detail={"i": i})
    assert store.verify_audit_chain() and store.head()["entry"] == 4
    store.db.execute("DELETE FROM audit WHERE seq = 2")                    # remove one, then recompute without the key
    prev = "genesis"
    for r in store.db.execute("SELECT * FROM audit ORDER BY seq"):
        payload = "|".join([prev, r["ts"], r["event"], r["fin_key"] or "", r["lender_id"] or "", r["consent_id"] or "", r["detail"]])
        new = _h.sha256(payload.encode()).hexdigest()
        store.db.execute("UPDATE audit SET prev_hash = ?, hash = ? WHERE seq = ?", (prev, new, r["seq"]))
        prev = new
    assert not store.verify_audit_chain()
    forged = ConsentStore(chain_key=b"k")
    for i in range(3):
        forged.log("event", detail={"i": i})
    row = forged.db.execute("SELECT seq, hash FROM audit WHERE seq = 1").fetchone()
    forged.db.execute("DELETE FROM audit WHERE seq = 1")
    forged.db.execute("INSERT INTO audit_anchor VALUES (1, ?, ?, 'now')", (row["seq"], row["hash"]))   # an anchor by hand
    assert not forged.verify_audit_chain()


def test_a_pilot_decision_time_must_be_a_real_date(client):
    a = client.post("/v1/pilot/applications", headers=B, json={"fin": FIN, "has_bureau_record": False}).json()
    path = f"/v1/pilot/applications/{a['application_id']}"
    assert client.patch(path, headers=B, json={"decided_at": "next tuesday"}).status_code == 422
    assert client.patch(path, headers=B, json={"decided_at": "2027-03-02T10:00:00"}).status_code == 422   # no time zone
    assert client.patch(path, headers=B, json={"decided_at": "2027-03-02T10:00:00+03:00"}).status_code == 200
    assert client.get("/v1/pilot/metrics", headers=B).status_code == 200


def test_demo_mode_is_never_switched_on_by_a_missing_secret():
    with pytest.raises(RuntimeError):
        Settings.from_env({"FINLINE_LENDER_KEYS": "k:lender-a", "FINLINE_DB": "p.db"})
    assert Settings.from_env({"FINLINE_DEMO": "1", "FINLINE_LENDER_KEYS": "k:lender-a"}).demo is True
    assert Settings.from_env({}).demo is True                                  # a bare local run is still the demo


def test_model_statistics_need_a_manager(client):
    app = create_app(demo=True, secret="s", lender_keys={"officer-key": "lender-b:officer"})
    c = TestClient(app)
    assert c.get("/v1/models/drift", headers={"X-Lender-Key": "officer-key"}).status_code == 403
    assert c.get("/v1/models/comparison", headers=B).status_code == 200


# ---------------------------------------------------------------- ideas taken from the US, the EU and Singapore
def signed_in(client, fin):
    otp = client.post("/v1/me/otp", json={"fin": fin}).json()
    token = client.post("/v1/me/session", json={"fin": fin, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def consented_check(client, fin, headers=B):
    r = client.post("/v1/consents", headers=headers, json={"fin": fin, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
    return r["consent_id"], client.post("/v1/checks", headers=headers, json={"fin": fin, "consent_id": r["consent_id"]}).json()


def test_a_fraud_alert_warns_every_lender_without_changing_the_score(client):
    _, before = consented_check(client, FIN)
    me = signed_in(client, FIN)
    until = client.post("/v1/me/fraud-alert", headers=me, json={"on": True}).json()["fraud_alert_until"]
    assert until and client.get("/v1/me/record", headers=me).json()["fraud_alert_until"] == until
    _, after = consented_check(client, FIN)                                    # lenders can still ask (not a lock)
    assert "FRAUD_ALERT" in [s["code"] for s in after["signals"]] and after["score"] == before["score"]
    client.post("/v1/me/fraud-alert", headers=me, json={"on": False})
    other = "100000000003"
    say = client.post("/ussd", json={"sessionId": "a1", "phoneNumber": "+2519", "text": "8", "fin": other, "language": "en"}).json()["reply"]
    assert say.startswith("END A fraud alert is on")
    assert "8. Fraud alert" in client.post("/ussd", json={"sessionId": "a2", "phoneNumber": "+2519", "text": "", "fin": "100000000005", "language": "en"}).json()["reply"]


def test_disputes_carry_a_standard_reason_and_identity_theft_sets_an_alert(client):
    me = signed_in(client, FIN)
    l1 = next(l["loan_id"] for l in client.get("/v1/me/record", headers=me).json()["loans"] if l["lender_id"] == "lender-a")
    bad = client.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": l1, "message": "Not right", "reason": "feelings"})
    assert bad.status_code == 400
    d = client.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": l1, "message": "I never took this loan",
                                                         "reason": "identity_theft"}).json()
    assert d["fraud_alert_until"]                                              # as US law: identity theft warns every lender
    listed = client.get("/v1/lender/disputes", headers=A).json()
    assert listed[0]["reason"] == "identity_theft"


def test_a_refused_person_can_ask_for_a_human_review(client):
    late = "100000000004"
    cid, _ = consented_check(client, late)
    d = client.post(f"/v1/consents/{cid}/decision", headers=B, json={"approved": False}).json()
    assert "ask for a person at the lender" in d["notice"]["en"] and "በድጋሚ" in d["notice"]["am"]
    me = signed_in(client, late)
    decision = client.get("/v1/me/record", headers=me).json()["decisions"][0]
    assert decision["consent_id"] == cid
    review = client.post(f"/v1/me/decisions/{cid}/review", headers=me, json={"note": "My income has grown"}).json()
    assert "10 working days" in review["next_step"]
    assert [c["id"] for c in client.get("/v1/cases/queue/lender", headers=B).json()] == [review["case_id"]]   # the deciding lender
    assert client.get("/v1/cases/queue/lender", headers=A).json() == []
    approved_cid, _ = consented_check(client, FIN)
    client.post(f"/v1/consents/{approved_cid}/decision", headers=B, json={"approved": True})
    assert client.post(f"/v1/me/decisions/{approved_cid}/review", headers=signed_in(client, FIN), json={}).status_code == 404


def test_a_person_sees_every_consent_can_withdraw_one_and_sees_who_holds_records(client):
    cid, _ = consented_check(client, FIN)
    me = signed_in(client, FIN)
    listed = client.get("/v1/me/consents", headers=me).json()
    assert listed[0]["consent_id"] == cid and listed[0]["status"] == "active" and listed[0]["can_withdraw"]
    assert listed[0]["lender"] == "Bank B"
    assert client.post(f"/v1/me/consents/{cid}/withdraw", headers=me).status_code == 200
    assert client.get("/v1/me/consents", headers=me).json()[0]["status"] == "revoked"
    assert client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": cid}).status_code == 403
    holders = client.get("/v1/me/holders", headers=me).json()
    assert holders["hold_your_records"] == ["Digital Lender A"]
    html = client.get("/me").text
    assert "/v1/me/consents" in html and "data-withdraw" in html and "data-review" in html and "/v1/me/fraud-alert" in html


def test_the_fairness_check_flags_a_score_that_treats_one_group_worse():
    import random
    from finline.backtest import auc as pair_auc
    from finline.fairness import auc, report
    rng = random.Random(4)
    fair_rows, unfair_rows = [], []
    for group in ("north", "south"):
        for _ in range(600):
            repaid = rng.random() < 0.8
            base = rng.gauss(72 if repaid else 55, 10)
            fair_rows.append({"score": base, "repaid": repaid, "group": group})
            unfair_rows.append({"score": base - (12 if group == "south" else 0), "repaid": repaid, "group": group})
    assert report(fair_rows)["flags"] == []
    unfair = report(unfair_rows)
    assert unfair["verdict"] == "look closer"
    assert any("Approval shares differ" in f for f in unfair["flags"]) and any("Of people who repaid" in f for f in unfair["flags"])
    small = report([{"score": 80, "repaid": True, "group": "tiny"}] + fair_rows[:200])
    assert small["groups"]["tiny"]["too_small"]
    scores, outcomes = [r["score"] for r in fair_rows[:300]], [r["repaid"] for r in fair_rows[:300]]
    assert abs(auc(scores, outcomes) - pair_auc(scores, outcomes)) < 1e-9    # same answer as the slow pairwise count


def test_a_lenders_hourly_cap_holds_when_checks_arrive_together(svc):
    s, identity = svc
    s.MAX_CHECKS_PER_LENDER_PER_HOUR = 3
    consent = give_consent(s, identity)
    outcomes = []

    def run():
        try:
            s.check(FIN, "lender-b", consent.id, as_of=TODAY)
            outcomes.append("ok")
        except FinlineError as exc:
            outcomes.append(exc.code)

    threads = [threading.Thread(target=run) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert outcomes.count("ok") == 3 and outcomes.count("too_many") == 7


def test_the_full_audit_check_works_in_batches(monkeypatch):
    store = ConsentStore(chain_key=b"k")
    monkeypatch.setattr(ConsentStore, "VERIFY_BATCH", 3)
    for i in range(10):
        store.log("event", detail={"i": i})
    assert store.verify_audit_chain()
    store.db.execute("UPDATE audit SET detail = '{\"i\": 99}' WHERE seq = 8")   # in the third batch
    assert not store.verify_audit_chain()



def test_the_person_sees_dates_in_the_ethiopian_calendar(client):
    from finline.i18n import show_when
    assert show_when("2026-11-27T22:30:00+00:00", "am") == "ኅዳር 19 ቀን 2019 ዓ.ም"     # already the next day in Addis Ababa
    _, _ = consented_check(client, FIN)
    me = signed_in(client, FIN)
    p = client.get("/v1/me/record?language=am", headers=me).json()
    assert "ዓ.ም" in p["who_has_looked"][0]["shown"]
    assert "E.C." in client.get("/v1/me/consents?language=en", headers=me).json()[0]["until_shown"]
    assert "new Date(" not in client.get("/me").text            # no Western dates on the page


# ================================================================ added with version 0.10: three weaknesses closed
def test_a_lenders_system_cannot_send_the_persons_code_in_real_use():
    mock = MockFayda()
    c = TestClient(create_app(demo=False, secret="s", lender_keys={"k": "bank-y"}, identity=mock,
                              lenders=[InMemoryLender("bank-y", "Bank Y")]))
    Y = {"X-Lender-Key": "k"}
    r = c.post("/v1/consents", headers=Y, json={"fin": FIN, "purpose": "Loan application"}).json()
    code = next(e[1] for e in mock._pending.values() if e[0] == FIN)
    refused = c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": code})
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "person_only"

    def sign_in(fin):
        otp = c.post("/v1/me/otp", json={"fin": fin}).json()
        token = c.post("/v1/me/session", json={"fin": fin, "txn_id": otp["txn_id"],
                                               "code": mock.peek_code(otp["txn_id"])}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    stranger = sign_in("100000000002")                      # someone else cannot agree for this person
    assert c.post(f"/v1/me/consents/{r['consent_id']}/confirm", headers=stranger, json={"code": code}).status_code == 403
    me = sign_in(FIN)
    assert c.get("/v1/me/consents", headers=me).json()[0]["status"] == "pending"
    assert c.post(f"/v1/me/consents/{r['consent_id']}/confirm", headers=me, json={"code": code}).json()["status"] == "active"
    assert c.post("/v1/checks", headers=Y, json={"fin": FIN, "consent_id": r["consent_id"]}).status_code == 200


def test_the_demo_approves_on_the_phone_menu_not_on_the_lender_screen(client):
    html = client.get("/").text
    assert '"/ussd"' in html and "/confirm" not in html
    page = client.get("/me").text
    assert "data-agree" in page and "/v1/me/consents/" in page


def test_unlocking_on_the_phone_needs_a_code_and_waits_a_day():
    mock = MockFayda()
    c = TestClient(create_app(demo=True, secret="s", identity=mock))
    menu = lambda text: c.post("/ussd", json={**MENU, "text": text}).json()["reply"]
    assert menu("0") == "END Your record is not locked."
    assert menu("9").startswith("END Your record is locked")
    assert menu("0").startswith("CON Enter the 6-digit code")
    code = next(e[1] for e in mock._pending.values() if e[0] == FIN)
    assert menu("0*" + ("111111" if code != "111111" else "222222")) == "END The code did not match."
    assert menu("0*" + code).startswith("END Your record will unlock on")
    assert c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).status_code == 403
    assert menu("0").startswith("END Your record will unlock on")   # asking again shows the wait; no new code
    assert menu("9").startswith("END Your record is locked")         # locking again cancels the unlock
    assert menu("0").startswith("CON Enter the 6-digit code")


def test_a_lifted_lock_warns_lenders_for_a_week(svc, monkeypatch):
    import finline.consent as cm
    s, identity = svc
    s.lock(FIN, True)
    at = s.lock(FIN, False)
    assert s.unlock_pending(FIN) == at and s.lock(FIN, False) == at   # asking again does not move the time
    real_now = cm.now
    monkeypatch.setattr(cm, "now", lambda: real_now() + timedelta(hours=25))
    assert not s.is_locked(FIN) and s.unlock_pending(FIN) is None
    out = s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY)
    assert "RECENT_UNLOCK" in {x.code for x in out.signals} and out.result.usable   # a warning, never a refusal
    monkeypatch.setattr(cm, "now", lambda: real_now() + timedelta(days=9))
    out = s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY)
    assert "RECENT_UNLOCK" not in {x.code for x in out.signals}
    s.lock(FIN, True)
    assert s.is_locked(FIN) and s.unlock_pending(FIN) is None        # a new lock starts fresh


def test_a_lender_sends_its_customer_list_and_only_listed_people_are_asked(tmp_path):
    seen = []

    class Live(LenderConnector):
        lender_id, name = "lender-z", "Z"

        def fetch(self, fin):
            seen.append(fin)
            return []

    db = str(tmp_path / "p.db")
    keys = {"zk": "lender-z", "zo": "lender-z:officer"}
    c = TestClient(create_app(demo=True, secret="s", db_path=db, lender_keys=keys, lenders=[Live()]))

    def check(fin):
        r = c.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
        c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
        return c.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"]}).json()

    assert check(FIN)["lenders_not_asked_no_list"] == ["lender-z"] and seen == []
    assert c.post("/v1/lender/directory", headers={"X-Lender-Key": "zo"}, json={"fins": [FIN]}).status_code == 403
    assert c.post("/v1/lender/directory", headers={"X-Lender-Key": "zk"},
                  json={"fins": [FIN, "12345"]}).json() == {"added": 1, "removed": 0, "ignored": 1}
    assert check(FIN)["lenders_not_asked_no_list"] == [] and seen == [FIN]
    check("100000000002")
    assert seen == [FIN]                                   # never sent the number of someone who is not its customer
    again = TestClient(create_app(demo=True, secret="s", db_path=db, lender_keys=keys, lenders=[Live()]))
    r = again.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    again.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    again.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]})
    assert seen == [FIN, FIN]                              # the list survives a restart


# ================================================================ added with version 0.11: what lenders and wallets need
import hashlib
import secrets as _secrets
from urllib.parse import parse_qs, urlparse

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from finline import cashflow, jose, limits
from finline import credentials as vc
from finline.calibration import fit, wilson
from finline.esignet import ESignet, ESignetSettings
from finline.monitor import record_signals as _record_signals
from finline.score import facts as _facts


def guaranteed_overdue(loan_id="G1"):
    opened = TODAY - timedelta(days=150)
    inst = (Instalment(opened + timedelta(days=30), 2500.0, opened + timedelta(days=30)),
            Instalment(opened + timedelta(days=60), 2500.0, None))          # about 90 days overdue on TODAY
    return Loan(loan_id, "mfi-c", 5000.0, opened, inst, role="guarantor")


def test_a_loan_the_person_guarantees_never_moves_their_score_but_the_lender_is_told():
    own = [loan(f"L{i}", 100 + 90 * i) for i in range(4)]
    base, with_g = score(own, TODAY), score(own + [guaranteed_overdue()], TODAY)
    assert with_g.score == base.score and with_g.reasons == base.reasons
    f = _facts(own + [guaranteed_overdue()], TODAY)
    assert f["loans_total"] == 4 and f["guarantees_open"] == 1 and f["guarantees_overdue_30"] == 1
    assert "GUARANTEE_OVERDUE" in [s.code for s in _record_signals(own + [guaranteed_overdue()], TODAY)]
    assert not score([guaranteed_overdue()], TODAY).usable              # someone else's loan is not one's own history


def test_group_loans_count_as_the_members_own_and_travel_in_files_and_live_answers(tmp_path):
    group = Loan("GR1", "mfi-c", 3000.0, TODAY - timedelta(days=200), loan("x", 200).instalments, group_id="G-17")
    f = _facts([group], TODAY)
    assert f["group_loans"] == 1 and f["group_loans_repaid"] == 1 and f["loans_repaid"] == 1
    assert Loan.from_dict(group.to_dict()) == group and Loan.from_dict(guaranteed_overdue().to_dict()).role == "guarantor"
    with pytest.raises(ValueError):
        Loan("X", "a", 1.0, TODAY, (), role="cosigner")
    text = ("fin,loan_id,principal,opened,due,amount,paid,role,group_id\n"
            "100000000001,M1,3000,2026-03-01,2026-04-01,1500,2026-04-01,,G-17\n"
            "100000000001,M1,3000,2026-03-01,2026-05-01,1500,2026-05-01,,G-17\n"
            "100000000001,M2,4000,2026-02-01,2026-03-01,4000,,guarantor,\n")
    path = tmp_path / "mfi.csv"
    path.write_text(text)
    got = {l.loan_id: l for l in CsvLender("mfi-c", "MFI C", path).fetch("100000000001")}
    assert got["M1"].group_id == "G-17" and got["M1"].own and got["M2"].role == "guarantor"
    assert check_file(text)["passed"]
    bad = text.replace(",guarantor,", ",cosigner,")
    assert not check_file(bad)["passed"]
    path.write_text(bad)
    with pytest.raises(ValueError):
        CsvLender("mfi-c", "MFI C", path)


def wallet_statement(months=6, salary=9000.0, steady=True):
    rows, bal = [], 500.0
    start = TODAY - timedelta(days=30 * months)
    for m in range(months):
        d = start + timedelta(days=30 * m + 1)
        pay = salary if steady or m % 2 == 0 else salary * 0.2
        bal += pay
        rows.append({"date": d.isoformat(), "amount": pay, "balance": bal, "kind": "salary", "description": "Employer PLC"})
        for k in range(4):
            bal -= 1200.0
            rows.append({"date": (d + timedelta(days=5 + 6 * k)).isoformat(), "amount": -1200.0, "balance": bal, "kind": "merchant"})
        bal -= 800.0
        rows.append({"date": (d + timedelta(days=20)).isoformat(), "amount": -800.0, "balance": bal, "kind": "loan_repayment"})
    return rows


def test_a_cash_flow_view_reads_only_amounts_and_dates():
    f = cashflow.facts(cashflow.parse(wallet_statement()), TODAY)
    assert f["typical_monthly_income"] == 9000.0 and f["income_steady_months"] == f["months_used"] >= 3
    assert f["monthly_loan_repayments_now"] == 800.0
    assert f["affordable_monthly_instalment"] == round(0.3 * 9000 - 800, 2)
    assert cashflow.view(f)["label"] == "steady"
    assert cashflow.view(cashflow.facts(cashflow.parse(wallet_statement(steady=False)), TODAY))["label"] == "uneven"
    assert cashflow.view(cashflow.facts(cashflow.parse(wallet_statement(months=1)), TODAY))["label"] == "too little data"
    assert "Employer" not in repr(cashflow.parse(wallet_statement()))           # descriptions are dropped on arrival
    with pytest.raises(ValueError):
        cashflow.parse([{"date": "yesterday", "amount": 1}])


def test_a_lender_gets_a_cash_flow_view_under_the_same_consent_and_the_statement_is_not_kept(client):
    cid, before = consented_check(client, FIN)
    rows = wallet_statement(salary=9137.5)
    r = client.post("/v1/cashflow", headers=B, json={"fin": FIN, "consent_id": cid, "transactions": rows})
    assert r.status_code == 200 and r.json()["view"]["label"] == "steady" and "never changes" in r.json()["note"]
    assert client.post("/v1/cashflow", headers=A, json={"fin": FIN, "consent_id": cid, "transactions": rows}).status_code == 403
    dump = "\n".join(client.app.state.service.store.db.iterdump())
    assert "9137.5" not in dump and "Employer" not in dump                # nothing from the statement was stored
    _, after = consented_check(client, FIN)
    assert after["score"] == before["score"]                               # and the score did not move
    looked = client.get("/v1/me/record", headers=signed_in(client, FIN)).json()["who_has_looked"]
    assert any(h["event"] == "cashflow_viewed" for h in looked)            # the person sees it


def test_default_rates_have_a_range_and_never_rise_with_the_score():
    low, high = wilson(25, 100)
    assert low < 0.25 < high and high - low > 0.1
    rows = [(s, s < 40 if s % 3 else s < 60) for s in range(100) for _ in range(5)]
    rates = [g["default_rate"] for g in fit(rows)]
    assert rates == sorted(rates, reverse=True)
    with pytest.raises(ValueError):
        fit(rows[:50])


def test_a_lender_calibrates_default_rates_on_its_own_loans_and_gets_a_suggested_limit(client):
    _, before = consented_check(client, FIN)
    assert before["default_rate"]["checked_in_ethiopia"] is False and "band" in before["default_rate"]["measured_on"]
    assert before["suggested_limit"]["amount"] > 0 and "never refuses" in before["suggested_limit"]["note"]
    outcomes = [[s, int(s < 50)] for s in range(100) for _ in range(3)]
    assert client.post("/v1/lender/calibration", headers=B, json={"outcomes": outcomes[:10]}).status_code == 400
    assert client.post("/v1/lender/calibration", headers=B, json={"outcomes": outcomes}).json()["people"] == 300
    _, after = consented_check(client, FIN)
    assert after["default_rate"]["checked_in_ethiopia"] is True and after["default_rate"]["default_rate"] == 0.0
    assert after["score"] == before["score"]


def test_the_suggested_limit_grows_with_repayment_and_is_cut_to_what_income_can_carry():
    assert limits.suggest(False, None, 0)["amount"] == limits.STARTER_AMOUNT
    assert limits.suggest(True, "strong", 5000)["amount"] == 10000
    assert limits.suggest(True, "weak", 5000)["amount"] == 5000
    cut = limits.suggest(True, "strong", 5000, affordable_instalment=700, months=6)
    assert cut["amount"] == 4200 and len(cut["basis"]) == 2


def _decoded(credential):
    token, *ds = credential.split("~")
    parts = [jose.b64url_decode(p) for p in token.split(".")[:2]] + [jose.b64url_decode(d) for d in ds if d]
    return b" ".join(parts).decode(errors="replace")


def test_a_signed_record_shows_only_what_the_person_chooses_and_cannot_be_altered(client):
    me = signed_in(client, FIN)
    issued = client.post("/v1/me/credential", headers=me, json={"language": "en"}).json()
    full = issued["credential"]
    assert FIN not in _decoded(full)                                       # no Fayda number inside
    key = client.get("/.well-known/jwt-vc-issuer").json()["jwks"]["keys"][0]
    only_band = vc.present(full, {"band"})
    offline = vc.verify(only_band, key, fin=FIN)                           # a lender can check it without asking
    assert offline["valid"] and offline["facts"] == {"band": "strong"} and offline["holder_matches_fin"]
    assert not vc.verify(only_band, key, fin="100000000002")["valid"]      # it is not someone else's record
    forged = full.split("~")[0] + "~" + vc._disclosure("score", 99) + "~"
    assert not vc.verify(forged, key)["valid"]                             # an added fact is caught
    assert vc.verify(only_band, key, now=time.time() + 31 * 86400)["problems"] == ["The record has expired."]
    r = client.post("/v1/credentials/verify", headers=B, json={"presentation": only_band, "fin": FIN}).json()
    assert r["valid"]
    looked = client.get("/v1/me/record", headers=me).json()["who_has_looked"]
    assert any(h["event"] == "record_verified" for h in looked)            # the person sees who checked it
    assert client.post(f"/v1/me/credentials/{issued['jti']}/stop", headers=me).json()["stopped"]
    again = client.post("/v1/credentials/verify", headers=B, json={"presentation": only_band}).json()
    assert not again["valid"] and any("stopped" in p for p in again["problems"])
    assert client.get("/v1/me/credentials", headers=me).json()[0]["stopped"]


def test_a_wallet_receives_the_record_through_openid4vci_and_must_sign_when_showing_it(client):
    me = signed_in(client, FIN)
    offer = client.post("/v1/me/credential-offer", headers=me).json()
    assert offer["qr_svg"].startswith("<svg") and len(offer["pin"]) == 6
    o = json.loads(parse_qs(urlparse(offer["offer_uri"]).query)["credential_offer"][0])
    meta = client.get("/.well-known/openid-credential-issuer").json()
    assert o["credential_issuer"] == meta["credential_issuer"] and "FINlineRecord" in meta["credential_configurations_supported"]
    code = o["grants"]["urn:ietf:params:oauth:grant-type:pre-authorized_code"]["pre-authorized_code"]
    grant = {"grant_type": "urn:ietf:params:oauth:grant-type:pre-authorized_code", "pre-authorized_code": code}
    wrong = "000000" if offer["pin"] != "000000" else "111111"
    assert client.post("/token", data={**grant, "tx_code": wrong}).status_code == 400
    tok = client.post("/token", data={**grant, "tx_code": offer["pin"]}).json()
    assert client.post("/token", data={**grant, "tx_code": offer["pin"]}).status_code == 400   # one use only
    wallet = ec.generate_private_key(ec.SECP256R1())

    def proof(nonce):
        return jose.sign({"aud": meta["credential_issuer"], "iat": int(time.time()), "nonce": nonce}, wallet,
                         {"typ": "openid4vci-proof+jwt", "jwk": jose.public_jwk(wallet)})

    auth = {"Authorization": f"Bearer {tok['access_token']}"}
    assert client.post("/credential", headers=auth, json={"proof": {"proof_type": "jwt", "jwt": proof("old")}}).status_code == 400
    got = client.post("/credential", headers=auth, json={"credential_configuration_id": "FINlineRecord",
                                                          "proofs": {"jwt": [proof(tok["c_nonce"])]}})
    assert got.status_code == 200
    cred = got.json()["credentials"][0]["credential"]
    key = client.get("/.well-known/jwt-vc-issuer").json()["jwks"]["keys"][0]
    assert not vc.verify(vc.present(cred, {"band"}), key)["valid"]        # a wallet record must be signed when shown
    shown = vc.present(cred, {"band", "score"}, holder_key=wallet, audience="lender-b", nonce="n-123")
    ok = vc.verify(shown, key, fin=FIN, audience="lender-b", nonce="n-123")
    assert ok["valid"] and ok["key_binding"] == "verified" and set(ok["facts"]) == {"band", "score"}
    thief = ec.generate_private_key(ec.SECP256R1())
    assert not vc.verify(vc.present(cred, {"band"}, holder_key=thief, audience="lender-b"), key)["valid"]
    assert not vc.verify(shown, key, audience="lender-a", nonce="n-123")["valid"]   # made for another lender
    assert client.post("/credential", headers=auth, json={"proofs": {"jwt": [proof(tok["c_nonce"])]}}).status_code == 401
    nonce = client.post("/nonce").json()["c_nonce"]                         # the newer nonce endpoint works too
    assert vc.check_proof(proof(nonce), meta["credential_issuer"], client.app.state.records.use_nonce) == jose.public_jwk(wallet)


def test_three_wrong_wallet_pins_end_the_offer(client):
    me = signed_in(client, FIN)
    offer = client.post("/v1/me/credential-offer", headers=me).json()
    code = parse_qs(urlparse(offer["offer_uri"]).query)["credential_offer"][0]
    code = json.loads(code)["grants"]["urn:ietf:params:oauth:grant-type:pre-authorized_code"]["pre-authorized_code"]
    grant = {"grant_type": "urn:ietf:params:oauth:grant-type:pre-authorized_code", "pre-authorized_code": code}
    wrong = "000000" if offer["pin"] != "000000" else "111111"
    for _ in range(3):
        assert client.post("/token", data={**grant, "tx_code": wrong}).status_code == 400
    assert client.post("/token", data={**grant, "tx_code": offer["pin"]}).status_code == 400


def _jwe(plaintext: str, pub) -> str:
    """Encrypt as eSignet v1.8 does for registered clients: RSA-OAEP-256 for the key, A128GCM for the content."""
    import os as _os
    from cryptography.hazmat.primitives import hashes as _h
    from cryptography.hazmat.primitives.asymmetric import padding as _p
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    header = jose.b64url(json.dumps({"alg": "RSA-OAEP-256", "enc": "A128GCM", "cty": "JWT"}).encode())
    cek, iv = _os.urandom(16), _os.urandom(12)
    ek = pub.encrypt(cek, _p.OAEP(mgf=_p.MGF1(algorithm=_h.SHA256()), algorithm=_h.SHA256(), label=None))
    sealed = AESGCM(cek).encrypt(iv, plaintext.encode(), header.encode("ascii"))
    return ".".join((header, jose.b64url(ek), jose.b64url(iv), jose.b64url(sealed[:-16]), jose.b64url(sealed[-16:])))


class FakeESignet:
    """Fayda's eSignet, as far as this service sees it: discovery, keys, token and user-info."""

    base = "https://esignet.fayda.example"

    def __init__(self, fin=FIN):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.rp_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)   # FINline's registered key
        self.fin, self.codes, self.mode = fin, {}, "ok"

    def settings(self):
        pem = self.rp_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()).decode()
        return ESignetSettings(self.base, "finline-client", pem, "http://testserver/v1/me/fayda/callback")

    def authorize(self, location):
        """What Fayda's page does once the person has proved who they are."""
        q = parse_qs(urlparse(location).query)
        code = _secrets.token_urlsafe(8)
        self.codes[code] = (q["nonce"][0], q["code_challenge"][0])
        return code, q["state"][0]

    def handler(self, request):
        url, b = str(request.url), self.base
        if url.endswith("/.well-known/openid-configuration"):
            return httpx.Response(200, json={"issuer": b, "authorization_endpoint": b + "/authorize",
                                             "token_endpoint": b + "/v1/esignet/oauth/v2/token",
                                             "userinfo_endpoint": b + "/v1/esignet/oidc/userinfo",
                                             "jwks_uri": b + "/v1/esignet/oauth/.well-known/jwks.json"})
        if url.endswith("jwks.json"):
            return httpx.Response(200, json={"keys": [{**jose.public_jwk(self.key), "kid": "fayda-1", "use": "sig"}]})
        if url.endswith("/token"):
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            try:
                jose.verify(form["client_assertion"], self.rp_key.public_key(), algs=("RS256",))
                nonce, challenge = self.codes.pop(form["code"])
            except (jose.JoseError, KeyError):
                return httpx.Response(401, json={"error": "invalid_client"})
            if jose.b64url(hashlib.sha256(form["code_verifier"].encode()).digest()) != challenge:
                return httpx.Response(400, json={"error": "invalid_grant"})
            now = int(time.time())
            signer = rsa.generate_private_key(public_exponent=65537, key_size=2048) if self.mode == "forged" else self.key
            idt = jose.sign({"iss": b, "aud": "finline-client", "sub": "psut-123", "iat": now, "exp": now + 300,
                             "nonce": "other" if self.mode == "wrong_nonce" else nonce}, signer,
                            {"kid": "fayda-1", **({"alg": "PS256"} if getattr(self, "pss", False) else {})})
            return httpx.Response(200, json={"id_token": idt, "access_token": "at-1", "token_type": "Bearer"})
        if url.endswith("/userinfo"):
            if request.headers.get("authorization") != "Bearer at-1":
                return httpx.Response(401)
            if self.mode == "encrypted":
                return httpx.Response(200, text="a.b.c.d.e", headers={"content-type": "application/jwt"})
            claims = {"sub": "psut-123", "name#en": "Made Up Person", "name#am": "ሙከራ ሰው", "birthdate": "1990-01-01"}
            if self.mode != "no_fin":
                claims["individual_id"] = self.fin
            signed = jose.sign(claims, self.key, {"kid": "fayda-1"})
            if getattr(self, "enc_pub", None) is not None:   # v1.8: a JWE around the signed JWT
                signed = _jwe(signed, self.enc_pub)
            return httpx.Response(200, text=signed, headers={"content-type": "application/jwt"})
        return httpx.Response(404)


def test_sign_in_with_fayda_then_agree_to_a_request_without_a_second_code():
    fake = FakeESignet()
    c = TestClient(create_app(demo=True, secret="s", esignet=ESignet(fake.settings(), transport=httpx.MockTransport(fake.handler))))
    assert c.get("/health").json()["fayda_sign_in"]
    start = c.get("/v1/me/fayda/start", follow_redirects=False)
    loc = start.headers["location"]
    q = parse_qs(urlparse(loc).query)
    assert start.status_code == 302 and loc.startswith(fake.base + "/authorize?")
    assert q["code_challenge_method"] == ["S256"] and "individual_id" in q["claims"][0]
    code, state = fake.authorize(loc)
    back = c.get(f"/v1/me/fayda/callback?code={code}&state={state}", follow_redirects=False)
    assert back.headers["location"].startswith("/me#ticket=")
    ticket = back.headers["location"].split("ticket=", 1)[1]
    tok = c.post("/v1/me/session/ticket", json={"ticket": ticket}).json()
    assert tok["method"] == "fayda_sign_in"
    assert c.post("/v1/me/session/ticket", json={"ticket": ticket}).status_code == 401     # one use
    me = {"Authorization": f"Bearer {tok['token']}"}
    assert c.get("/v1/me/record", headers=me).json()["score"] is not None
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    assert c.post(f"/v1/me/consents/{r['consent_id']}/confirm", headers=me, json={}).json()["status"] == "active"
    assert c.get(f"/v1/me/fayda/callback?code={code}&state={state}", follow_redirects=False).headers["location"] == "/me#fayda=failed"
    plain = signed_in(c, FIN)                                                  # signed in with a code, not Fayda's page
    r2 = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Second loan"}).json()
    assert c.post(f"/v1/me/consents/{r2['consent_id']}/confirm", headers=plain, json={}).status_code == 401


def test_sign_in_with_fayda_refuses_anything_it_cannot_check():
    fake = FakeESignet()
    c = TestClient(create_app(demo=True, secret="s", esignet=ESignet(fake.settings(), transport=httpx.MockTransport(fake.handler))))
    for mode in ("forged", "wrong_nonce", "no_fin", "encrypted"):
        fake.mode = mode
        code, state = fake.authorize(c.get("/v1/me/fayda/start", follow_redirects=False).headers["location"])
        assert c.get(f"/v1/me/fayda/callback?code={code}&state={state}", follow_redirects=False).headers["location"].startswith("/me#fayda=failed"), mode
    assert TestClient(create_app(demo=True, secret="s")).get("/v1/me/fayda/start", follow_redirects=False).status_code == 404
    with pytest.raises(ValueError):
        ESignet(ESignetSettings("http://esignet.example", "c", fake.settings().private_key_pem, "x"))   # https only


def test_every_phone_menu_screen_fits_a_basic_phone_in_each_language():
    from finline.i18n import fit_screen, screen_limit, sms_parts
    assert screen_limit("Bank B asks") == 182 and screen_limit("ባንክ") == 80          # one Ge'ez letter halves the room
    assert sms_parts("a" * 160) == 1 and sms_parts("a" * 161) == 2 and sms_parts("ሀ" * 70) == 1 and sms_parts("ሀ" * 71) == 2
    long_lender = InMemoryLender("lender-cbe", "Commercial Bank of Ethiopia, Addis Ababa main branch")
    app = create_app(demo=True, secret="s", lenders=[long_lender], lender_keys={"cbe": "lender-cbe"})
    c = TestClient(app)
    for lang in ("en", "am"):
        menu = lambda text, fin=FIN: c.post("/ussd", json={**MENU, "fin": fin, "text": text, "language": lang}).json()["reply"]
        other = "100000000002" if lang == "en" else "100000000003"
        screens = [menu("", other)]                                                         # nobody is asking
        c.post("/v1/consents", headers={"X-Lender-Key": "cbe"},
               json={"fin": other, "purpose": "Working capital loan for a small shop selling household goods " * 2})
        screens += [menu("", other), menu("1", other), menu("1*000000", other), menu("8", other), menu("9", other),
                    menu("0", other)]
        for screen in screens:
            shown = screen[4:]                                                              # after CON / END
            assert len(shown) <= screen_limit(shown), (lang, len(shown), shown)
        assert "..." in screens[1]                                                          # the long purpose was cut to fit


# ================================================================ added with version 0.12: pilot-ready limits and complaints
from finline import deadlines
from finline.score import PointsTable, load_model


def test_a_short_record_is_scored_by_the_one_payment_model_and_marked():
    identity = MockFayda()
    s = FinlineService(ConsentStore(), identity, "secret", challenger=load_model("v2"))
    one = Loan("T1", "lender-a", 1500.0, TODAY - timedelta(days=60),
               (Instalment(TODAY - timedelta(days=30), 1500.0, TODAY - timedelta(days=31)),))   # one telebirr-style loan
    s.register_lender(InMemoryLender("lender-a", "A", {FIN: [one]}))
    s.register_lender(InMemoryLender("lender-b", "B"))
    assert not PointsTable().score([one], TODAY).usable                     # too short for the main score
    out = s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY)
    assert out.thin_file and out.result.usable and out.result.model == s.thin_file_model.name
    s.thin_file_model = None
    assert not s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY).result.usable


def test_one_consent_allows_a_few_checks_not_a_month_of_watching(svc):
    s, identity = svc
    c = give_consent(s, identity)
    for _ in range(s.MAX_CHECKS_PER_CONSENT):
        s.check(FIN, "lender-b", c.id, as_of=TODAY)
    with pytest.raises(FinlineError) as e:
        s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert e.value.code == "consent_used_up"
    assert s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY).result.usable   # a new consent works


def test_a_pilot_can_cap_its_people_and_its_checks(svc):
    s, identity = svc
    s.MAX_PEOPLE_PER_LENDER, s.MAX_CHECKS_PER_LENDER_30_DAYS = 1, 2
    give_consent(s, identity)
    with pytest.raises(FinlineError) as e:
        s.request_consent("100000000002", "lender-b", "Loan application", 7)
    assert e.value.code == "pilot_full"
    for _ in range(2):                                                       # the same person can come back
        s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY)
    with pytest.raises(FinlineError) as e:
        s.check(FIN, "lender-b", give_consent(s, identity).id, as_of=TODAY)
    assert e.value.code == "too_many"


def test_deadlines_follow_the_national_banks_rules_and_skip_ethiopian_holidays():
    opened = datetime(2027, 1, 4, 6, 0, tzinfo=timezone.utc)                # a Monday morning in Addis Ababa
    assert deadlines.answer_by(opened, "record_dispute") == date(2027, 1, 12)   # 5 working days (CRB/02/2019 Art. 9.2)
    assert deadlines.answer_by(opened, "complaint") == date(2027, 1, 20)        # 10 working days; Genna and Timket skipped
    deadlines.configure("2027-01-20")                                       # a moving holiday, announced for the year
    try:
        assert deadlines.answer_by(opened, "complaint") == date(2027, 1, 21)
    finally:
        deadlines.configure("")
    assert date(2027, 9, 12) in deadlines.fixed_holidays(2027)              # Enkutatash moves before a leap year
    assert deadlines.within("record_dispute") == "within 5 working days"


def test_a_clean_repayment_counts_for_ten_years_and_a_bad_one_is_forgotten_after_five():
    clean_old = loan("CLEAN", 7 * 365)                                       # repaid on time seven years ago
    late_old = loan("LATE", 7 * 365, late=(45, 45))
    kept, note = policy.apply([clean_old, late_old], TODAY)
    assert [l.loan_id for l in kept] == ["CLEAN"] and note["forgotten"] == 1
    assert policy.apply([loan("ANCIENT", 11 * 365)], TODAY)[1]["forgotten"] == 1


def test_a_person_complains_and_gets_a_case_number_and_an_answer_date():
    c = TestClient(create_app(demo=True, secret="s"))
    me = signed_in(c, FIN)
    about_lender = c.post("/v1/me/complaints", headers=me, json={"note": "The officer was rude", "lender_id": "lender-b"}).json()
    assert "10 working days" in about_lender["next_step"] and about_lender["answer_by"]
    queue = c.get("/v1/cases/queue/lender", headers=B).json()
    assert [q["id"] for q in queue] == [about_lender["case_id"]] and queue[0]["overdue"] is False
    assert c.get("/v1/cases/queue/lender", headers=A).json() == []           # another lender cannot see it
    about_us = c.post("/v1/me/complaints", headers=me, json={"note": "The menu was confusing"}).json()
    assert about_us["case_id"] in [q["id"] for q in c.get("/v1/cases/queue/finline_support", headers=OPS).json()]
    assert c.post("/v1/me/complaints", headers=me, json={"note": "xyz", "lender_id": "nobody"}).status_code == 400



# ================================================================ added with version 0.13: alerts, and files that stay with the lender
import os

from finline.connector_server import FileSource, create_connector_app, publish as publish_list


def _overdue_elsewhere(fin=FIN):
    opened = date.today() - timedelta(days=120)
    inst = (Instalment(opened + timedelta(days=30), 1000.0, opened + timedelta(days=30)),
            Instalment(opened + timedelta(days=60), 1000.0, None))              # about 60 days overdue now
    return InMemoryLender("lender-c", "Lender C", {fin: [Loan("C9", "lender-c", 2000.0, opened, inst)]})


def test_alert_consents_are_on_in_the_demo_and_off_for_real_people_unless_switched_on():
    assert TestClient(create_app(demo=True, secret="s")).get("/health").json()["alert_consents"] is True
    assert TestClient(create_app(demo=False, secret="s")).get("/health").json()["alert_consents"] is False
    c = TestClient(create_app(demo=True, secret="s", alert_consents=False))
    r = c.post("/v1/consents", headers=A, json={"fin": FIN, "purpose": "Alerts on my loan", "days": 365, "kind": "alerts"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "alerts_off"
    assert c.post("/v1/consents", headers=A, json={"fin": FIN, "purpose": "Loan", "days": 60}).status_code == 400   # applications: 30 days


def test_an_existing_lender_gets_yes_no_alerts_under_a_separate_consent_and_the_person_sees_them():
    c = TestClient(create_app(demo=True, secret="s", alert_consents=True, lenders=[_overdue_elsewhere()]))
    stranger = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Alerts", "days": 365, "kind": "alerts"})
    assert stranger.status_code == 403 and stranger.json()["detail"]["code"] == "not_a_customer"   # Bank B does not lend to them
    r = c.post("/v1/consents", headers=A, json={"fin": FIN, "purpose": "Alerts on my loan", "days": 365, "kind": "alerts"}).json()
    screen = c.post("/ussd", json={**MENU, "text": "", "language": "am"}).json()["reply"][4:]
    assert "12" in screen and len(screen) <= 80                                  # fits a basic phone, in Amharic
    assert c.post("/ussd", json={**MENU, "text": "1*" + r["demo_code"]}).json()["reply"].startswith("END Agreed")
    check = c.post("/v1/checks", headers=A, json={"fin": FIN, "consent_id": r["consent_id"]})
    assert check.status_code == 403 and check.json()["detail"]["code"] == "wrong_consent"   # alerts never give a score
    out = c.post("/v1/lender/alerts/check", headers=A, json={"fin": FIN, "consent_id": r["consent_id"]}).json()
    assert [a["code"] for a in out["alerts_now"]] == ["LATE_ELSEWHERE_30"] and out["new_since_last_check"]
    assert "score" not in out and "loans" not in out
    again = c.post("/v1/lender/alerts/check", headers=A, json={"fin": FIN, "consent_id": r["consent_id"]})
    assert again.status_code == 429                                              # once a day at most
    me = signed_in(c, FIN)
    assert any(h["event"] == "alert_checked" for h in c.get("/v1/me/record", headers=me).json()["who_has_looked"])
    listed = [x for x in c.get("/v1/me/consents", headers=me).json() if x["kind"] == "alerts"]
    assert listed and listed[0]["months"] == 12 and listed[0]["can_withdraw"]
    app_consent, _ = consented_check(c, FIN)
    wrong = c.post("/v1/lender/alerts/check", headers=B, json={"fin": FIN, "consent_id": app_consent})
    assert wrong.status_code == 403 and wrong.json()["detail"]["code"] == "wrong_consent"


DAILY = ("fin,loan_id,principal,opened,due,amount,paid\n"
         "100000000001,M1,3000,2026-03-01,2026-04-01,1500,2026-04-01\n"
         "100000000001,M1,3000,2026-03-01,2026-05-01,1500,2026-05-02\n"
         "100000000002,M2,1000,2026-06-01,2026-07-01,1000,2026-07-01\n")


def test_the_lender_connector_answers_one_person_at_a_time_from_a_file_that_stays_with_the_lender(tmp_path):
    path = tmp_path / "daily.csv"
    path.write_text(DAILY)
    source = FileSource(path, "mfi-c")
    key = "k" * 32
    c = TestClient(create_connector_app(source, key))
    auth = {"Authorization": f"Bearer {key}"}
    assert c.post("/records", json={"fin": FIN}).status_code == 401
    got = [Loan.from_dict({**d, "lender_id": "mfi-c"}) for d in c.post("/records", headers=auth, json={"fin": FIN}).json()["loans"]]
    assert got == CsvLender("mfi-c", "mfi-c", path).fetch(FIN)                  # the same answer a live lender gives
    assert c.post("/records", headers=auth, json={"fin": "100000000009"}).json() == {"loans": []}
    assert c.post("/records", headers=auth, json={"fin": "12"}).status_code == 422
    path.write_text(DAILY + "100000000009,N1,500,2026-08-01,2026-09-01,500,2026-09-01\n")
    os.utime(path, (time.time() + 5, time.time() + 5))
    assert len(c.post("/records", headers=auth, json={"fin": "100000000009"}).json()["loans"]) == 1   # tonight's file
    path.write_text("not,a,daily,file\n")
    os.utime(path, (time.time() + 10, time.time() + 10))
    assert len(c.post("/records", headers=auth, json={"fin": FIN}).json()["loans"]) == 1             # a broken file keeps the last good one
    with pytest.raises(ValueError):
        create_connector_app(source, "short")


def test_the_connector_sends_the_customer_list_and_takes_off_people_who_left(tmp_path):
    path = tmp_path / "daily.csv"
    path.write_text(DAILY)
    sent = []
    transport = httpx.MockTransport(lambda req: (sent.append(json.loads(req.content)), httpx.Response(200, json={}))[1])
    source = FileSource(path, "mfi-c")
    published = publish_list(source, "https://finline.example.et", "manager-key", set(), transport=transport)
    assert sent[-1] == {"fins": ["100000000001", "100000000002"], "remove": []}
    path.write_text(DAILY.split("100000000002")[0])
    os.utime(path, (time.time() + 5, time.time() + 5))
    source.refresh()
    publish_list(source, "https://finline.example.et", "manager-key", published, transport=transport)
    assert sent[-1] == {"fins": [], "remove": ["100000000002"]}


def test_real_use_refuses_a_daily_file_held_by_the_service(tmp_path):
    csv_path = tmp_path / "bank.csv"
    csv_path.write_text(DAILY)
    cfg = tmp_path / "lenders.json"
    cfg.write_text(json.dumps([{"id": "bank-y", "name": "Bank Y", "kind": "file", "path": str(csv_path)}]))
    env = {"FINLINE_SECRET": "s" * 32, "FINLINE_DB": str(tmp_path / "x.db"), "FINLINE_DEMO": "0",
           "FINLINE_LENDERS": str(cfg)}
    with pytest.raises(RuntimeError) as e:
        Settings.from_env(env)
    assert "connector_server" in str(e.value)



# ================================================================ added with version 0.14: models built for national scale
from finline import cashflow_score, logit
from finline.network import Network, RingIndex


def test_a_running_ledger_gives_the_same_cash_flow_facts_as_a_whole_statement():
    rows = wallet_statement()
    stream = cashflow.Stream()
    for t in sorted(cashflow.parse(rows), key=lambda t: t.day):
        stream.add("p1", t)                                                  # one step per transaction, as a wallet would
    assert stream.facts("p1", TODAY) == cashflow.facts(cashflow.parse(rows), TODAY)
    book = stream.books["p1"]
    with pytest.raises(ValueError):
        book.add(cashflow.Txn(TODAY - timedelta(days=400), 5.0))            # out of order is refused
    book.prune(TODAY + timedelta(days=400))
    assert book.months == {}                                                 # memory stays fixed per person


def test_the_cash_flow_score_rewards_steady_money_and_says_why():
    model = cashflow_score.CashflowPoints()
    steady = model.score(cashflow.facts(cashflow.parse(wallet_statement()), TODAY))
    uneven = model.score(cashflow.facts(cashflow.parse(wallet_statement(steady=False)), TODAY))
    assert steady["usable"] and steady["score"] > uneven["score"] and steady["reasons"]
    assert "never changes the repayment score" in steady["note"]
    assert not model.score(cashflow.facts(cashflow.parse(wallet_statement(months=1)), TODAY))["usable"]


def test_a_lender_gets_the_cash_flow_score_with_the_view(client):
    cid, _ = consented_check(client, FIN)
    out = client.post("/v1/cashflow", headers=B, json={"fin": FIN, "consent_id": cid, "transactions": wallet_statement()}).json()
    assert out["cashflow_score"]["usable"] and out["cashflow_score"]["model"] == "cashflow-points-v1"


def test_a_cash_flow_scorecard_can_be_fitted_on_outcomes_and_separates_repayers():
    pytest.importorskip("numpy")
    data = cashflow_score.make_statements(1600, TODAY, seed=8)
    train, test = data[:1200], data[1200:]
    model = cashflow_score.train([(rows, TODAY, y) for rows, y in train], checked_on_real_data=False)
    fitted = cashflow_score.FittedCashflow(model)
    scored = [(fitted.score(cashflow.facts(cashflow.parse(rows), TODAY)), y) for rows, y in test]
    scored = [(s["score"], y) for s, y in scored if s["usable"]]
    assert logit.auc([s for s, _ in scored], [y for _, y in scored]) > 0.65   # made-up data: checks the method only
    assert "made-up" in fitted.score(cashflow.facts(cashflow.parse(test[0][0]), TODAY))["note"]


def test_the_ring_index_finds_the_same_groups_as_the_full_search(tmp_path):
    import random
    rng = random.Random(4)
    n = Network(Database(str(tmp_path / "net.db")), "secret")
    for i in range(400):
        n.observe(f"p{i}", device_id=f"d{rng.randrange(260)}", phone=f"+2519{rng.randrange(300):08d}")
    n.report_fraud("p7", "lender-a", "used a forged document")
    index = n._index_up_to_date()
    for p in (f"p{i}" for i in range(0, 400, 37)):
        group = n.ring(p)
        if len(group) < 300:                                                 # the old search stops at 300
            assert index.group(p)[0] == len(group)
            assert index.group(p)[1] == sum(1 for q in group if n.is_reported(q))
    other = Network(n.db, "secret")                                          # a second server process
    other._index_up_to_date()
    n.observe("p999", device_id="d1")
    assert other._index_up_to_date().group("p999")[0] == index.group("p999")[0] > 1   # it sees links others add


def test_a_ring_model_learns_from_lenders_fraud_reports():
    pytest.importorskip("numpy")
    import random
    rng = random.Random(9)
    n = Network(Database(), "secret")
    for g in range(12):                                                      # twelve fraud rings: many people, few phones
        for i in range(8):
            n.observe(f"ring{g}-{i}", device_id=f"rd{g}-{i % 2}", phone=f"+2519{g:03d}{i % 2:05d}")
            if rng.random() < 0.7:
                n.report_fraud(f"ring{g}-{i}", "lender-a", "fake application")
    for i in range(300):                                                     # ordinary people, a few sharing a family phone
        n.observe(f"u{i}", device_id=f"ud{i // 2}")
    n.ring_model = n.train_ring_model()
    risk = lambda p: logit.predict(n.ring_model, n.ring_features(p))
    assert risk("ring3-1") > 0.5 > risk("u10")
    codes = [s.code for s in n.signals("ring3-1")]
    assert "RING_RISK" in codes and "RING_RISK" not in [s.code for s in n.signals("u10")]


def test_every_model_keeps_up_with_national_volume():
    from finline.bench import scale_run
    out = scale_run(people=300)
    assert all(v > 0 for v in out["per_core_per_second"].values())
    assert set(out["cores_at_peak_for"]) == {"1_billion_transactions_a_day", "100_million_cash_flow_scores_a_day",
                                             "100_million_repayment_scores_a_day", "100_million_ring_checks_a_day"}



# ================================================================ added with version 0.15: languages the way telebirr does it
from finline import i18n as _i18n


def test_a_first_time_caller_picks_a_language_once_and_it_is_kept():
    c = TestClient(create_app(demo=True, secret="s"))
    first = {"sessionId": "f1", "phoneNumber": "+251900000001", "fin": "100000000003"}       # no language from the gateway
    menu = c.post("/ussd", json={**first, "text": ""}).json()["reply"]
    assert menu == "CON " + _i18n.LANGUAGE_MENU and "አማርኛ" in menu and "Afaan Oromoo" in menu and len(menu[4:]) <= 80
    home = c.post("/ussd", json={**first, "text": "1"}).json()["reply"]                    # 1 = Amharic
    assert "ፊንላይን" in home and "7. ቋንቋ" in home
    later = lambda n: {**first, "sessionId": f"f{n}"}                                        # each call is a new session
    assert "ፊንላይን" in c.post("/ussd", json={**later(2), "text": ""}).json()["reply"]      # remembered next time
    saved = c.post("/ussd", json={**later(3), "text": "7*5"}).json()["reply"]              # 7 = change language, 5 = English
    assert saved == "END Your language is saved."
    assert "7. Language" in c.post("/ussd", json={**later(4), "text": ""}).json()["reply"]
    assert c.post("/ussd", json={**first, "text": "1*7*5"}).json()["reply"] == "END Your language is saved."   # same session, every key so far


def test_the_refusal_notice_comes_in_the_persons_own_language(client):
    cid, _ = consented_check(client, FIN)
    me = signed_in(client, FIN)
    assert client.post("/v1/me/language", headers=me, json={"language": "am"}).json() == {"language": "am"}
    assert client.get("/v1/me/record", headers=me).json()["language"] == "am"
    d = client.post(f"/v1/consents/{cid}/decision", headers=B, json={"approved": False}).json()
    assert d["notice_for_the_person"]["language"] == "am" and d["notice_for_the_person"]["text"] == d["notice"]["am"]
    assert client.post("/v1/me/language", headers=me, json={"language": "xx"}).status_code == 400


def test_a_native_speaker_fills_in_a_sheet_and_it_is_checked_before_use(tmp_path):
    import csv, io
    sheet = list(csv.DictReader(io.StringIO(_i18n.export_sheet("om"))))
    assert len(sheet) == len(_i18n.TEXT) and {"key", "english", "amharic_draft", "translation", "shown_on"} <= set(sheet[0])
    ask = next(r for r in sheet if r["key"] == "menu.ask")
    assert "phone screen" in ask["shown_on"] and "{lender}" in ask["keep_these_blanks"]

    def filled(rows):
        out = io.StringIO()
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        return out.getvalue()

    # placeholder text standing in for a translator's work; this test checks the checks, not a language
    try:
        lost_blank = filled([{**ask, "translation": "[om] asks about your record. 1. 2. 9."}])
        assert _i18n.import_sheet("om", lost_blank, tmp_path)["saved"] == 0               # {lender} and {purpose} were dropped
        too_long = filled([{**ask, "translation": "{lender} {purpose} " + "x" * 200 + "\n1.\n2.\n9."}])
        assert "lines" in _i18n.import_sheet("om", filled([{**ask, "translation": "{lender} {purpose} 1. 2. 9."}]), tmp_path)["problems"][0]
        assert "basic phone" in _i18n.import_sheet("om", too_long, tmp_path)["problems"][0]
        good = filled([{**ask, "translation": "[om] {lender} {purpose}\n1.\n2.\n9."}])
        out = _i18n.import_sheet("om", good, tmp_path)
        assert out["saved"] == 1 and (tmp_path / "om.json").exists()
        assert _i18n.t("menu.ask", "om", lender="Bank B", purpose="loan").startswith("[om] Bank B loan")
        assert len(_i18n.missing()["om"]) == len(_i18n.TEXT) - 1
    finally:
        for v in _i18n.TEXT.values():
            v.pop("om", None)


def test_machine_drafts_show_in_the_demo_only_and_an_approved_text_wins(tmp_path):
    import json as _j
    (tmp_path / "drafts").mkdir()
    # placeholder text standing in for a model's draft; this test checks the rules, not a language
    (tmp_path / "drafts" / "om.json").write_text(_j.dumps({
        "menu.no_request": {"text": "[om draft] no request\n8.\n9.\n0.", "back_to_english": "No request.", "usable": True},
        "menu.ask": {"text": "[om draft] lost its blanks\n1.\n2.\n9.", "usable": True},          # fails the checks
        "menu.agreed": {"text": "[om draft] agreed", "usable": False},                            # failed on Sol
    }), encoding="utf-8")
    saved = ({k: dict(v) for k, v in _i18n.DRAFTS.items()}, {k: dict(v) for k, v in _i18n.DRAFT_NOTES.items()})
    _i18n.DRAFTS.clear()
    _i18n.DRAFT_NOTES.clear()
    try:
        _i18n.load_translations(tmp_path)
        assert _i18n.DRAFTS["om"] == {"menu.no_request": "[om draft] no request\n8.\n9.\n0."}
        create_app(demo=True, secret="s")
        assert _i18n.t("menu.no_request", "om") == "[om draft] no request\n8.\n9.\n0."
        row = next(r for r in __import__("csv").DictReader(__import__("io").StringIO(_i18n.export_sheet("om")))
                   if r["key"] == "menu.no_request")
        assert row["machine_draft"] == "[om draft] no request\n8.\n9.\n0." and row["machine_draft_back_to_english"] == "No request."
        assert row["translation"] == ""                                   # a reviewer must still approve it
        c = TestClient(create_app(demo=False, secret="s"))
        assert _i18n.t("menu.no_request", "om") == _i18n.TEXT["menu.no_request"]["en"]   # real borrowers: English
        assert c.get("/v1/languages").json()["machine_drafts_shown"] is False
        _i18n.TEXT["menu.no_request"]["om"] = "[om approved] no request\n8.\n9.\n0."
        create_app(demo=True, secret="s")
        assert _i18n.t("menu.no_request", "om") == "[om approved] no request\n8.\n9.\n0."
        assert _i18n.drafts_waiting()["om"] == 0
    finally:
        _i18n.DRAFTS.clear()
        _i18n.DRAFTS.update(saved[0])
        _i18n.DRAFT_NOTES.clear()
        _i18n.DRAFT_NOTES.update(saved[1])
        _i18n.TEXT["menu.no_request"].pop("om", None)
        _i18n.show_drafts(False)


def test_the_shipped_machine_drafts_all_pass_the_checks():
    """The drafts in finline/translations/drafts/ were made by tools/translate/; only those that kept
    their meaning on the round trip are loaded, and each still passes FINline's own checks."""
    for lang in ("om", "ti", "so"):
        assert len(_i18n.DRAFTS.get(lang, {})) >= 50, lang
        for key, text in _i18n.DRAFTS[lang].items():
            assert _i18n.problem(key, text) is None, (lang, key)
            assert _i18n.DRAFT_NOTES[lang][key]["meaning_kept"] is True, (lang, key)


# ================================================================ added with version 0.16: one look for every screen
def test_every_screen_shares_one_look_and_only_those_files_are_served(client):
    for path in ("/", "/lender", "/me", "/connect"):
        html = client.get(path).text
        assert '/assets/finline.css' in html and 'aria-current="page"' in html, path
        assert f'href="{path}" aria-current="page"' in html, path            # the screen marks itself in the menu
    css = client.get("/assets/finline.css")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
    assert "Noto Sans Ethiopic" in css.text and "color-scheme: light" in css.text and "prefers-color-scheme: dark" not in css.text   # one light theme
    assert "gauge(" in client.get("/assets/finline.js").text
    assert client.get("/assets/mark.svg").headers["content-type"].startswith("image/svg")
    for bad in ("/assets/nothing.css", "/assets/..%2Fapi.py", "/assets/me.html"):
        assert client.get(bad).status_code == 404, bad
    assert "frame-ancestors 'none'" in client.get("/me").headers["content-security-policy"]


def test_a_persons_record_names_the_lenders_instead_of_showing_their_ids(client):
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    me = {"Authorization": "Bearer " + client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]}
    record = client.get("/v1/me/record", headers=me).json()
    assert record["loans"] and record["lender_names"]["lender-a"] == "Digital Lender A"
    assert set(record["lender_names"]) >= {l["lender_id"] for l in record["loans"]}


# ================================================================ added with version 0.17: the consent as a standard record
def test_a_consent_is_a_signed_record_anyone_can_check_and_its_status_stays_live(client):
    import json as _json
    from finline import jose
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application at Bank B",
                                                     "history_months": 24, "max_checks": 2}).json()
    assert r["history_months"] == 24 and r["max_checks"] == 2 and r["consent_record"].endswith("/record")
    assert "last 24 months, for up to 2 checks" in r["demo_message"]["en"] and "24" in r["demo_message"]["am"]
    waiting = client.get(r["consent_record"], headers=B).json()
    assert waiting["status"] == "pending" and waiting["record"]["consent_given"] is None
    assert client.post("/ussd", json={**MENU, "text": "1*" + r["demo_code"]}).json()["reply"].startswith("END Agreed")
    got = client.get(r["consent_record"], headers=B).json()
    rec = got["record"]
    assert got["status"] == "active" and rec["type"] == "finline-consent/1" and rec["recipient"]["id"] == "lender-b"
    assert rec["data"]["history_months"] == 24 and rec["use"]["max_checks"] == 2 and rec["purpose"]["code"] == "credit_application"
    assert rec["consent_given"]["method"] == "fayda_one_time_code" and FIN not in _json.dumps(rec)   # never the Fayda number
    jwk = client.get("/.well-known/jwt-vc-issuer").json()["jwks"]["keys"][0]
    header, offline = jose.verify(got["signed"], jwk, algs=("EdDSA",), typ="finline-consent+jwt")   # offline, with the public key
    assert offline == rec
    check = client.post("/v1/consent-records/verify", json={"signed": got["signed"]}).json()
    assert check["valid"] and check["status_now"] == "active"
    head, body, sig = got["signed"].split(".")
    forged = ".".join([head, jose.b64url(_json.dumps({**rec, "use": {"max_checks": 99}}).encode()), sig])
    assert client.post("/v1/consent-records/verify", json={"signed": forged}).json()["valid"] is False
    assert client.get(r["consent_record"], headers=A).status_code == 404          # another lender cannot fetch it
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    me = {"Authorization": "Bearer " + client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]}
    mine = client.get("/v1/me/consents?language=en", headers=me).json()
    line = next(c for c in mine if c["consent_id"] == r["consent_id"])
    assert line["scope_shown"] == "Loans from the last 24 months. Up to 2 checks." and line["max_checks"] == 2
    assert client.get(f"/v1/me/consents/{r['consent_id']}/record", headers=me).json()["record"] == rec
    client.post(f"/v1/me/consents/{r['consent_id']}/withdraw", headers=me)
    after = client.post("/v1/consent-records/verify", json={"signed": got["signed"]}).json()
    assert after["valid"] and after["status_now"] == "withdrawn"   # still genuinely signed, but no longer active


def test_a_check_is_held_to_what_the_consent_record_says(svc):
    s, identity = svc
    old_done = loan("OLD", opened_days_ago=5 * 365)                               # repaid long ago
    old_owed = Loan("OWED", "lender-a", 900.0, TODAY - timedelta(days=4 * 365),
                    (Instalment(TODAY - timedelta(days=4 * 365 - 30), 900.0, None),), status="written_off")
    s.lenders["lender-a"].add(FIN, old_done)
    s.lenders["lender-a"].add(FIN, old_owed)
    def checked(months, checks=1):
        c = s.request_consent(FIN, "lender-b", "Loan application", 7, history_months=months, max_checks=checks)
        c = s.confirm_consent(c.id, FIN, identity.peek_code(c.txn_id))
        return c, s.check(FIN, "lender-b", c.id, as_of=TODAY).result.facts
    c, short = checked(12)
    _, long = checked(60)
    assert long["loans_total"] == short["loans_total"] + 1                        # the loan repaid 5 years ago: only in 60
    assert short["worst_status"] == "written_off" == long["worst_status"]           # a debt still owed is never hidden
    seen = s.store.db.execute("SELECT detail FROM audit WHERE event = 'check' AND consent_id = ?", (c.id,)).fetchone()
    assert '"history_months": 12' in seen["detail"]
    with pytest.raises(FinlineError) as used_up:
        s.check(FIN, "lender-b", c.id, as_of=TODAY)
    assert used_up.value.code == "consent_used_up"
    from finline.consent_record import in_window
    assert not in_window(old_done, TODAY, 12) and in_window(old_done, TODAY, 60) and in_window(old_owed, TODAY, 12)
    for bad in ({"history_months": 3}, {"history_months": 61}, {"max_checks": 4}, {"identity_fields": ("photo",)}):
        with pytest.raises(FinlineError):
            s.request_consent(FIN, "lender-b", "Loan application", 7, **bad)


def test_a_lenders_form_is_filled_from_fayda_once_and_only_with_what_the_person_agreed(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application",
                                                     "identity_fields": ["name", "birthdate", "address"]}).json()
    assert r["identity_fields"] == ["name", "birthdate", "address"]
    assert "Fayda will also give them your full name, date of birth, address." in r["demo_message"]["en"]
    url = f"/v1/consents/{r['consent_id']}/identity"
    assert client.get(url, headers=B).json()["detail"]["code"] == "consent_inactive"     # not before the person agrees
    assert client.post("/ussd", json={**MENU, "text": "1*" + r["demo_code"]}).json()["reply"].startswith("END Agreed")
    got = client.get(url, headers=B).json()
    assert got["details"] == {"name": "Hirut Demo", "birthdate": "1991-03-14", "address": "Kirkos, Addis Ababa"}   # made up
    assert got["verified_by"] == "Fayda" and got["missing"] == [] and "gender" not in got["details"]
    again = client.get(url, headers=B)
    assert again.status_code == 410 and again.json()["detail"]["code"] == "details_gone"   # once only
    assert client.get(url, headers=A).status_code == 404                                   # never to another lender
    record = client.get(r["consent_record"], headers=B).json()["record"]
    assert record["data"]["identity_fields"] == ["name", "birthdate", "address"]
    otp = client.post("/v1/me/otp", json={"fin": FIN}).json()
    me = {"Authorization": "Bearer " + client.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]}
    given = [h for h in client.get("/v1/me/record", headers=me).json()["who_has_looked"] if h["event"] == "identity_given"]
    assert given and given[0]["detail"] == {"fields": ["address", "birthdate", "name"]}       # names of fields, never values
    plain = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    assert client.get(f"/v1/consents/{plain['consent_id']}/identity", headers=B).status_code == 404
    assert client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan", "identity_fields": ["photo"]}).status_code == 400
    w = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application", "identity_fields": ["name"]}).json()
    client.post("/ussd", json={**MENU, "text": "1*" + w["demo_code"]})
    client.post(f"/v1/me/consents/{w['consent_id']}/withdraw", headers=me)                    # withdrawn before collection
    assert client.get(f"/v1/consents/{w['consent_id']}/identity", headers=B).status_code == 403
    sealed = client.app.state.service.shares.db.execute("SELECT sealed FROM identity_shares WHERE consent_id = ?",
                                                        (w["consent_id"],)).fetchone()["sealed"]
    assert sealed is None                                                                     # its sealed copy is gone


def test_fayda_sign_in_asks_only_for_the_details_a_consent_names_and_fills_the_form():
    fake = FakeESignet()
    c = TestClient(create_app(demo=True, secret="s", esignet=ESignet(fake.settings(), transport=httpx.MockTransport(fake.handler))))
    plain_claims = parse_qs(urlparse(c.get("/v1/me/fayda/start", follow_redirects=False).headers["location"]).query)["claims"][0]
    assert "birthdate" not in plain_claims                                           # an ordinary sign-in asks for nothing extra
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application", "identity_fields": ["name", "birthdate"]}).json()
    loc = c.get(f"/v1/me/fayda/start?consent={r['consent_id']}", follow_redirects=False).headers["location"]
    wanted = json.loads(parse_qs(urlparse(loc).query)["claims"][0])["userinfo"]
    assert wanted["birthdate"] == {"essential": False} and wanted["name"] == {"essential": False}   # the person may refuse
    assert "address" not in wanted
    code, state = fake.authorize(loc)
    back = c.get(f"/v1/me/fayda/callback?code={code}&state={state}", follow_redirects=False).headers["location"]
    assert back.startswith("/me#ticket=") and back.endswith(f"&agree={r['consent_id']}")
    tok = c.post("/v1/me/session/ticket", json={"ticket": back.split("ticket=", 1)[1].split("&", 1)[0]}).json()["token"]
    me = {"Authorization": f"Bearer {tok}"}
    assert c.post(f"/v1/me/consents/{r['consent_id']}/confirm", headers=me, json={}).json()["status"] == "active"
    got = c.get(f"/v1/consents/{r['consent_id']}/identity", headers=B).json()
    assert got["details"] == {"name": "Made Up Person", "birthdate": "1990-01-01"} and got["source"] == "fayda_sign_in"


# ================================================================ added with version 0.18: wider data and several servers
def test_regular_payments_come_only_with_consent_inside_the_window_and_never_change_the_score(client):
    def run(fin, payments, months=36):
        r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application", "history_months": months,
                                                         "regular_payments": payments}).json()
        assert client.post("/ussd", json={**MENU, "fin": fin, "text": "1*" + r["demo_code"]}).json()["reply"].startswith("END Agreed")
        return r, client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"]}).json()
    r, with_p = run(FIN, True)
    assert r["regular_payments"] and "regular payments, such as bills, rent and Equb" in r["demo_message"]["en"]
    assert "regular_payments" in client.get(r["consent_record"], headers=B).json()["record"]["data"]["categories"]
    _, without = run(FIN, False)
    assert without["regular_payments"] is None                                       # not asked without consent
    assert (with_p["score"], with_p["band"]) == (without["score"], without["band"])   # beside the score, never in it
    power = next(k for k in with_p["regular_payments"]["kinds"] if k["kind"] == "electricity")
    assert power["due"] == power["on_time"] == 18 and power["providers"] == ["City Power (made up)"]
    _, thin = run("100000000005", True)                                             # no loans anywhere
    assert thin["usable"] is False and thin["regular_payments"]["on_time_share"] == 1.0
    assert {k["kind"] for k in thin["regular_payments"]["kinds"]} == {"electricity", "equb"}
    _, late = run("100000000003", True)
    late_power = next(k for k in late["regular_payments"]["kinds"] if k["kind"] == "electricity")
    assert late_power["unpaid"] == 1 and late_power["late"] == 3 and "1 unpaid" in late_power["text"]
    _, short = run(FIN, True, months=12)                                            # the window applies to payments too
    assert next(k for k in short["regular_payments"]["kinds"] if k["kind"] == "electricity")["due"] == 12
    alerts = client.post("/v1/consents", headers=A, json={"fin": FIN, "purpose": "Alerts", "days": 365, "kind": "alerts",
                                                          "regular_payments": True})
    assert alerts.status_code == 400                                                 # only an application consent


def test_several_servers_share_one_database_without_forking_the_audit_trail(tmp_path):
    import sys
    from finline.bench import servers_run
    # Under FINLINE_TEST_PG the server processes get the real PostgreSQL address (the test setup's redirection
    # lives in this process only); otherwise one SQLite file shared by all of them.
    pg = getattr(sys.modules.get("conftest") or sys.modules.get("tests.conftest"), "PG", None)
    r = servers_run(pg or str(tmp_path / "shared.db"), servers=3, checks=40, workers=4)
    assert r["checks"] == 120 and r["audit_intact"] and r["audit_entries"] == 120 * 5


# ================================================================ added with version 0.19: the lender console
def test_lender_staff_sign_in_with_their_own_accounts_and_roles():
    from finline.staff import Staff, StaffError, hash_password, check_password
    c = TestClient(create_app(demo=True, secret="s"))
    assert c.get("/console").status_code == 200 and "/v1/console/login" in c.get("/console").text
    accounts = {a["role"]: a for a in c.get("/demo/console-accounts").json()}
    def login(username, password):
        return c.post("/v1/console/login", json={"username": username, "password": password})
    officer = login(accounts["officer"]["username"], accounts["officer"]["password"]).json()
    manager = login(accounts["manager"]["username"], accounts["manager"]["password"]).json()
    assert officer["role"] == "officer" and officer["lender"] == "Bank B" and manager["role"] == "manager"
    O, M = {"Authorization": "Bearer " + officer["token"]}, {"Authorization": "Bearer " + manager["token"]}
    # an officer runs a whole check with their own session, and the audit trail names them
    r = c.post("/v1/consents", headers=O, json={"fin": FIN, "purpose": "Loan application"}).json()
    c.post("/ussd", json={**MENU, "text": "1*" + r["demo_code"]})
    assert c.post("/v1/checks", headers=O, json={"fin": FIN, "consent_id": r["consent_id"]}).json()["usable"]
    ran = c.app.state.service.store.db.execute("SELECT detail FROM audit WHERE event = 'check' AND consent_id = ?",
                                               (r["consent_id"],)).fetchone()["detail"]
    assert officer["staff_id"] in ran
    listed = c.get("/v1/lender/requests", headers=O).json()
    assert listed[0]["consent_id"] == r["consent_id"] and FIN not in json.dumps(listed)        # never the Fayda number
    # roles: only a manager sees the team or adds people
    assert c.get("/v1/console/team", headers=O).status_code == 403
    assert c.post("/v1/console/team", headers=O, json={"username": "x", "name": "X", "role": "officer", "password": "long-enough-1"}).status_code == 403
    added = c.post("/v1/console/team", headers=M, json={"username": "new.officer", "name": "New Officer", "role": "officer",
                                                        "password": "a-long-password"}).json()
    assert c.post("/v1/console/team", headers=M, json={"username": "short", "name": "S", "role": "officer", "password": "short"}).status_code == 422
    new = login("new.officer", "a-long-password").json()
    c.post(f"/v1/console/team/{added['staff_id']}/active", headers=M, json={"active": False})
    assert c.get("/v1/console/me", headers={"Authorization": "Bearer " + new["token"]}).status_code == 401   # switched off: signed out at once
    assert login("new.officer", "a-long-password").status_code == 401
    assert c.post(f"/v1/console/team/{manager['staff_id']}/active", headers=M, json={"active": False}).status_code == 409   # last manager
    # wrong passwords: one answer either way, then a lock
    assert login("nobody@x", "whatever-123").json()["detail"]["code"] == "bad_login"
    for _ in range(5):
        login(accounts["officer"]["username"], "wrong-password")
    assert login(accounts["officer"]["username"], accounts["officer"]["password"]).status_code == 429
    # sign out ends the session; passwords are never stored in the clear
    c.post("/v1/console/logout", headers=M)
    assert c.get("/v1/console/me", headers=M).status_code == 401
    rows = c.app.state.staff.db.execute("SELECT pw_hash FROM staff").fetchall()
    assert all(r["pw_hash"].startswith("scrypt$") and "demo" not in r["pw_hash"] for r in rows)
    assert check_password("correct horse", hash_password("correct horse")) and not check_password("wrong", hash_password("correct horse"))
    assert TestClient(create_app(demo=False, secret="s")).get("/demo/console-accounts").status_code == 404   # no demo accounts for real


# ================================================================ added with version 0.19: the borrower app
def test_the_borrower_app_is_served_and_every_word_comes_from_its_labels(client):
    import re
    from finline.i18n import TEXT
    r = client.get("/app")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    html = r.text
    assert 'data-label="tag"' in html and "Demo: every person and loan here is made up" in html
    assert "/v1/labels?page=app" in html and "new Date(" not in html
    assert "localStorage" not in html and "sessionStorage" not in html         # the sign-in lives in memory only
    assert not re.search(r'(?:src|href)="(?:https?:)?//', html)                 # nothing loaded from outside this site
    assert "/v1/consents/" not in html                                         # only the person agrees, signed in
    for path in ("/v1/me/otp", "/v1/me/session", "/v1/me/session/ticket", "/v1/me/fayda/start?back=/app&consent=", "/health",
                 "/v1/me/record?language=", "/v1/me/consents?language=", "/confirm", "/withdraw", "/v1/me/holders",
                 "/v1/me/lock", "/v1/me/fraud-alert", "/v1/me/decisions/", "/review", "/v1/me/credentials",
                 "/v1/me/credential", "/v1/me/credential-offer", "/v1/me/complaints", "/v1/me/language", "/v1/me/disputes"):
        assert path in html, path
    used = set(re.findall(r'data-label(?:-aria)?="([\w.]+)"', html)) | set(re.findall(r"\bW\.(\w+)", html))
    assert {"tag", "tab_home", "tab_requests", "tab_activity", "tab_loans", "tab_more", "demo_code"} <= used
    for lang in ("en", "am"):
        page = client.get(f"/v1/labels?page=app&language={lang}").json()
        assert set(client.get(f"/v1/labels?page=me&language={lang}").json()) <= set(page)   # every me.* label too
        for key in used:
            source = TEXT.get(f"app.{key}") or TEXT.get(f"me.{key}") or TEXT[key]
            assert lang in source and page[key] == source[lang], (lang, key)


def test_fayda_sign_in_returns_to_the_page_it_started_from_and_dates_are_ethiopian():
    fake = FakeESignet()
    c = TestClient(create_app(demo=True, secret="s", esignet=ESignet(fake.settings(), transport=httpx.MockTransport(fake.handler))))
    for back, want in (("/app", "/app#ticket="), ("/me", "/me#ticket="), ("https://evil.example", "/me#ticket=")):
        code, state = fake.authorize(c.get(f"/v1/me/fayda/start?back={back}", follow_redirects=False).headers["location"])
        assert c.get(f"/v1/me/fayda/callback?code={code}&state={state}", follow_redirects=False).headers["location"].startswith(want), back
    me = signed_in(c, FIN)
    loans = c.get("/v1/me/record?language=am", headers=me).json()["loans"]
    assert all("ዓ.ም" in l["opened_shown"] for l in loans)                               # Ethiopian calendar
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    waiting = next(x for x in c.get("/v1/me/consents", headers=me).json() if x["consent_id"] == r["consent_id"])
    assert waiting["demo_code"] == r["demo_code"]                                         # demo only
    assert waiting["extra_data"] == [] and waiting["history_months"] and waiting["max_checks"]   # the app lists each one
    mock = MockFayda()
    real = TestClient(create_app(demo=False, secret="s", lender_keys={"k": "lender-b"}, identity=mock,
                                 lenders=[InMemoryLender("lender-b", "Bank B")]))
    real.post("/v1/consents", headers={"X-Lender-Key": "k"}, json={"fin": FIN, "purpose": "Loan application"})
    otp = real.post("/v1/me/otp", json={"fin": FIN}).json()
    tok = real.post("/v1/me/session", json={"fin": FIN, "txn_id": otp["txn_id"], "code": mock.peek_code(otp["txn_id"])}).json()["token"]
    pending = real.get("/v1/me/consents", headers={"Authorization": "Bearer " + tok}).json()
    assert pending and all("demo_code" not in x for x in pending)                        # never for real people


def test_a_repeat_borrowing_consent_lasts_up_to_six_months_and_stops_when_the_person_locks():
    from finline.i18n import screen_limit
    c = TestClient(create_app(demo=True, secret="s"))
    A, Bk = {"X-Lender-Key": "demo-key-a"}, {"X-Lender-Key": "demo-key-b"}
    ask = lambda h, **kw: c.post("/v1/consents", headers=h, json={"fin": FIN, "purpose": "Repeat loans", "kind": "repeat", **kw})
    assert ask(A, days=184).json()["detail"]["code"] == "bad_consent"                    # six months at most
    assert ask(A, days=90, identity_fields=["name"]).json()["detail"]["code"] == "bad_consent"   # no Fayda form details
    assert ask(Bk, days=90).json()["detail"]["code"] == "not_a_customer"                 # only a lender they borrow from
    r = ask(A, days=183).json()
    assert r["max_checks"] == 24
    menu = c.post("/ussd", json={"sessionId": "s1", "phoneNumber": "+251900000000", "text": "", "fin": FIN, "language": "am"}).json()["reply"]
    assert "6" in menu and len(menu) - 4 <= screen_limit(menu[4:])                        # fits a basic phone's screen
    me = signed_in(c, FIN)
    mine = next(x for x in c.get("/v1/me/consents?language=en", headers=me).json() if x["consent_id"] == r["consent_id"])
    assert mine["kind"] == "repeat" and "Locking your record stops it" in mine["scope_shown"]
    assert c.post(f"/v1/me/consents/{r['consent_id']}/confirm", headers=me, json={"code": mine["demo_code"]}).status_code == 200
    check = lambda: c.post("/v1/checks", headers=A, json={"fin": FIN, "consent_id": r["consent_id"]})
    assert [check().status_code for _ in range(4)] == [200] * 4
    assert check().json()["detail"]["code"] == "repeat_limit"                             # at most 4 in any 30 days
    record = c.get(f"/v1/consents/{r['consent_id']}/record", headers=A).json()
    assert record["record"]["kind"] == "repeat" and "locks their record" in record["record"]["use"]["rule"]   # signed
    # a second repeat consent, then the person locks: checks stop at once
    r2 = ask(A, days=30).json()
    mine2 = next(x for x in c.get("/v1/me/consents?language=en", headers=me).json() if x["consent_id"] == r2["consent_id"])
    c.post(f"/v1/me/consents/{r2['consent_id']}/confirm", headers=me, json={"code": mine2["demo_code"]})
    c.post("/v1/me/lock", headers=me, json={"locked": True})
    assert c.post("/v1/checks", headers=A, json={"fin": FIN, "consent_id": r2["consent_id"]}).json()["detail"]["code"] == "locked"


# ================================================================ added after 0.20: every lender's own file layout
from finline import importer
from finline.i18n import from_ethiopian, to_ethiopian

# Made up. A core banking export (Temenos T24 style): its own column names, YYYYMMDD and DD-MON-YYYY dates,
# amounts with thousands separators, its own status words, and columns FINline does not use.
T24_EXPORT = ("ARRANGEMENT.ID,CUSTOMER.ID,FAYDA.NUMBER,DISBURSEMENT.DATE,LOAN.AMOUNT,DUE.DATE,DUE.AMOUNT,PAID.DATE,LOAN.STATUS,BRANCH\n"
              'AA2612100001,190001,100000000001,20260501,"3,000.00",20260531,"1,500.00",20260530,CURRENT,Bole\n'
              'AA2612100001,190001,100000000001,20260501,"3,000.00",20260630,"1,500.00",,CURRENT,Bole\n'
              "AA2612100002,190002,100000000002,15-JAN-2026,12000.00,15-FEB-2026,6000.00,10-MAR-2026,Rescheduled,Piassa\n"
              "AA2612100002,190002,100000000002,15-JAN-2026,12000.00,15-MAR-2026,6000.00,20-MAR-2026,Rescheduled,Piassa\n")
SAME_IN_FINLINE_FORMAT = ("fin,loan_id,principal,opened,due,amount,paid,status\n"
                          "100000000001,AA2612100001,3000,2026-05-01,2026-05-31,1500,2026-05-30,normal\n"
                          "100000000001,AA2612100001,3000,2026-05-01,2026-06-30,1500,,normal\n")
# Made up. A microfinance sheet saved from Excel: a byte order mark, semicolons, Amharic headers, dates in the
# Ethiopian calendar (ዓ.ም), amounts like "Br 3,000.00", and a names column that FINline leaves alone.
MFI_SHEET = ("﻿የደንበኛ ስም;የፋይዳ ቁጥር;የብድር ቁጥር;የብድር መጠን;የተሰጠበት ቀን (ዓ.ም);የሚከፈልበት ቀን (ዓ.ም);የክፍያ መጠን;"
             "የተከፈለበት ቀን (ዓ.ም);ሁኔታ\n"
             "ደንበኛ 1;100000000003;M-17;Br 3,000.00;01/08/2018;01/09/2018;Br 1,500.00;30/08/2018;ንቁ\n"
             "ደንበኛ 1;100000000003;M-17;Br 3,000.00;01/08/2018;01/10/2018;Br 1,500.00;;ንቁ\n"
             "ደንበኛ 2;100000000004;M-18;ETB 4000;05/13/2017;05/01/2018;4000;;እንደገና የተዋቀረ\n")


def test_ethiopian_dates_turn_into_gregorian_ones_and_back_including_pagume():
    assert from_ethiopian(2017, 1, 1) == date(2024, 9, 11) and to_ethiopian(date(2024, 9, 11)) == (2017, 1, 1)
    assert from_ethiopian(2016, 1, 1) == date(2023, 9, 12) and to_ethiopian(date(2023, 9, 12)) == (2016, 1, 1)
    assert from_ethiopian(2015, 13, 6) == date(2023, 9, 11)       # 2015 E.C. was a leap year: Pagume had 6 days
    assert from_ethiopian(2018, 9, 23) == date(2026, 5, 31)
    for bad in ((2016, 13, 6), (2018, 2, 31), (2018, 14, 1), (2018, 1, 0)):
        with pytest.raises(ValueError):
            from_ethiopian(*bad)
    d = date(1990, 1, 1)
    while d < date(2040, 1, 1):                                    # every day for fifty years, both ways
        assert from_ethiopian(*to_ethiopian(d)) == d, d
        d += timedelta(days=1)


def test_dates_amounts_and_layouts_from_many_systems_are_read():
    pd = importer.parse_date
    for raw in ("2026-05-31", "20260531", "31/05/2026", "31-05-2026", "31.05.2026", "31-May-2026", "31-MAY-26",
                "May 31, 2026", "2026-05-31 00:00:00", "31/05/2026 G.C."):
        assert pd(raw) == (date(2026, 5, 31), None), raw
    assert pd("05/31/2026", order="mdy")[0] == date(2026, 5, 31)
    assert (pd("23/09/2018", "ethiopian")[0] == pd("2018-09-23", "ethiopian")[0] == pd("23/09/2018 E.C.")[0]
            == pd("ግንቦት 23 ቀን 2018 ዓ.ም")[0] == date(2026, 5, 31))
    assert pd("31/02/2026")[1] == "not a real date" and "Pagume" in pd("06/13/2018", "ethiopian")[1]
    assert pd("someday")[1] == "unreadable"
    for raw, want in (("3000", 3000.0), ("3,000.00", 3000.0), ("Br 3,000", 3000.0), ("ETB 3000", 3000.0),
                      ("3,000 ብር", 3000.0), ("(500)", -500.0)):
        assert importer.parse_number(raw) == want, raw
    assert importer.parse_number("3.000,50", ",") == 3000.5 and importer.parse_number("3,5") is None
    tabbed = ("sep=\t\nLoan report (made up)\n\nAccount Number\tNational ID\tPrincipal\tStart Date\tSchedule Due Date\t"
              "Amount Due\tSettlement Date\nL9\t1000 0000 0005\t2500\t05/01/2026\t05/31/2026\t2500\t06/02/2026\n")
    r = check_file(tabbed)
    assert r["passed"] and r["profile"]["delimiter"] == "\t" and r["profile"]["header_line"] == 4
    assert r["profile"]["date_order"] == "mdy"                     # 05/31 can only be month first
    typo = "Loan ID,FIN,Principal,Opened,Due,Amount,Paid\nL1,100000000001,10,01/05/2026,31/13/2026,10,\n"
    assert importer.suggest_profile(typo, today=date(2026, 11, 29))["calendar"] == "gregorian"   # one typo flips nothing
    loan_level = "Loan No,Fayda No,Loan Amount,Disbursement Date,Days Past Due\nL1,100000000001,3000,01/05/2026,0\n"
    assert any("one row per loan" in p for p in check_file(loan_level)["problems"])   # recognised, never scored


def test_a_core_banking_export_is_read_as_it_comes_and_gives_the_same_loans(tmp_path):
    r = check_file(T24_EXPORT)
    assert r["passed"] and r["rows"] == 4 and "DISBURSEMENT.DATE → opened" in r["mapping_text"]
    assert set(r["unused"]) == {"CUSTOMER.ID", "BRANCH"}            # the bank's customer number is not the Fayda number
    assert r["profile"]["statuses"] == {"CURRENT": "normal", "Rescheduled": "restructured"}
    assert r["preview"][0]["fin"] == "••••••••0001" and "100000000001" not in json.dumps(r, ensure_ascii=False)
    path, prof, same = tmp_path / "t24.csv", tmp_path / "profile.json", tmp_path / "same.csv"
    path.write_text(T24_EXPORT, encoding="utf-8")
    with pytest.raises(ValueError, match="profile"):
        CsvLender("bank-t", "T", path)                             # a layout is never guessed afresh each night
    prof.write_text(json.dumps(r["profile"]), encoding="utf-8")
    same.write_text(SAME_IN_FINLINE_FORMAT, encoding="utf-8")
    assert CsvLender("bank-t", "T", path, profile=prof).fetch(FIN) == CsvLender("bank-t", "T", same).fetch(FIN)
    (other,) = CsvLender("bank-t", "T", path, profile=prof).fetch("100000000002")
    assert other.status == "restructured" and other.opened == date(2026, 1, 15) and other.instalments[0].paid == date(2026, 3, 10)


def test_a_microfinance_sheet_with_amharic_headers_and_ethiopian_dates_runs_in_the_connector(tmp_path):
    r = check_file(MFI_SHEET)
    assert r["passed"] and r["profile"]["delimiter"] == ";" and r["profile"]["calendar"] == "ethiopian"
    assert "የተሰጠበት ቀን (ዓ.ም) → opened" in r["mapping_text"] and r["unused"] == ["የደንበኛ ስም"]
    assert r["profile"]["statuses"] == {"ንቁ": "normal", "እንደገና የተዋቀረ": "restructured"}
    broken = check_file(MFI_SHEET + "ደንበኛ 3;100000000005;M-19;Br 500;06/13/2018;01/01/2019;Br 500;;ንቁ\n")
    assert not broken["passed"] and broken["problems"][0].startswith("Line 5:") and "Pagume has 5 days in 2018" in broken["problems"][0]
    path, prof = tmp_path / "mfi.csv", tmp_path / "profile.json"
    path.write_text(MFI_SHEET, encoding="utf-8")
    prof.write_text(json.dumps(r["profile"], ensure_ascii=False), encoding="utf-8")
    key = "k" * 32
    c = TestClient(create_connector_app(FileSource(path, "mfi-c", profile=prof), key))
    (m17,) = [Loan.from_dict({**d, "lender_id": "mfi-c"}) for d in
              c.post("/records", headers={"Authorization": f"Bearer {key}"}, json={"fin": "100000000003"}).json()["loans"]]
    assert m17.principal == 3000.0 and m17.opened == date(2026, 4, 9)                 # Miazia 1, 2018 E.C.
    assert [(i.due, i.amount, i.paid) for i in m17.instalments] == [(date(2026, 5, 9), 1500.0, date(2026, 5, 8)),
                                                                     (date(2026, 6, 8), 1500.0, None)]
    (m18,) = CsvLender("mfi-c", "C", path, profile=json.loads(prof.read_text(encoding="utf-8"))).fetch("100000000004")
    assert m18.status == "restructured" and m18.opened == date(2025, 9, 10)            # Pagume 5, 2017 E.C.


def test_a_sacco_connects_with_its_cooperative_registration_and_its_own_sheet(client):
    kinds = {k["kind"]: k for k in client.get("/v1/onboarding/kinds").json()}
    assert set(kinds) == {"bank", "microfinance", "sacco", "digital_lender", "leasing", "other", "payment_provider"}
    assert kinds["sacco"]["document"] == "registration" and "cooperative authority" in kinds["sacco"]["what"]
    assert all("National Bank of Ethiopia" in kinds[k]["what"] for k in ("bank", "microfinance", "leasing"))
    assert "National Bank" not in kinds["sacco"]["what"]
    p = client.post("/v1/partners", json={"name": "Example SACCO (made up)", "kind": "sacco"}).json()
    assert p["kind"] == "sacco" and p["next_step"].startswith("Send: your registration (from the cooperative authority")
    pid, contacts = p["partner_id"], {"data_protection_contact": "a@example.et", "technical_contact": "b@example.et"}
    first = client.post(f"/v1/partners/{pid}/documents", json={"documents": {"licence": "x", **contacts}}).json()
    assert first["accepted"] is False and first["missing"] == ["registration"]
    ok = client.post(f"/v1/partners/{pid}/documents", json={"documents": {"registration": "REG-000 (made up)", **contacts}}).json()
    assert ok["accepted"] and ok["stage"] == "conformance"
    live = client.post(f"/v1/partners/{pid}/conformance", json={"file_text": MFI_SHEET}).json()
    assert live["live"] and "የሚከፈልበት ቀን (ዓ.ም) → due" in live["report"]["mapping_text"]
    answer = client.post(f"/v1/partners/{pid}/questions", json={"question": "We are a savings cooperative. Who licenses us?"}).json()
    assert answer["answer"].startswith("SACCOs") and "cooperative authority" in answer["answer"]
    assert client.post("/v1/partners", json={"name": "Old client", "kind": "lender"}).json()["kind"] == "other"   # the old value
    assert client.post("/v1/partners", json={"name": "Nobody", "kind": "pawnshop"}).status_code == 400


def test_the_console_checks_a_file_staff_choose_and_keeps_nothing():
    c = TestClient(create_app(demo=True, secret="s"))
    assert c.post("/v1/console/file-check", json={"file_text": MFI_SHEET}).status_code == 401
    token = c.post("/v1/console/login", json={"username": "officer@bankb", "password": "demo-officer-pass"}).json()["token"]
    O = {"Authorization": "Bearer " + token}
    db = c.app.state.service.store.db
    before = db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"]
    r = c.post("/v1/console/file-check", headers=O, json={"file_text": MFI_SHEET}).json()
    assert r["passed"] and (r["rows"], r["loans"], r["people"]) == (3, 2, 2)
    assert r["preview"][0]["fin"] == "••••••••0003" and r["preview"][0]["opened"] == {
        "gregorian": "2026-04-09", "ethiopian": "Miazia 1, 2018 E.C."}
    assert "100000000003" not in json.dumps(r, ensure_ascii=False)
    assert db.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"] == before    # nothing logged, nothing kept
    unsure = T24_EXPORT.replace("CURRENT", "Settled", 1)          # fully paid, or accepted for less? never guessed
    r = c.post("/v1/console/file-check", headers=O, json={"file_text": unsure}).json()
    assert not r["passed"] and r["profile"]["statuses"]["Settled"] is None and "fully paid" in r["problems"][0]
    fixed = {**r["profile"], "statuses": {**r["profile"]["statuses"], "Settled": "normal"}}
    assert c.post("/v1/console/file-check", headers=O, json={"file_text": unsure, "profile": fixed}).json()["passed"]
    assert c.post("/v1/console/file-check", headers=B, json={"file_text": T24_EXPORT}).json()["passed"]   # a lender key too
    bad = c.post("/v1/console/file-check", headers=B, json={"file_text": T24_EXPORT, "profile": {"columns": {"name": "X"}}})
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "bad_profile"
    assert 'data-view="file"' in c.get("/console").text


def test_each_lenders_answers_and_answer_time_are_counted():
    from finline.monitor import lender_answers
    c = TestClient(create_app(demo=True, secret="s"))
    B, M = {"X-Lender-Key": "demo-key-b"}, None
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan application"}).json()
    me = signed_in(c, FIN)
    code = next(x for x in c.get("/v1/me/consents", headers=me).json() if x["consent_id"] == r["consent_id"])["demo_code"]
    c.post(f"/v1/me/consents/{r['consent_id']}/confirm", headers=me, json={"code": code})
    assert c.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"]}).status_code == 200
    answers = lender_answers(c.app.state.service.store)
    a = answers["lender-a"]                                   # Digital Lender A holds this person's loans
    assert a["asked"] == 1 and a["answered"] == 1 and a["answer_rate"] == 1.0 and a["median_ms"] is not None
    login = c.post("/v1/console/login", json={"username": "manager@bankb", "password": "demo-manager-pass"}).json()
    q = c.get("/v1/admin/quality", headers={"Authorization": "Bearer " + login["token"]}).json()
    assert q["answers"]["lender-a"]["answered"] == 1          # shown to a lender's manager


def test_a_first_time_caller_chooses_a_language_then_agrees_in_the_same_session(client):
    """The gateway sends every key pressed so far. The language chosen at the start must not shift the rest."""
    r = client.post("/v1/consents", headers=B, json={"fin": "100000000004", "purpose": "Loan application"}).json()
    s = {"sessionId": "first-call", "phoneNumber": "+251911000004", "fin": "100000000004"}
    assert client.post("/ussd", json={**s, "text": ""}).json()["reply"].startswith("CON 1.")             # which language?
    assert "Bank B" in client.post("/ussd", json={**s, "text": "1"}).json()["reply"]                       # the request, in Amharic
    assert client.post("/ussd", json={**s, "text": "1*1"}).json()["reply"].startswith("CON")               # asks for the code
    assert client.post("/ussd", json={**s, "text": "1*1*" + r["demo_code"]}).json()["reply"].startswith("END")
    assert client.get(r["consent_record"], headers=B).json()["status"] == "active"
    other = {**s, "sessionId": "next-day"}                                                                # a later call: no language step
    assert client.post("/ussd", json={**other, "text": ""}).json()["reply"].startswith("CON")


# ---------------------------------------------------------------- switching a new lender on
OPS = {"X-Lender-Key": "demo-key-ops", "X-Staff-Id": "ops-1"}


def _passed_partner(client, monkeypatch, name="Example Microfinance S.C.", kind="microfinance"):
    """An institution whose documents, file and connector address have all passed."""
    from finline import onboarding as onb
    monkeypatch.setattr(onb, "check_live", lambda url, key, **kw: {"passed": True, "people": 5, "problems": []})
    pid = client.post("/v1/partners", json={"name": name, "kind": kind}).json()["partner_id"]
    client.post(f"/v1/partners/{pid}/documents", json={"documents": {
        "licence": "MFI/123/2026 (made up)", "data_protection_contact": "privacy@example.et", "technical_contact": "it@example.et"}})
    after_file = client.post(f"/v1/partners/{pid}/conformance", json={"file_text": GOOD_FILE}).json()
    assert after_file["live"] and not after_file["connection"] and "connector" in after_file["next_step"]
    done = client.post(f"/v1/partners/{pid}/live-check", json={"url": "https://records.example.et/finline", "api_key": "conn-key-1"}).json()
    assert done["connection"] == "https://records.example.et/finline" and "staff check your licence" in done["next_step"]
    return pid


def test_staff_switch_a_lender_on_and_it_collects_its_own_key_once(client, monkeypatch):
    from finline.connectors import HttpLender
    pid = _passed_partner(client, monkeypatch)
    assert client.get("/v1/admin/partners", headers=B).status_code == 403                 # a lender is not FINline staff
    row = next(p for p in client.get("/v1/admin/partners", headers=OPS).json()["partners"] if p["partner_id"] == pid)
    assert row["ready"] and row["documents"]["licence"].startswith("MFI/123") and row["kind"] == "microfinance"
    assert client.post(f"/v1/partners/{pid}/key").status_code == 400                       # nothing to collect yet
    refused = client.post(f"/v1/admin/partners/{pid}/refuse", headers=OPS, json={"reason": "The licence number is not on the National Bank's list."}).json()
    assert "could not switch you on" in refused["next_step"] and not refused["switched_on"]
    assert client.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": False}).status_code == 400
    on = client.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True, "note": "Called the issuer"}).json()
    assert on["switched_on"] and on["lender_id"] == "example-microfinance-s-c" and on["key_waiting"] and not on["refused_reason"]
    connector = client.app.state.service.lenders["example-microfinance-s-c"]
    assert isinstance(connector, HttpLender) and connector.name == "Example Microfinance S.C."
    assert client.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True}).status_code == 400
    key = client.post(f"/v1/partners/{pid}/key").json()
    assert key["api_key"].startswith("fl-live-") and key["role"] == "manager"
    assert client.post(f"/v1/partners/{pid}/key").status_code == 400                       # shown once
    mine = {"X-Lender-Key": key["api_key"]}
    assert client.post("/v1/console/team", headers=mine, json={"username": "manager@example", "name": "First Manager",
                                                               "role": "manager", "password": "a-long-made-up-pass"}).status_code == 200
    asked = client.post("/v1/consents", headers=mine, json={"fin": FIN, "purpose": "Loan application"})
    assert asked.status_code == 200                                                         # a member asks because it answers
    events = [r["event"] for r in client.app.state.service.store.db.execute("SELECT event FROM audit")]
    assert {"member_refused", "member_switched_on", "member_key_collected"} <= set(events)
    # a stolen key: FINline switches every key off and leaves a new one to collect
    assert client.post("/v1/admin/members/example-microfinance-s-c/new-key", headers=OPS).json()["key_waiting"]
    assert client.post("/v1/consents", headers=mine, json={"fin": FIN, "purpose": "Loan application"}).status_code == 401
    fresh = {"X-Lender-Key": client.post(f"/v1/partners/{pid}/key").json()["api_key"]}
    assert client.get("/v1/lender/requests", headers=fresh).status_code == 200
    off = client.post("/v1/admin/members/example-microfinance-s-c/off", headers=OPS, json={"reason": "Licence withdrawn"}).json()
    assert off["switched_off"] and "example-microfinance-s-c" not in client.app.state.service.lenders
    assert client.get("/v1/lender/requests", headers=fresh).status_code == 401
    assert "demo-lender" not in str(client.get("/v1/admin/partners", headers=OPS).json()["members"])   # no keys in lists
    m = client.get("/v1/admin/partners", headers=OPS).json()["metrics"]
    assert m["median_days_request_to_switched_on"] is not None


def test_a_member_switched_on_by_one_server_is_known_to_every_server(tmp_path, monkeypatch):
    db = str(tmp_path / "finline.db")
    one = TestClient(create_app(demo=True, secret="shared-secret", db_path=db))
    two = TestClient(create_app(demo=True, secret="shared-secret", db_path=db))
    pid = _passed_partner(one, monkeypatch, name="Bank Z", kind="bank")
    one.post(f"/v1/partners/{pid}/switch-on", headers=OPS)                                    # wrong address: not a route
    one.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True})
    key = {"X-Lender-Key": one.post(f"/v1/partners/{pid}/key").json()["api_key"]}
    assert two.get("/v1/lender/requests", headers=key).status_code == 200                    # the other server knows the key
    assert "bank-z" in two.app.state.service.lenders                                         # and asks the new member
    three = TestClient(create_app(demo=True, secret="shared-secret", db_path=db))            # a restart keeps it
    assert "bank-z" in three.app.state.service.lenders
    one.post("/v1/admin/members/bank-z/off", headers=OPS, json={"reason": "Asked to leave"})
    assert two.get("/v1/lender/requests", headers=key).status_code == 401 and "bank-z" not in two.app.state.service.lenders


def test_a_lender_id_never_clashes():
    from finline.onboarding import lender_id_for
    assert lender_id_for("Bank B", {"bank-b"}) == "bank-b-2"
    assert lender_id_for("Service", set()) == "service-2" and lender_id_for("!!!", set()) == "lender"
    assert lender_id_for("የኢትዮጵያ ባንክ Ethio Bank", set()) == "ethio-bank"


# ---------------------------------------------------------------- prices and the 80% bar
def test_a_check_costs_half_a_percent_of_the_loan_between_10_and_1000_birr():
    from finline.billing import price_for
    assert price_for(2_000) == 10.0 and price_for(10_000) == 50.0 and price_for(200_000) == 1000.0
    assert price_for(500) == 10.0 and price_for(5_000_000) == 1000.0 and price_for(15_000) == 75.0
    assert price_for(None) == 1000.0                     # leaving out the loan size never pays less


def test_an_answering_lender_earns_its_share_only_above_80_percent_answered(svc):
    from finline.billing import statement
    s, identity = svc
    store = s.store
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    for n in range(10):   # lender-c answered 7 of the 10 questions sent to it; lender-a answered every one
        store.log("check", lender_id="lender-b", detail={
            "price": 50.0, "answered_by": ["lender-a"] + (["lender-c"] if n < 7 else []),
            "answer_ms": {"lender-a": 40, **({"lender-c": 90} if n < 7 else {})},
            "lenders_failed": [] if n < 7 else ["lender-c"]})
    st = statement(store, month)
    a, b, cc = st["lenders"]["lender-a"], st["lenders"]["lender-b"], st["lenders"]["lender-c"]
    assert b["checks_made"] == 10 and b["fees_owed"] == 500.0
    assert a["answer_rate"] == 1.0 and a["earns_share"] and a["earned"] == round(3 * 20.0 + 7 * 10.0, 2)
    assert cc["answer_rate"] == 0.7 and not cc["earns_share"] and cc["earned"] == 0.0 and cc["withheld"] == 70.0
    assert st["withheld_below_answer_bar"] == 70.0 and st["kept_by_the_service"] == 500.0 - 130.0
    assert b["net_to_pay"] == 500.0 and a["net_to_pay"] == -130.0


# ---------------------------------------------------------------- the person's own credit report
def _me(client, fin=FIN):
    otp = client.post("/v1/me/otp", json={"fin": fin}).json()
    token = client.post("/v1/me/session", json={"fin": fin, "txn_id": otp["txn_id"], "code": otp["demo_code"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_a_person_gets_their_whole_credit_report_with_disputes_and_rights(client):
    r = client.post("/v1/consents", headers=B, json={"fin": "100000000002", "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": "100000000002", "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": "100000000002", "consent_id": r["consent_id"], "amount_requested": 5000})
    me = _me(client, "100000000002")
    loan_id = client.get("/v1/me/record", headers=me).json()["loans"][0]["loan_id"]
    client.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": loan_id, "message": "I paid this on time.",
                                                    "reason": "paid_on_time"})
    rep = client.get("/v1/me/report", headers=me).json()
    assert rep["report"] == "finline-person-report/1" and "no copy" in rep["fetched"] and len(rep["digest"]) == 64
    assert rep["score"]["usable"] and rep["loans"] and rep["loans_open_now"] >= 1
    first = rep["loans"][0]
    assert first["due_so_far"] == first["paid_on_time"] + first["paid_late"] + first["unpaid_overdue"]
    assert [d["status"] for d in rep["disputes"]] == ["open"] and rep["disputes"][0]["answer_due"]
    assert rep["lender_names"]["lender-a"] == "Digital Lender A" and rep["lender_names"]["lender-b"] == "Bank B"
    assert any(h["event"] == "check" and h["lender_id"] == "lender-b" for h in rep["who_has_looked"])
    assert any(c["lender_id"] == "lender-b" for c in rep["consents"]) and all("demo_code" not in c for c in rep["consents"])
    assert len(rep["rights"]) == 6 and "5 working days" in rep["rights"][1]
    assert "100000000002" not in str(rep)                                   # never the Fayda number
    am = client.get("/v1/me/report?language=am", headers=me).json()
    assert am["title"] == "የብድር ሪፖርቴ"
    assert client.get("/v1/me/report").status_code == 401


def test_each_lender_sets_its_own_limit_numbers(client):
    assert client.get("/v1/lender/limits", headers=B).json()["set_by_lender"] is False
    officer = {"X-Lender-Key": "officer-key"}
    assert client.put("/v1/lender/limits", headers=B, json={"starter": 2000, "weak": 1.0, "fair": 0.8, "strong": 2}).status_code == 400
    assert client.put("/v1/lender/limits", headers=B, json={"starter": 50, "weak": 1, "fair": 1.2, "strong": 2}).status_code == 400
    mine = client.put("/v1/lender/limits", headers=B, json={"starter": 2500, "weak": 1.0, "fair": 1.25, "strong": 1.75}).json()
    assert mine["set_by_lender"] and mine["starter"] == 2500
    r = client.post("/v1/consents", headers=B, json={"fin": "100000000005", "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": "100000000005", "code": r["demo_code"]})
    out = client.post("/v1/checks", headers=B, json={"fin": "100000000005", "consent_id": r["consent_id"]}).json()
    assert out["suggested_limit"]["amount"] == 2500 and out["suggested_limit"]["lender_numbers"]   # Selam: no loans, starter path
    other = client.post("/v1/consents", headers={"X-Lender-Key": "demo-key-a"}, json={"fin": "100000000005", "purpose": "Loan"}).json()
    client.post(f"/v1/consents/{other['consent_id']}/confirm", json={"fin": "100000000005", "code": other["demo_code"]})
    theirs = client.post("/v1/checks", headers={"X-Lender-Key": "demo-key-a"}, json={"fin": "100000000005", "consent_id": other["consent_id"]}).json()
    assert theirs["suggested_limit"]["amount"] == 1000 and not theirs["suggested_limit"]["lender_numbers"]   # others keep theirs


def test_a_person_withdraws_a_consent_on_a_basic_phone(client):
    from finline.i18n import screen_limit
    fin = "100000000004"
    r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
    for lang in ("en", "am"):
        menu = lambda text: client.post("/ussd", json={**MENU, "fin": fin, "text": text, "language": lang}).json()["reply"]
        home = menu("")
        assert ("6. My consents" if lang == "en" else "6. ፈቃዶቼ") in home and len(home[4:]) <= screen_limit(home[4:])
        if lang == "en":
            pick = menu("6")
            assert pick.startswith("CON") and "1. Bank B" in pick
            assert "Keep it" in menu("6*1") and menu("6*1*2") == "END Nothing was changed."
            assert client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"]}).status_code == 200
            assert menu("6*1*1").startswith("END Withdrawn. Bank B")
            assert client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"]}).status_code == 403
            assert menu("6") == "END No lender may see your record now."
            assert menu("6*9") .startswith("END")
    rec = client.get(f"/v1/consents/{r['consent_id']}/record", headers=B).json()
    assert rec["status"] == "withdrawn" and "the phone menu" in rec["record"]["withdraw"]["how"]


def test_a_decision_records_only_whether_the_applicant_has_a_bureau_record(client):
    for fin, bureau, approved in (("100000000001", "no_record", True), ("100000000002", "has_record", False), ("100000000004", "not_checked", False)):
        r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
        client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
        client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"], "amount_requested": 3000})
        assert client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": approved, "bureau": bureau}).status_code == 200
    assert client.post("/v1/consents/x/decision", headers=B, json={"approved": True, "bureau": "a bureau report"}).status_code == 422
    n = client.get("/v1/lender/inclusion", headers=B).json()
    assert n == {"days": 90, "decisions": 3, "bureau_checked": 2, "no_bureau_record": 1, "approved_with_no_bureau_record": 1, "not_checked": 1}
    me = _me(client, "100000000001")
    assert "bureau" not in str(client.get("/v1/me/record", headers=me).json()["decisions"])   # kept for the pilot measure only


def test_a_corrected_record_is_passed_on_to_every_lender_that_used_it_in_the_year_before(client):
    fin = "100000000003"
    r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"], "amount_requested": 3000})
    me = _me(client, fin)
    loan = next(l for l in client.get("/v1/me/record", headers=me).json()["loans"] if l["lender_id"] == "lender-a")
    client.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": loan["loan_id"], "message": "Paid on time.", "reason": "paid_on_time"})
    A = {"X-Lender-Key": "demo-key-a"}
    d = next(x for x in client.get("/v1/lender/disputes", headers=A).json() if x["loan_id"] == loan["loan_id"])
    assert client.get("/v1/lender/corrections", headers=B).json() == []
    client.post(f"/v1/lender/disputes/{d['id']}/answer", headers=A, json={"outcome": "corrected", "answer": "Our mistake, fixed."})
    told = client.get("/v1/lender/corrections", headers=B).json()
    assert len(told) == 1 and told[0]["corrected_by_name"] == "Digital Lender A" and told[0]["consent_ids"] == [r["consent_id"]]
    assert told[0]["loan_id"] == loan["loan_id"] and fin not in str(told)
    assert client.get("/v1/lender/corrections", headers=A).json() == []                    # the lender that corrected is not told
    assert client.post(f"/v1/lender/corrections/{told[0]['id']}/seen", headers=A).status_code == 404
    assert client.post(f"/v1/lender/corrections/{told[0]['id']}/seen", headers=B).json()["seen"]
    assert client.get("/v1/me/report", headers=me).json()["disputes"][0]["lenders_told"] == 1


def test_audit_trimming_never_cuts_into_a_consent_still_in_force(monkeypatch, svc):
    import finline.consent as consent_module
    s, identity = svc
    long_ago = datetime.now(timezone.utc) - timedelta(days=400)
    monkeypatch.setattr(consent_module, "now", lambda: long_ago)
    s.store.log("old", fin_key="k")
    c = give_consent(s, identity)                  # asked and agreed long ago...
    monkeypatch.undo()
    s.store.db.execute("UPDATE consents SET expires_at = ? WHERE id = ?",   # ...and still in force (a long consent)
                       ((datetime.now(timezone.utc) + timedelta(days=30)).isoformat(), c.id))
    s.store.purge(365)
    assert s.store.db.execute("SELECT COUNT(*) AS n FROM audit WHERE consent_id = ?", (c.id,)).fetchone()["n"] >= 2
    assert s.store.db.execute("SELECT COUNT(*) AS n FROM audit WHERE event = 'old'").fetchone()["n"] == 0
    assert s.store.verify_audit_chain()


def test_switching_a_member_off_also_stops_its_console_accounts(client, monkeypatch):
    pid = _passed_partner(client, monkeypatch, name="Bank Q", kind="bank")
    client.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True})
    key = {"X-Lender-Key": client.post(f"/v1/partners/{pid}/key").json()["api_key"]}
    client.post("/v1/console/team", headers=key, json={"username": "boss@q", "name": "Boss", "role": "manager", "password": "a-long-made-up-pass"})
    token = client.post("/v1/console/login", json={"username": "boss@q", "password": "a-long-made-up-pass"}).json()["token"]
    assert client.get("/v1/console/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    client.post("/v1/admin/members/bank-q/off", headers=OPS, json={"reason": "Licence withdrawn"})
    assert client.get("/v1/console/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert client.post("/v1/console/login", json={"username": "boss@q", "password": "a-long-made-up-pass"}).status_code in (401, 403)


def test_the_timer_removes_expired_one_use_items(tmp_path):
    from finline import jobs
    app = create_app(demo=True, secret="s", db_path=str(tmp_path / "f.db"))
    db = app.state.service.store.db
    db.execute("INSERT INTO menu_sessions (session_id, skip, at) VALUES ('old', 1, '2000-01-01T00:00:00+00:00')")
    out = jobs.purge_expired(db)
    assert out["menu_sessions"] == 1 and "staff_sessions" in out and "login_tickets" in out


def test_a_test_key_works_in_the_test_area_on_made_up_people_only(client):
    pid = client.post("/v1/partners", json={"name": "Lake Credit (made up)", "kind": "digital_lender"}).json()["partner_id"]
    test_key = client.post(f"/v1/partners/{pid}/documents", json={"documents": {
        "licence": "x", "data_protection_contact": "y", "technical_contact": "z"}}).json()["test_key"]
    T = {"X-Lender-Key": test_key}
    assert client.post("/v1/consents", headers=T, json={"fin": FIN, "purpose": "Loan"}).status_code == 401   # not in the real service
    r = client.post("/test/v1/consents", headers=T, json={"fin": FIN, "purpose": "Test loan"}).json()
    assert r["status"] == "pending" and r["demo_code"]
    client.post(f"/test/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    out = client.post("/test/v1/checks", headers=T, json={"fin": FIN, "consent_id": r["consent_id"], "amount_requested": 4000}).json()
    assert out["usable"] and out["score"] is not None
    blocked = client.post("/test/v1/consents", headers=T, json={"fin": "123456789012", "purpose": "Loan"})
    assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "test_people_only"
    assert client.post("/test/v1/consents", headers={"X-Lender-Key": "test-nope"}, json={"fin": FIN, "purpose": "Loan"}).status_code == 401
    assert client.get("/v1/lender/requests", headers=B).json() == [] or all(x["purpose"] != "Test loan" for x in client.get("/v1/lender/requests", headers=B).json())
    assert client.get("/test/openapi.json").json()["info"]["title"] == "FINline"


# ---------------------------------------------------------------- running the pilot (operations.py)
def test_the_pilot_lists_are_seeded_from_the_plan_and_signed_off_item_by_item(client):
    reqs = client.get("/v1/admin/pilot/items?list=requirements", headers=OPS).json()
    gng = client.get("/v1/admin/pilot/items?list=go_no_go", headers=OPS).json()
    assert len(reqs) == 12 and len(gng) == 7 and all(i["status"] == "open" for i in reqs)
    assert client.get("/v1/admin/pilot/items", headers=B).status_code == 403
    first = reqs[0]["id"]
    assert client.post(f"/v1/admin/pilot/items/{first}", headers=OPS, json={"sign_by": "FaydaVerse"}).status_code == 400   # open: not yet
    done = client.post(f"/v1/admin/pilot/items/{first}", headers=OPS, json={"status": "confirmed", "owner": "FaydaVerse identity team",
                                                                          "sign_by": "FaydaVerse (made up)"}).json()
    assert done["status"] == "confirmed" and done["signed_by"] == "FaydaVerse (made up)"
    changed = client.post(f"/v1/admin/pilot/items/{first}", headers=OPS, json={"note": "Response times differ"}).json()
    assert changed["signed_at"] is None                                         # a change needs a new sign-off
    charter = client.get("/v1/admin/pilot/charter", headers=OPS).json()
    assert charter["go"] is False and "NOT YET" in charter["markdown"] and charter["open"] == 11
    for item in gng:
        client.post(f"/v1/admin/pilot/items/{item['id']}", headers=OPS, json={"status": "ready", "sign_by": "Pilot board (made up)"})
    assert client.get("/v1/admin/pilot/charter", headers=OPS).json()["go"] is True


def test_an_incident_runs_on_the_24_hour_clock_and_drafts_its_report(client):
    inc = client.post("/v1/admin/incidents", headers=OPS, json={"kind": "lender_down", "severity": "medium",
                                                               "summary": "Bank B's link did not answer for 3 hours.", "lenders_affected": ["lender-b"]}).json()
    assert inc["id"].startswith("INC-") and 23.5 < inc["hours_to_report"] <= 24 and not inc["report_overdue"]
    assert client.post(f"/v1/admin/incidents/{inc['id']}", headers=OPS, json={"close_outcome": "Fixed"}).status_code == 400   # report first
    client.post(f"/v1/admin/incidents/{inc['id']}", headers=OPS, json={"note": "Checks retried when it came back."})
    text = client.get(f"/v1/admin/incidents/{inc['id']}/report", headers=OPS).json()["text"]
    assert "lender down" in text and "Checks retried" in text and "lender-b" in text
    done = client.post(f"/v1/admin/incidents/{inc['id']}", headers=OPS, json={"reported_to": "National Bank (made up contact)",
                                                                             "close_outcome": "Link restored; retried checks answered."}).json()
    assert done["reported_at"] and done["closed_at"] and done["hours_to_report"] is None


def test_the_consent_funnel_and_decision_times_come_from_the_audit_trail(client):
    for fin, answer in (("100000000001", "agree"), ("100000000002", "refuse"), ("100000000004", "ignore")):
        r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
        menu = lambda text: client.post("/ussd", json={**MENU, "sessionId": f"s-{fin}-{text}", "fin": fin, "text": text}).json()["reply"]
        menu("")                                                              # the request is shown on the phone
        if answer == "agree":
            client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
            client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"], "amount_requested": 2000})
            client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": True, "bureau": "no_record"})
        elif answer == "refuse":
            menu("2")
    live = client.get("/v1/admin/live", headers=OPS).json()
    f = live["funnel_24h"]
    assert (f["asked"], f["seen_on_menu"], f["agreed"], f["refused"], f["no_answer"]) == (3, 3, 1, 1, 1)
    assert live["decisions_24h"] == 1 and live["checks_24h"] == 1
    assert client.get("/v1/lender/decision-times", headers=B).json()["decisions"] == 1
    week = client.get("/v1/lender/weekly", headers=B).json()
    assert week["lender"] == "Bank B" and "Consent requests: 3" in week["markdown"] and "pilot" not in week
    assert "Control group" in client.get("/v1/admin/reports/weekly", headers=OPS).json()["markdown"]


def test_pilot_statistics():
    from finline import operations as ops
    n = ops.sample_size(0.30, 0.40)
    assert 340 < n < 370                                                    # the textbook answer for 30% vs 40% is about 356
    assert ops.noninferiority_size(0.90, 0.03) == 1237                     # (1.645 + 0.842)^2 * 2 * 0.9 * 0.1 / 0.03^2
    c = ops.compare(60, 100, 40, 100)
    assert c["difference"] == 0.2 and c["ci_low"] > 0 and c["p_value"] < 0.01
    assert ops.compare(5, 0, 1, 1) is None
    pilot = PilotLog(salt="s")
    for i in range(200):
        app_id, arm = pilot.open_application(f"p{i}", "lender-b", False)
        approved = (i % 10 < 6) if arm == "finline" else (i % 10 < 3)
        pilot.record(app_id, approved=approved, first_instalment_on_time=True if approved else None)
    rep = ops.final_report(pilot)
    assert rep["core_verdict"] == "more approvals" and rep["guardrail_verdict"] == "no worse than control"


# ---------------------------------------------------------------- the pilot sprint by sprint
def _made_up_file(n=600):
    from finline.synth import make_people
    lines = ["fin,loan_id,principal,opened,due,amount,paid"]
    for p in make_people(n, date.today(), seed=11):
        for l in p.loans:
            for i in l.instalments:
                lines.append(f"{p.fin},{l.loan_id},{l.principal:.0f},{l.opened},{i.due},{i.amount:.0f},{i.paid or ''}")
    return "\n".join(lines) + "\n"


def test_staff_set_each_sprint_and_the_service_follows(client):
    s = client.put("/v1/admin/pilot/settings", headers=OPS, json={"sprint": 1, "max_people_per_lender": 1, "repeat_on": False}).json()
    assert s["sprint"] == 1 and "One partner lender" in s["sprint_plan"]
    assert client.put("/v1/admin/pilot/settings", headers=B, json={"sprint": 2}).status_code == 403
    first = client.post("/v1/consents", headers=B, json={"fin": "100000000001", "purpose": "Loan"})
    assert first.status_code == 200
    full = client.post("/v1/consents", headers=B, json={"fin": "100000000002", "purpose": "Loan"})
    assert full.status_code == 403 and full.json()["detail"]["code"] == "pilot_full"
    A = {"X-Lender-Key": "demo-key-a"}
    assert client.post("/v1/consents", headers=A, json={"fin": "100000000001", "purpose": "Next loan", "kind": "repeat", "days": 90}).json()["detail"]["code"] == "repeat_off"
    client.put("/v1/admin/pilot/settings", headers=OPS, json={"sprint": 3})          # full volume, repeat consents on
    assert client.post("/v1/consents", headers=B, json={"fin": "100000000002", "purpose": "Loan"}).status_code == 200
    assert client.post("/v1/consents", headers=A, json={"fin": "100000000001", "purpose": "Next loan", "kind": "repeat", "days": 90}).status_code == 200


def test_a_pilot_application_follows_its_consent_check_and_decision(client):
    fin = next(f for f in ("100000000001", "100000000002", "100000000003", "100000000004")
               if client.post("/v1/pilot/applications", headers=B, json={"fin": f, "has_bureau_record": False}).json()["arm"] == "finline")
    r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"], "amount_requested": 3000})
    client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": True, "bureau": "no_record"})
    mine = [a for a in client.get("/v1/pilot/applications", headers=B).json() if a["arm"] == "finline"]
    a = mine[0]
    assert a["consent_started"] and a["consent_completed"] and a["approved"] == 1 and a["decided_at"] and fin not in str(a)
    client.patch(f"/v1/pilot/applications/{a['id']}", headers=B, json={"first_instalment_on_time": True})
    m = client.get("/v1/pilot/metrics", headers=B).json()["finline"]
    assert m["no_record_approval_rate"] == 1.0 and m["first_instalment_on_time_rate"] == 1.0


def test_a_lender_tests_the_score_on_its_own_past_loans_and_sets_cut_offs(client):
    boss = {"X-Lender-Key": "demo-key-b"}
    text = _made_up_file()
    groups = "\n".join(f"{200_000_000_000 + i},{'north' if i % 2 else 'south'}" for i in range(600))
    out = client.post("/v1/lender/past-loans-test", headers=boss, json={"file_text": text, "groups_text": groups, "calibrate": True}).json()
    assert out["loans_tested"] > 300 and out["scored"] > 100 and out["auc"] > 0.55         # made-up loans, one lender: it separates better than chance
    bands = {b["band"]: b for b in out["by_band"]}
    assert bands["weak"]["bad_rate"] > bands["strong"]["bad_rate"]
    assert out["fairness"]["groups"].keys() == {"north", "south"} and "outcomes" not in out
    assert out["calibration"] and "error" not in out["calibration"]
    assert client.post("/v1/lender/past-loans-test", headers={"X-Lender-Key": "officer-key"}, json={"file_text": text}).status_code == 401
    assert client.put("/v1/lender/cutoffs", headers=boss, json={"approve_from": 60, "review_from": 70}).status_code == 400
    assert client.put("/v1/lender/cutoffs", headers=boss, json={"approve_from": 70, "review_from": 55}).json()["cutoffs"]["approve_from"] == 70
    r = client.post("/v1/consents", headers=boss, json={"fin": "100000000002", "purpose": "Loan"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": "100000000002", "code": r["demo_code"]})
    chk = client.post("/v1/checks", headers=boss, json={"fin": "100000000002", "consent_id": r["consent_id"], "amount_requested": 3000}).json()
    assert chk["your_policy"]["suggests"] == ("approve" if chk["score"] >= 70 else "review" if chk["score"] >= 55 else "decline")
    assert client.get("/v1/lender/calibration", headers=boss).json()["groups"]


# ---------------------------------------------------------------- invoices, payouts and Fayda's fee
def test_faydas_fee_is_passed_through_and_each_month_is_invoiced_once():
    c = TestClient(create_app(demo=True, secret="s", fayda_fee=2.5))
    for fin in ("100000000001", "100000000002"):
        r = c.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan"}).json()
        c.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
        c.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"], "amount_requested": 20000})
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    bill = c.get(f"/v1/lender/billing/{month}", headers=B).json()
    assert bill["fayda_checks"] == 2 and bill["fayda_fees"] == 5.0 and bill["net_to_pay"] == 2 * 100.0 + 5.0
    issued = c.post(f"/v1/admin/invoices/{month}/issue", headers=OPS).json()
    kinds = {i["lender_id"]: i for i in issued}
    assert kinds["lender-b"]["kind"] == "invoice" and kinds["lender-b"]["amount"] == 205.0
    assert kinds["lender-a"]["kind"] == "payout" and kinds["lender-a"]["amount"] == 80.0      # 40% of 200 birr
    assert c.post(f"/v1/admin/invoices/{month}/issue", headers=OPS).status_code == 400       # once per month
    assert c.post(f"/v1/admin/invoices/{kinds['lender-b']['number']}/paid", headers=OPS, json={"reason": "Bank transfer 123 (made up)"}).json()["paid_at"]
    mine = c.get("/v1/lender/invoices", headers=B).json()
    assert [i["lender_id"] for i in mine] == ["lender-b"] and "Pro-forma" in mine[0]["note"]
    assert c.get(f"/v1/lender/billing/{month}", headers=B).json()["invoice"]["number"] == kinds["lender-b"]["number"]
    assert c.post(f"/v1/admin/invoices/{month}/issue", headers=B).status_code == 403
    real = TestClient(create_app(demo=False, secret="s" * 20, db_path=":memory:", lender_keys={"ops": "service:operator"}))
    assert real.post(f"/v1/admin/invoices/{month}/issue", headers={"X-Lender-Key": "ops"}).status_code == 400   # the month has not ended


# ---------------------------------------------------------------- telling people: a text when asked, an inbox for the rest
def test_a_person_is_told_by_text_when_asked_and_in_their_inbox_afterwards(client):
    fin = "100000000003"
    r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan application"}).json()
    assert r["text_message"] == "sent"
    sent = client.get("/demo/messages").json()[0]
    assert sent["to"].endswith("0003") and fin not in str(sent) and "Bank B" in sent["text"]
    row = client.app.state.service.store.db.execute("SELECT * FROM text_messages").fetchone()
    assert row["status"] == "sent" and row["kind"] == "request" and "text" not in row.keys()       # kind and size only
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": fin, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": r["consent_id"], "amount_requested": 3000})
    client.post(f"/v1/consents/{r['consent_id']}/decision", headers=B, json={"approved": False, "bureau": "no_record"})
    me = _me(client, fin)
    loan = next(l for l in client.get("/v1/me/record", headers=me).json()["loans"] if l["lender_id"] == "lender-a")
    client.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": loan["loan_id"], "message": "Paid.", "reason": "paid_on_time"})
    d = next(x for x in client.get("/v1/lender/disputes", headers={"X-Lender-Key": "demo-key-a"}).json() if x["status"] == "open")
    client.post(f"/v1/lender/disputes/{d['id']}/answer", headers={"X-Lender-Key": "demo-key-a"}, json={"outcome": "upheld", "answer": "Paid 40 days late."})
    box = client.get("/v1/me/inbox", headers=me).json()
    assert [m["kind"] for m in box] == ["dispute_upheld", "refused"] and not any(m["read"] for m in box)
    assert "Paid 40 days late." in box[0]["text"] and "Bank B" in box[1]["text"]
    am = client.get("/v1/me/inbox?language=am", headers=me).json()
    assert am[1]["text"] != box[1]["text"] and "Bank B" in am[1]["text"]                    # worded in Amharic when read
    assert client.post("/v1/me/inbox/read", headers=me).json()["marked"] == 2
    assert all(m["read"] for m in client.get("/v1/me/inbox", headers=me).json())
    assert client.get("/v1/me/inbox").status_code == 401


def test_a_payment_provider_connects_itself_answers_and_never_asks(client, monkeypatch):
    import httpx
    from finline import onboarding as onb
    from finline.payments import HttpProvider, account_from_dict
    via_app = httpx.MockTransport(lambda r: httpx.Response(
        (resp := client.post(r.url.path, content=r.content, headers=dict(r.headers))).status_code, content=resp.content))
    real = onb.check_live
    monkeypatch.setattr(onb, "check_live", lambda url, key, **kw: real(url, key, transport=via_app, **kw))
    pid = client.post("/v1/partners", json={"name": "Abay Power (made up)", "kind": "payment_provider"}).json()["partner_id"]
    client.post(f"/v1/partners/{pid}/documents", json={"documents": {"registration": "BR/1/2026 (made up)", "data_protection_contact": "y", "technical_contact": "z"}})
    assert client.post(f"/v1/partners/{pid}/conformance", json={"file_text": GOOD_FILE}).status_code == 400     # providers use a live link
    bad = client.post(f"/v1/partners/{pid}/live-check", json={"url": "http://127.0.0.1:8000/demo/provider-api", "api_key": "nope"}).json()
    assert not bad["live"]
    client.app.state.onboarding.db.execute("UPDATE partners SET live_checked_at = '2000-01-01T00:00:00+00:00'")
    ok = client.post(f"/v1/partners/{pid}/live-check", json={"url": "http://127.0.0.1:8000/demo/provider-api", "api_key": "demo-provider-key"}).json()
    assert ok["live"] and ok["report"]["passed"], ok
    on = client.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True}).json()
    provider = client.app.state.service.providers[on["lender_id"]]
    assert isinstance(provider, HttpProvider) and on["lender_id"] not in client.app.state.service.lenders
    monkeypatch.setattr(HttpProvider, "fetch", lambda self, fin: [account_from_dict(d, self.provider_id) for d in client.post(
        "/demo/provider-api/payments", json={"fin": fin}, headers={"Authorization": "Bearer demo-provider-key"}).json()["accounts"]])
    key = {"X-Lender-Key": client.post(f"/v1/partners/{pid}/key").json()["api_key"]}
    assert client.post("/v1/consents", headers=key, json={"fin": FIN, "purpose": "Loan"}).json()["detail"]["code"] == "not_a_member"   # never asks
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan", "regular_payments": True}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    out = client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"], "amount_requested": 3000}).json()
    providers = {p for k in out["regular_payments"]["kinds"] for p in k["providers"]}
    assert "Abay Power (made up)" in providers


# ---------------------------------------------------------------- two-step sign-in and password resets for console staff
def test_two_step_sign_in_password_reset_and_managers_must_turn_it_on():
    import time as _time
    from finline.staff import totp, totp_ok
    assert totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59) == "287082"            # RFC 6238 test vector (SHA-1, T=59)
    assert totp_ok("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", "287082", 59) and not totp_ok("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", "12345a", 59)
    c = TestClient(create_app(demo=True, secret="s", require_two_step=True))
    login = lambda u, p, code=None: c.post("/v1/console/login", json={"username": u, "password": p, "code": code})
    boss = {"Authorization": "Bearer " + login("manager@bankb", "demo-manager-pass").json()["token"]}
    assert c.get("/v1/console/team", headers=boss).json()["detail"]["code"] == "need_two_step"
    started = c.post("/v1/console/two-step/start", headers=boss).json()
    assert started["uri"].startswith("otpauth://totp/FINline:manager%40bankb?secret=")
    assert c.post("/v1/console/two-step/confirm", headers=boss, json={"code": "000000"}).status_code == 401
    assert c.post("/v1/console/two-step/confirm", headers=boss, json={"code": totp(started["secret"])}).json()["two_step"]
    assert c.get("/v1/console/team", headers=boss).status_code == 200
    assert login("manager@bankb", "demo-manager-pass").json()["detail"]["code"] == "need_code"
    assert login("manager@bankb", "demo-manager-pass", "000000").status_code == 401
    boss = {"Authorization": "Bearer " + login("manager@bankb", "demo-manager-pass", totp(started["secret"])).json()["token"]}
    officer = next(m for m in c.get("/v1/console/team", headers=boss).json() if m["role"] == "officer")
    temp = c.post(f"/v1/console/team/{officer['staff_id']}/reset", headers=boss).json()["one_time_password"]
    assert login("officer@bankb", "demo-officer-pass").status_code == 401                 # the old password stopped
    first = login("officer@bankb", temp).json()
    assert first["must_change"]
    o = {"Authorization": "Bearer " + first["token"]}
    assert c.get("/v1/lender/requests", headers=o).json()["detail"]["code"] == "change_password"
    assert c.post("/v1/console/password", headers=o, json={"old": temp, "new": "short"}).status_code == 400
    assert c.post("/v1/console/password", headers=o, json={"old": temp, "new": "a-new-long-made-up-pass"}).json()["changed"]
    assert c.get("/v1/lender/requests", headers=o).status_code == 200
    row = c.app.state.staff.db.execute("SELECT totp_secret FROM staff WHERE username = 'manager@bankb'").fetchone()
    assert started["secret"] not in row["totp_secret"]                                    # kept sealed


# ---------------------------------------------------------------- people's rights and safety (0.23)
def test_a_person_can_erase_what_finline_holds_and_is_told_what_stays(client):
    fin = "100000000003"
    me = _me(client, fin)
    client.post("/v1/me/language", headers=me, json={"language": "en"})
    r = client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan"}).json()
    client.post(f"/v1/me/consents/{r['consent_id']}/withdraw", headers=me)                   # an ended consent
    loans = client.get("/v1/me/record", headers=me).json()["loans"]
    a_loans = [l for l in loans if l["lender_id"] == "lender-a"]
    client.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": a_loans[0]["loan_id"], "message": "Not mine.", "reason": "other"})
    out = client.post("/v1/me/erase", headers=me).json()
    assert out["deleted"].get("ended_consents") == 1 and out["deleted"].get("language") == 1
    kept = " ".join(out["kept"])
    assert "Open disputes" in kept and "proof of your consents" in kept
    assert client.app.state.service.store.verify_audit_chain()
    assert client.post("/v1/me/erase").status_code == 401


def test_people_are_told_how_long_things_are_kept_and_ended_items_are_deleted_by_age():
    from finline import retention
    c = TestClient(create_app(demo=True, secret="s"))
    kept = c.get("/v1/me/report", headers=_me(c)).json()["kept"]
    assert len(kept) == 6 and "planned: 730 days" in " ".join(kept)
    c2 = TestClient(create_app(demo=True, secret="s", keep_closed_days=730))
    assert "deleted 730 days later" in " ".join(c2.get("/v1/me/report", headers=_me(c2)).json()["kept"])
    store = c.app.state.service.store
    old = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
    for status in ("corrected", "open"):
        store.db.execute("INSERT INTO disputes (id, ts, fin_key, lender_id, loan_id, message, status, answered_at) VALUES (?,?,?,?,?,?,?,?)",
                         (f"d-{status}", old, "k", "lender-a", "L1", "m", status, old if status != "open" else None))
    out = retention.purge_closed(store.db, 30)
    assert out["disputes"] == 1
    assert [r["id"] for r in store.db.execute("SELECT id FROM disputes WHERE id LIKE 'd-%'")] == ["d-open"]


def test_no_record_is_looked_at_for_anyone_under_sixteen():
    young = (date.today() - timedelta(days=365 * 10)).isoformat()
    c = TestClient(create_app(demo=True, secret="s", identity=MockFayda(details_by_fin={
        FIN: {"birthdate": young}, "100000000002": {"birthdate": "1987-09-02"}})))
    r = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "minor"
    assert c.post("/v1/consents", headers=B, json={"fin": "100000000002", "purpose": "Loan"}).status_code == 200
    assert c.post("/v1/consents", headers=B, json={"fin": "100000000004", "purpose": "Loan"}).status_code == 200   # unknown: allowed


def test_an_overdue_dispute_escalates_once_and_the_person_is_told(tmp_path):
    from finline import jobs
    from finline.sessions import Sessions
    c = TestClient(create_app(demo=True, secret="s"))
    service = c.app.state.service
    key = service._key(FIN)
    old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    service.store.db.execute("INSERT INTO disputes (id, ts, fin_key, lender_id, loan_id, message) VALUES (?,?,?,?,?,?)",
                             ("d1", old, key, "lender-a", "L1", "wrong"))
    sessions = Sessions(service.store.db, "s")
    assert jobs.run(service, sessions)["disputes_escalated"] == 1
    assert jobs.run(service, sessions)["disputes_escalated"] == 0
    box = c.get("/v1/me/inbox", headers=_me(c)).json()
    assert box[0]["kind"] == "dispute_overdue" and "Digital Lender A" in box[0]["text"]


def test_a_fraud_report_lapses_after_two_years():
    store = ConsentStore()
    from finline.network import Network
    n = Network(store.db, "s")
    n.report_fraud("k", "lender-a", "fake ID")
    assert n.is_reported("k")
    store.db.execute("UPDATE fraud_reports SET ts = ?", ((datetime.now(timezone.utc) - timedelta(days=800)).isoformat(),))
    assert not n.is_reported("k") and n.purge_reports() == 1


def test_the_audit_and_sealing_keys_can_be_kept_apart_from_the_secret(monkeypatch):
    c = TestClient(create_app(demo=True, secret="s", audit_key="a" * 32, seal_key="b" * 32))
    pid = _passed_partner(c, monkeypatch, name="Key Bank", kind="bank")
    c.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True})
    assert c.post(f"/v1/partners/{pid}/key").json()["api_key"].startswith("fl-live-")
    assert c.app.state.service.store.verify_audit_chain()


def test_a_person_in_the_pilot_is_told_so_on_the_request(client):
    fin = next(f for f in ("100000000001", "100000000002", "100000000003", "100000000004")
               if client.post("/v1/pilot/applications", headers=B, json={"fin": f, "has_bureau_record": False}).json()["arm"] == "finline")
    client.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan"})
    me = _me(client, fin)
    assert client.get("/v1/me/consents", headers=me).json()[0]["pilot"] is False          # the pilot has not started
    client.put("/v1/admin/pilot/settings", headers=OPS, json={"sprint": 1})
    assert client.get("/v1/me/consents", headers=me).json()[0]["pilot"] is True


def test_metrics_for_monitoring_need_a_key_and_hold_no_personal_data(client):
    r = client.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan"}).json()
    client.post(f"/v1/consents/{r['consent_id']}/confirm", json={"fin": FIN, "code": r["demo_code"]})
    client.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": r["consent_id"], "amount_requested": 2000})
    body = client.get("/metrics").text                                                    # open in the demo
    values = dict(line.rsplit(" ", 1) for line in body.splitlines() if line and not line.startswith("#"))
    assert values["finline_up"] == "1" and values["finline_audit_chain_ok"] == "1" and values["finline_checks_24h"] == "1"
    assert 'finline_lender_answer_rate{lender="lender-a"}' in values and FIN not in body
    keyed = TestClient(create_app(demo=True, secret="s", metrics_key="m-key"))
    assert keyed.get("/metrics").status_code == 401 and keyed.get("/metrics", headers={"X-Metrics-Key": "m-key"}).status_code == 200
    assert keyed.get("/metrics", headers={"Authorization": "Bearer m-key"}).status_code == 200
    real = TestClient(create_app(demo=False, secret="s" * 20, db_path=":memory:"))
    assert real.get("/metrics").status_code == 404                                        # off until a key is set


def test_the_score_is_fitted_on_lenders_past_loans_and_tested_on_later_ones(tmp_path):
    pytest.importorskip("sklearn")
    from finline import fit_lenders
    from finline.score import load_model
    path = tmp_path / "mfi-made-up.csv"
    path.write_text(_made_up_file(800))
    cutoff = date.today() - timedelta(days=200)
    spec = fit_lenders.run([str(path)], test_from=cutoff)
    r = spec["report"]
    assert r["people_scored"] > 100 and 0.5 < r["auc_held_out"] < 1
    assert r["out_of_time"]["from"] == cutoff.isoformat() and r["out_of_time"]["scored"] > 0
    out = tmp_path / "model.json"
    assert fit_lenders.main([str(path), "--out", str(out)]) == 0
    model = load_model(str(out))                                                         # FINLINE_MODEL=<file> reads it
    assert model.name == "scorecard-lenders"
    with pytest.raises(ValueError):
        fit_lenders.run([str(path)], test_from=date(2000, 1, 1))                           # nothing before: too few to fit


def test_the_fayda_connection_check_times_each_step_and_hides_the_number():
    from finline import fayda_check
    fake = FakeFayda()
    fayda = fayda_platform(fake)
    report = fayda_check.run(FIN, fayda=fayda, code="246810", repeat=2)
    steps = {s["step"]: s for s in report["steps"]}
    assert steps["otp_request#1"]["ok"] and steps["otp_verify#2"]["accepted"] is True
    assert report["times_ms"]["otp_request"]["calls"] == 2 and report["fin"].endswith("0001")
    assert FIN not in json.dumps(report) and "csecret" not in json.dumps(report)
    assert report["ok"] is False and report["errors"] == ["not_configured"]                 # eSignet not set here
    bad = fayda_check.run(FIN, fayda=fayda, code="000000")
    assert next(s for s in bad["steps"] if s["step"] == "otp_verify#1")["accepted"] is False


def test_week_three_sessions_are_recorded_by_code_and_checked_against_the_pass_marks(client):
    for i in range(10):
        ok = i < 8
        r = client.post("/v1/admin/study", headers=OPS, json={
            "participant": f"P{i:02d}", "role": "applicant", "channel": "menu" if i % 2 else "app", "language": "am",
            "tasks": {"approve_request": "unaided" if ok else "helped", "lock_record": "unaided"}, "seconds": 120 + i,
            "answers": ["Bank B", "36 months"], "can_explain": ok})
        assert r.status_code == 200
    client.post("/v1/admin/study", headers=OPS, json={"participant": "O1", "role": "officer", "channel": "console",
                                                      "tasks": {"run_check": "unaided", "decide": "unaided"}})
    assert client.post("/v1/admin/study", headers=OPS, json={"participant": "Abebe Kebede", "role": "applicant", "channel": "app"}).status_code == 400
    assert client.post("/v1/admin/study", headers=OPS, json={"participant": "P99", "role": "applicant", "channel": "app",
                                                             "tasks": {"run_check": "unaided"}}).status_code == 400
    s = client.get("/v1/admin/study", headers=OPS).json()["summary"]
    assert s["applicants"] == 10 and s["consent_unaided_and_explained"] == 0.8 and s["applicant_pass"] is True
    assert s["officers_unaided"] is True and s["basic_phone_share"] == 0.5 and s["tasks"]["approve_request"] == {"unaided": 8, "helped": 2}
    assert client.get("/v1/admin/study", headers=B).status_code == 403


def test_the_restore_drill_checks_the_audit_chain_and_the_recorded_heads(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("drill_verify", Path(__file__).resolve().parent.parent / "deploy" / "drill_verify.py")
    drill = importlib.util.module_from_spec(spec); spec.loader.exec_module(drill)
    from finline.identity import KeyRing
    db = str(tmp_path / "restored.db")
    store = ConsentStore(db, chain_key=KeyRing("s").audit_key())
    for i in range(3):
        store.log("check", detail={"i": i})
    heads = tmp_path / "heads.jsonl"
    heads.write_text(json.dumps(store.head()) + "\n")
    ok, text = drill.verify(db, str(heads), env={"FINLINE_SECRET": "s"})
    assert ok and "1 of 1 recorded heads found" in text
    assert drill.verify(db, None, env={"FINLINE_SECRET": "wrong"})[0] is False             # wrong key: the chain does not check
    heads.write_text(json.dumps({"hash": "not-in-the-trail"}) + "\n")
    assert drill.verify(db, str(heads), env={"FINLINE_SECRET": "s"})[0] is False            # a rewritten trail is caught


# ---------------------------------------------------------------- webhooks and platform partners (integrations.py)
class _Receiver:
    """A lender's webhook receiver, for tests: records each delivery; can be told to fail."""
    def __init__(self):
        import httpx
        self.got, self.fail = [], False
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request):
        import httpx
        if self.fail:
            return httpx.Response(503)
        self.got.append({"url": str(request.url), "sig": request.headers["FINline-Signature"], "body": request.content})
        return httpx.Response(200)


def _hooked_app():
    r = _Receiver()
    c = TestClient(create_app(demo=True, secret="s", webhook_transport=r.transport, webhook_background=False))
    return c, r


def test_a_lender_is_told_by_signed_webhook_when_the_applicant_agrees_and_a_check_runs():
    from finline.integrations import verify
    c, r = _hooked_app()
    assert c.put("/v1/lender/webhooks", headers={"X-Lender-Key": "officer-key"}, json={"url": "https://x"}).status_code == 401
    assert c.put("/v1/lender/webhooks", headers=B, json={"url": "http://hooks.example.et/x"}).status_code == 400   # https only
    hook = c.put("/v1/lender/webhooks", headers=B, json={"url": "http://127.0.0.1:9/hook"}).json()                 # local: demo only
    secret = hook["secret"]
    assert secret.startswith("whsec_") and "secret" not in c.get("/v1/lender/webhooks", headers=B).json()["endpoint"]
    req = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan"}).json()
    c.post(f"/v1/consents/{req['consent_id']}/confirm", json={"fin": FIN, "code": req["demo_code"]})
    c.post("/v1/checks", headers=B, json={"fin": FIN, "consent_id": req["consent_id"], "amount_requested": 3000})
    assert c.app.state.integrations.deliver_due() == {"sent": 2, "failed": 0}
    events = [json.loads(g["body"]) for g in r.got]
    assert [e["type"] for e in events] == ["consent.agreed", "check.completed"]
    assert events[0]["data"]["consent_id"] == req["consent_id"] and events[1]["data"]["band"] in ("strong", "fair", "weak")
    assert all(verify(secret, g["body"], g["sig"]) for g in r.got) and not verify("whsec_wrong", r.got[0]["body"], r.got[0]["sig"])
    assert all(FIN not in g["body"].decode() for g in r.got)                                 # never a Fayda number
    assert c.app.state.integrations.deliver_due() == {"sent": 0, "failed": 0}                # each sent once
    other = c.post("/v1/consents", headers={"X-Lender-Key": "demo-key-a"}, json={"fin": FIN, "purpose": "Loan"}).json()
    c.post(f"/v1/consents/{other['consent_id']}/confirm", json={"fin": FIN, "code": other["demo_code"]})
    assert c.app.state.integrations.deliver_due()["sent"] == 0                               # another lender's events stay its own


def test_a_failed_webhook_is_retried_later_and_a_test_ping_works(monkeypatch):
    import finline.integrations as integ
    c, r = _hooked_app()
    c.put("/v1/lender/webhooks", headers=B, json={"url": "http://127.0.0.1:9/hook", "events": ["dispute.opened"]})
    assert c.post("/v1/lender/webhooks/test", headers=B).json()["queued"] == 1               # ping, whatever the events
    r.fail = True
    assert c.app.state.integrations.deliver_due() == {"sent": 0, "failed": 1}
    assert c.app.state.integrations.deliver_due() == {"sent": 0, "failed": 0}                # not due again for a minute
    later = datetime.now(timezone.utc) + timedelta(minutes=2)
    monkeypatch.setattr(integ, "_now", lambda: later)
    r.fail = False
    assert c.app.state.integrations.deliver_due() == {"sent": 1, "failed": 0}
    recent = c.get("/v1/lender/webhooks", headers=B).json()["endpoint"]["recent"]
    assert recent[0]["type"] == "ping" and recent[0]["attempts"] == 2 and recent[0]["delivered_at"]
    req = c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan"}).json()     # not subscribed: nothing sent
    c.post(f"/v1/consents/{req['consent_id']}/confirm", json={"fin": FIN, "code": req["demo_code"]})
    assert c.app.state.integrations.deliver_due()["sent"] == 0


def test_a_platform_acts_only_for_lenders_that_let_it_in_and_gets_their_events():
    c, r = _hooked_app()
    made = c.post("/v1/admin/platforms", headers=OPS, json={"name": "Abay Lending Platform (made up)"}).json()
    P = {"X-Lender-Key": made["api_key"]}
    assert made["platform_id"] == "pf-abay-lending-platform"
    assert c.post("/v1/consents", headers=P, json={"fin": FIN, "purpose": "Loan"}).json()["detail"]["code"] == "on_behalf"
    asB = {**P, "X-On-Behalf-Of": "lender-b"}
    assert c.post("/v1/consents", headers=asB, json={"fin": FIN, "purpose": "Loan"}).json()["detail"]["code"] == "not_granted"
    assert c.put(f"/v1/lender/platforms/{made['platform_id']}", headers=B, json={"role": "officer"}).json()["role"] == "officer"
    c.put("/v1/platform/webhooks", headers=P, json={"url": "http://127.0.0.1:9/platform"})
    req = c.post("/v1/consents", headers=asB, json={"fin": FIN, "purpose": "Loan via platform"}).json()
    assert req["status"] == "pending"
    c.post(f"/v1/consents/{req['consent_id']}/confirm", json={"fin": FIN, "code": req["demo_code"]})
    out = c.post("/v1/checks", headers={**asB, "X-Staff-Id": "agent-7"}, json={"fin": FIN, "consent_id": req["consent_id"], "amount_requested": 2000}).json()
    assert out["usable"]
    staff = json.loads(c.app.state.service.store.db.execute("SELECT detail FROM audit WHERE event = 'check' ORDER BY seq DESC LIMIT 1").fetchone()["detail"])["staff"]
    assert staff == "platform:pf-abay-lending-platform/agent-7"                              # the audit trail names the platform
    assert c.get(f"/v1/lender/billing/{datetime.now(timezone.utc).strftime('%Y-%m')}", headers=asB).status_code == 403   # officer only
    assert c.put(f"/v1/lender/platforms/{made['platform_id']}", headers=asB, json={"role": "manager"}).status_code == 403
    c.app.state.integrations.deliver_due()
    got = [json.loads(g["body"]) for g in r.got if g["url"].endswith("/platform")]
    assert {e["type"] for e in got} == {"consent.agreed", "check.completed"} and all(e["lender_id"] == "lender-b" for e in got)
    assert c.get("/v1/platform/me", headers=P).json()["lenders"][0]["name"] == "Bank B"
    assert c.delete(f"/v1/lender/platforms/{made['platform_id']}", headers=B).json()["revoked"]
    assert c.post("/v1/consents", headers=asB, json={"fin": FIN, "purpose": "Loan"}).status_code == 403
    key2 = c.post(f"/v1/admin/platforms/{made['platform_id']}/new-key", headers=OPS).json()["api_key"]
    assert c.get("/v1/platform/me", headers=P).status_code == 401 and c.get("/v1/platform/me", headers={"X-Lender-Key": key2}).status_code == 200
    c.post(f"/v1/admin/platforms/{made['platform_id']}/off", headers=OPS)
    assert c.get("/v1/platform/me", headers={"X-Lender-Key": key2}).status_code == 401


def test_a_corrected_record_and_a_new_dispute_reach_the_right_lenders_by_webhook():
    c, r = _hooked_app()
    A = {"X-Lender-Key": "demo-key-a"}
    c.put("/v1/lender/webhooks", headers=A, json={"url": "http://127.0.0.1:9/a"})
    c.put("/v1/lender/webhooks", headers=B, json={"url": "http://127.0.0.1:9/b"})
    fin = "100000000003"
    req = c.post("/v1/consents", headers=B, json={"fin": fin, "purpose": "Loan"}).json()
    c.post(f"/v1/consents/{req['consent_id']}/confirm", json={"fin": fin, "code": req["demo_code"]})
    c.post("/v1/checks", headers=B, json={"fin": fin, "consent_id": req["consent_id"], "amount_requested": 3000})
    me = _me(c, fin)
    loan = next(l for l in c.get("/v1/me/record", headers=me).json()["loans"] if l["lender_id"] == "lender-a")
    c.post("/v1/me/disputes", headers=me, json={"lender_id": "lender-a", "loan_id": loan["loan_id"], "message": "Paid on time.", "reason": "paid_on_time"})
    d = next(x for x in c.get("/v1/lender/disputes", headers=A).json() if x["status"] == "open")
    c.post(f"/v1/lender/disputes/{d['id']}/answer", headers=A, json={"outcome": "corrected", "answer": "Fixed."})
    c.app.state.integrations.deliver_due()
    to = lambda end: [json.loads(g["body"])["type"] for g in r.got if g["url"].endswith(end)]
    assert "dispute.opened" in to("/a") and "record.corrected" in to("/b") and "record.corrected" not in to("/a")


def test_the_lender_console_can_be_shown_in_amharic_from_the_translation_tables(client):
    from finline.i18n import TEXT
    am = client.get("/v1/labels?page=console&language=am").json()["phrases"]
    assert am["New check"] == "አዲስ ፍተሻ" and am["Approve"] == "አጽድቅ" and len(am) >= 130
    assert client.get("/v1/labels?page=console&language=en").json()["phrases"] == {}
    assert all(k.startswith("console.") and set(v) >= {"en", "am"} for k, v in TEXT.items() if k.startswith("console."))
    html = Path("web/console.html").read_text()
    for phrase in ("Send the request", "Waiting for the applicant", "Decline and send the notice", "What shaped the score"):
        assert phrase in html and phrase in am                                              # every swapped phrase is really on the page


def test_pages_are_sent_compressed_for_slow_phone_connections(client):
    for path in ("/app", "/assets/finline.css", "/v1/labels?page=app&language=am"):
        r = client.get(path, headers={"Accept-Encoding": "gzip"})
        assert r.status_code == 200 and r.headers.get("content-encoding") == "gzip", path


def test_a_demo_on_a_public_server_refuses_private_addresses():
    c = TestClient(create_app(demo=True, secret="s", hosted_demo=True))
    r = c.put("/v1/lender/webhooks", headers=B, json={"url": "http://127.0.0.1:9/hook"})
    assert r.status_code == 400
    assert c.put("/v1/lender/webhooks", headers=B, json={"url": "https://10.0.0.5/hook"}).status_code == 400
    assert TestClient(create_app(demo=True, secret="s")).put("/v1/lender/webhooks", headers=B, json={"url": "http://127.0.0.1:9/hook"}).status_code == 200


# ---------------------------------------------------------------- security review, 30 November 2026: fixes stay fixed
def test_a_platform_cannot_manage_console_accounts_even_as_manager(client):
    plat = client.post("/v1/admin/platforms", headers=OPS, json={"name": "Core Vendor (made up)"}).json()
    client.put(f"/v1/lender/platforms/{plat['platform_id']}", headers=B, json={"role": "manager"})
    P = {"X-Lender-Key": plat["api_key"], "X-On-Behalf-Of": "lender-b"}
    r = client.post("/v1/console/team", headers=P, json={"username": "ghost@b", "name": "Ghost", "role": "manager", "password": "ghost-password-1"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "lender_only"
    assert client.post("/v1/console/team/anyone/reset", headers=P).status_code == 403
    assert client.post("/v1/console/team/anyone/active", headers=P, json={"active": False}).status_code == 403


def test_switching_a_lender_off_also_stops_the_platforms_it_let_in(client, monkeypatch):
    pid = _passed_partner(client, monkeypatch)
    client.post(f"/v1/admin/partners/{pid}/switch-on", headers=OPS, json={"licence_checked": True})
    key = client.post(f"/v1/partners/{pid}/key").json()
    lid, M = key["lender_id"], {"X-Lender-Key": key["api_key"]}
    plat = client.post("/v1/admin/platforms", headers=OPS, json={"name": "Core Vendor (made up)"}).json()
    client.put(f"/v1/lender/platforms/{plat['platform_id']}", headers=M, json={"role": "officer"})
    P = {"X-Lender-Key": plat["api_key"], "X-On-Behalf-Of": lid}
    assert client.get("/v1/lender/requests", headers=P).status_code == 200
    client.post(f"/v1/admin/members/{lid}/off", headers=OPS, json={"reason": "Licence withdrawn (made up)"})
    assert client.get("/v1/lender/requests", headers=P).status_code == 403
    assert client.get("/v1/platform/me", headers={"X-Lender-Key": plat["api_key"]}).json()["lenders"] == []


def test_a_dispute_needs_a_real_loan_and_cannot_be_repeated_after_the_lender_answers(client):
    fin = "100000000004"
    me = signed_in(client, fin)
    loan = next(l for l in client.get("/v1/me/record", headers=me).json()["loans"] if l["lender_id"] == "lender-a")
    body = {"lender_id": "lender-a", "loan_id": loan["loan_id"], "message": "This is wrong.", "reason": "other"}
    assert client.post("/v1/me/disputes", headers=me, json={**body, "loan_id": "NO-SUCH-LOAN"}).status_code == 400
    assert client.post("/v1/me/disputes", headers=me, json=body).status_code == 200
    assert client.post("/v1/me/disputes", headers=me, json=body).status_code == 400          # already open
    d = next(x for x in client.get("/v1/lender/disputes", headers=A).json() if x["status"] == "open")
    client.post(f"/v1/lender/disputes/{d['id']}/answer", headers=A, json={"outcome": "upheld", "answer": "Our records are right."})
    again = client.post("/v1/me/disputes", headers=me, json=body)
    assert again.status_code == 400 and "human review" in again.json()["detail"]["message"]
    erased = client.post("/v1/me/erase", headers=me).json()
    assert "keep.why_upheld_disputes" in str(erased) or any("answered as correct" in k for k in map(str, erased.get("kept", [])))


def test_the_test_area_is_off_on_a_real_server_and_cannot_change_its_settings(tmp_path):
    from finline import i18n
    real = TestClient(create_app(demo=False, secret="s" * 40, db_path=str(tmp_path / "a.db")))
    assert real.get("/test/demo/console-accounts").status_code == 404
    opened = TestClient(create_app(demo=False, secret="s" * 40, db_path=str(tmp_path / "b.db"), test_area=True,
                                   holidays="2026-12-25"))
    r = opened.put("/test/v1/lender/webhooks", headers=B, json={"url": "http://127.0.0.1:9/hook"})
    assert r.status_code == 400                                                      # no private addresses from the test area
    from finline import deadlines
    assert i18n.SHOW_DRAFTS is False and date(2026, 12, 25) in deadlines._extra       # the real app's settings stand


def test_a_two_step_code_works_once_and_a_new_password_ends_other_sessions(client):
    from finline.staff import totp
    import time as _t
    login = lambda **k: client.post("/v1/console/login", json={"username": "manager@bankb", "password": "demo-manager-pass", **k})
    tok = login().json()["token"]
    S = {"Authorization": "Bearer " + tok}
    st = client.post("/v1/console/two-step/start", headers=S).json()
    client.post("/v1/console/two-step/confirm", headers=S, json={"code": totp(st["secret"], _t.time())})
    code = totp(st["secret"], _t.time() + 30)                     # the next step's code: not yet used by the confirm
    first = login(code=code)
    assert first.status_code == 200
    again = login(code=code)
    assert again.status_code == 401 and again.json()["detail"]["code"] == "bad_code"     # an overheard code is spent
    other = {"Authorization": "Bearer " + first.json()["token"]}
    assert client.post("/v1/console/password", headers=S, json={"old": "demo-manager-pass", "new": "a-new-long-password-1"}).status_code == 200
    assert client.get("/v1/console/me", headers=other).status_code == 401                # the other session ended
    assert client.get("/v1/console/me", headers=S).status_code == 200                    # the one that changed it stays


def test_the_public_demo_accepts_only_made_up_people_and_keeps_shared_accounts_safe():
    c = TestClient(create_app(demo=True, secret="s", hosted_demo=True))
    assert c.post("/v1/consents", headers=B, json={"fin": "987654321098", "purpose": "Loan"}).json()["detail"]["code"] == "test_people_only"
    assert c.post("/v1/consents", headers=B, json={"fin": FIN, "purpose": "Loan"}).status_code == 200
    assert c.post("/v1/console/team/anyone/reset", headers=B).json()["detail"]["code"] == "demo_frozen"
    assert c.put("/v1/admin/pilot/settings", headers=OPS, json={"sprint": 1, "max_people_per_lender": 1}).status_code == 403
    assert c.get("/v1/admin/platforms", headers=OPS).status_code == 200                       # reading is fine
    assert c.post("/v1/consents", headers=B, content=b"x" * 1_100_000).status_code == 413



def _b64jwk(key) -> str:
    import base64
    n = key.private_numbers()
    i = lambda x: jose.b64url(x.to_bytes((x.bit_length() + 7) // 8, "big"))
    jwk = {"kty": "RSA", "n": i(n.public_numbers.n), "e": i(n.public_numbers.e), "d": i(n.d), "p": i(n.p), "q": i(n.q),
           "dp": i(n.dmp1), "dq": i(n.dmq1), "qi": i(n.iqmp)}
    return base64.b64encode(json.dumps(jwk).encode()).decode()


def test_verifayda_v1_8_base64_jwk_keys_encrypted_details_and_the_test_area_people():
    """As Fayda's test area works: the client key as a base64 JWK, user information encrypted (JWE), names per
    language, the return to http://localhost:3000/callback, and a published test person shown as a made-up one."""
    fake = FakeESignet(fin="3078213602903794")                      # a 16-digit test-area number, not a FIN
    fake.pss = True                                                   # the test area signs its ID tokens with PS256
    enc = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    fake.enc_pub = enc.public_key()
    base = fake.settings()
    settings = ESignetSettings(base.base_url, base.client_id, _b64jwk(fake.rp_key), "http://localhost:3000/callback",
                               userinfo_key=_b64jwk(enc), ui_locales="en", test_people={"3078213602903794": FIN})
    es = ESignet(settings, transport=httpx.MockTransport(fake.handler))
    c = TestClient(create_app(demo=True, secret="s", esignet=es))
    loc = c.get("/v1/me/fayda/start", follow_redirects=False).headers["location"]
    q = parse_qs(urlparse(loc).query)
    assert q["ui_locales"] == ["en"] and q["claims_locales"] == ["en am"] and q["redirect_uri"] == ["http://localhost:3000/callback"]
    code, state = fake.authorize(loc)
    back = c.get(f"/callback?code={code}&state={state}", follow_redirects=False).headers["location"]
    assert back.startswith("/me#ticket="), back                    # opened the JWE, checked the JWS inside, mapped the person
    assert "name" in es.last_claim_names and "individual_id" in es.last_claim_names
    tok = c.post("/v1/me/session/ticket", json={"ticket": back.split("ticket=", 1)[1]}).json()["token"]
    assert c.get("/v1/me/record", headers={"Authorization": f"Bearer {tok}"}).status_code == 200


def test_every_published_sign_in_error_reaches_the_person_in_plain_words():
    fake = FakeESignet()
    c = TestClient(create_app(demo=True, secret="s", esignet=ESignet(fake.settings(), transport=httpx.MockTransport(fake.handler))))
    reasons = c.get("/v1/me/fayda/reasons").json()
    for err in ("consent_request_rejected", "consent_details_rejected", "transaction_timeout", "invalid_transaction",
                "invalid_accepted_claim", "invalid_permitted_scope"):
        state = parse_qs(urlparse(c.get("/v1/me/fayda/start", follow_redirects=False).headers["location"]).query)["state"][0]
        back = c.get(f"/v1/me/fayda/callback?error={err}&state={state}", follow_redirects=False).headers["location"]
        assert back == f"/me#fayda=failed&reason={err}" and reasons[err]
    fake.mode = "forged"
    code, state = fake.authorize(c.get("/v1/me/fayda/start", follow_redirects=False).headers["location"])
    fake.codes[code] = ("x", "y")                                    # a wrong verifier: Fayda answers invalid_grant
    back = c.get(f"/v1/me/fayda/callback?code={code}&state={state}", follow_redirects=False).headers["location"]
    assert back == "/me#fayda=failed&reason=invalid_grant"


def test_sign_in_failure_reasons_come_in_the_persons_language(client):
    am = client.get("/v1/me/fayda/reasons?language=am").json()
    en = client.get("/v1/me/fayda/reasons?language=en").json()
    assert set(am) == set(en) >= {"consent_request_rejected", "invalid_grant", "no_fin", "expired"}
    assert am["consent_request_rejected"] != en["consent_request_rejected"] and "ፋይዳ" in am["consent_request_rejected"]


def test_the_uci_evidence_script_reads_a_card_holders_six_months_as_one_loan():
    import importlib.util
    spec = importlib.util.spec_from_file_location("uci", "tools/evidence/uci_taiwan.py")
    uci = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uci)
    row = {"ID": "1", "LIMIT_BAL": "50000", "BILL_AMT1": "1200", "PAY_6": "-2", "PAY_5": "-1", "PAY_4": "0", "PAY_3": "1",
           "PAY_2": "2", "PAY_0": "3", **{f"PAY_AMT{i}": "100" for i in range(1, 7)}}
    loan = uci.to_loan(row)
    assert len(loan.instalments) == 5                                     # -2: no spending that month, left out
    assert loan.instalments[0].paid == loan.instalments[0].due             # -1: paid on time
    assert loan.instalments[2].days_late(uci.AS_OF) == 30                  # 1 month late
    assert loan.instalments[-1].paid is None                               # 3 months late in September: still unpaid
    assert uci.auc([0.9, 0.8], [0.1, 0.2]) == 1.0 and uci.auc([0.5], [0.5]) == 0.5


def test_a_jwk_with_a_wrong_crt_shortcut_still_loads_because_the_shortcuts_are_worked_out_again():
    import base64
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    good = json.loads(base64.b64decode(_b64jwk(k)))
    bad = {**good, "qi": jose.b64url((12345).to_bytes(2, "big"))}           # as in the published test-area key
    loaded = jose.load_private_key(base64.b64encode(json.dumps(bad).encode()).decode())
    assert loaded.private_numbers().d == k.private_numbers().d
    with pytest.raises(jose.JoseError):
        jose.load_private_key(json.dumps({**good, "p": good["q"], "q": good["q"]}))   # p times q is not n
