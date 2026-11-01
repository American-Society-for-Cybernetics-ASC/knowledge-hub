import uuid

from fastapi.testclient import TestClient
import pytest
from datetime import datetime, timezone

from payments.routes import (
    PostMockPaymentProvider,
    PostPaymentOption,
    PostStripePaymentProvider,
)
from database.products import DonationProduct

from .conftest import TEST_USER_ID
from payments.payment import PaymentStatus, Payment
from payments.transactions.stripe_transaction import StripeTransaction
from payments.module import PaymentsModule

# Test Resources


class MockPaymentIntent:
    def __init__(self, id: str = "", status: str = "", client_secret: str = "") -> None:
        self.id = id
        self.status = status
        self.client_secret = client_secret


def mock_create(**kwargs):
    return MockPaymentIntent(id="pi_test_id", client_secret="pi_test_client_secret")


def mock_retrieve(payment_id):
    return MockPaymentIntent(status="pending")


@pytest.fixture()
def mock_stripe_transaction(monkeypatch, mock_payment):
    with monkeypatch.context() as m:
        m.setattr(
            "payments.transactions.stripe_transaction.PaymentIntent.create", mock_create
        )
        yield StripeTransaction.create_one_off(mock_payment)


@pytest.fixture()
def mock_payment(mock_get_session) -> Payment:
    with mock_get_session() as session:
        payment = PaymentsModule().add_payment(
            session, DonationProduct(user_id=TEST_USER_ID, amount=10010)
        )
        session.commit()
        return payment


def test_config(test_server: TestClient):
    response = test_server.post(
        "/payments/providers",
        json=PostPaymentOption(
            name="example",
            description="example provider",
            provider=PostMockPaymentProvider(),
        ).model_dump(mode="json"),
    )

    assert response.status_code == 200

    response = test_server.get("/payments/providers")
    assert response.status_code == 200
    assert response.json()[0]["provider"] == "mock"


def test_donation(test_server: TestClient):
    response = test_server.post("/payments/payments/donate", json={"amount": 10010})
    assert response.status_code == 200
    assert "id" in response.json()

    response = test_server.get(f"/payments/payments/{response.json()['id']}")
    assert response.status_code == 200
    assert response.json()["amount"] == 10010
    assert response.json()["product_description"] == "Donation"


def test_transaction(
    test_server, mock_payment_provider: uuid.UUID, mock_payment: Payment
):
    response = test_server.post(
        "/payments/transactions",
        json={
            "provider_id": str(mock_payment_provider),
            "payment_id": str(mock_payment.id),
        },
    )
    assert response.status_code == 200
    assert "id" in response.json()

    id = response.json()["id"]
    response = test_server.post(
        f"/payments/transactions/{id}/confirm",
    )
    assert response.status_code == 200

    response = test_server.get(
        f"/payments/payments/{str(mock_payment.id)}",
    )
    assert response.status_code == 200
    assert response.json()["status"] == PaymentStatus.SUCCEEDED


def test_repeat_transactions_fail(
    test_server, mock_payment_provider: uuid.UUID, mock_payment: Payment
):
    response = test_server.post(
        "/payments/transactions",
        json={
            "provider_id": str(mock_payment_provider),
            "payment_id": str(mock_payment.id),
        },
    )
    assert response.status_code == 200
    assert "id" in response.json()
    id = response.json()["id"]

    # Currently in progress
    response = test_server.post(
        "/payments/transactions",
        json={
            "provider_id": str(mock_payment_provider),
            "payment_id": str(mock_payment.id),
        },
    )
    assert response.status_code == 400

    response = test_server.post(
        f"/payments/transactions/{id}/confirm",
    )
    assert response.status_code == 200

    # Already succeeded
    response = test_server.post(
        "/payments/transactions",
        json={
            "provider_id": str(mock_payment_provider),
            "payment_id": str(mock_payment.id),
        },
    )
    assert response.status_code == 400


# Stripe Transaction Tests


def test_stripe_create_one_off_calls_stripe_with_parameters(
    monkeypatch, mock_payment: Payment
):
    calls = {}

    def mock_create_and_record(**kwargs):
        calls.update(kwargs)
        return MockPaymentIntent(id="pi_test_id", client_secret="pi_test_client_secret")

    with monkeypatch.context() as m:
        m.setattr(
            "payments.transactions.stripe_transaction.PaymentIntent.create",
            mock_create_and_record,
        )

        transaction = StripeTransaction.create_one_off(mock_payment)

        assert calls == {
            "amount": 10010,
            "currency": mock_payment.currency,
            "automatic_payment_methods": {"enabled": True},
        }
        assert transaction.payment_id == "pi_test_id"
        assert transaction.client_secret == "pi_test_client_secret"


def test_stripe_check_always_calls_stripe(monkeypatch, mock_stripe_transaction):
    call_count = 0

    def mock_retrieve_and_count(payment_id):
        nonlocal call_count
        call_count += 1
        return MockPaymentIntent(status="pending")

    monkeypatch.setattr(
        "payments.transactions.stripe_transaction.PaymentIntent.retrieve",
        mock_retrieve_and_count,
    )

    mock_stripe_transaction.check_status()
    mock_stripe_transaction.check_status()

    assert call_count == 2


# Stripe Payment Provider Tests


def test_stripe_provider_create_one_off_returns_stripe_transaction(
    monkeypatch, test_server, mock_payment
):
    with monkeypatch.context() as m:
        m.setattr(
            "payments.transactions.stripe_transaction.PaymentIntent.create", mock_create
        )

        response = test_server.post(
            "/payments/providers",
            json=PostPaymentOption(
                name="example",
                description="example provider",
                provider=PostStripePaymentProvider(
                    api_key="", publishable_key="", webhook_secret=""
                ),
            ).model_dump(mode="json"),
        )
        assert response.status_code == 200
        provider_id = response.json()["id"]

        response = test_server.post(
            "/payments/transactions",
            json={"provider_id": str(provider_id), "payment_id": str(mock_payment.id)},
        )
        assert response.status_code == 200
        assert response.json()["data"]["transaction_type"] == "stripe"


@pytest.fixture
def payment_history(mock_get_session):
    # Create a set of payments for testing
    with mock_get_session() as session:
        session.add_all(
            [
                DonationProduct(
                    id=uuid.UUID(int=index),
                    user_id=TEST_USER_ID,
                    timestamp=datetime(2026, 1, index, tzinfo=timezone.utc),
                    amount=amount,
                    currency="usd",
                    status=status,
                )
                for index, (amount, status) in enumerate(
                    [
                        (300, PaymentStatus.PENDING),
                        (100, PaymentStatus.SUCCEEDED),
                        (200, PaymentStatus.FAILED),
                        (400, PaymentStatus.PENDING),
                    ],
                    start=1,
                )
            ]
        )
        session.commit()


def test_payment_list_pages_newest_first(test_server, payment_history):
    response = test_server.get("/payments", params={"page_size": 2})
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert [p["amount"] for p in response.json()["items"]] == [400, 200]

    response = test_server.get("/payments", params={"page": 1, "page_size": 2})
    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert [p["amount"] for p in response.json()["items"]] == [100, 300]


@pytest.mark.parametrize(
    "sort, asc_ids",
    [
        ("timestamp", [1, 2, 3, 4]),
        ("amount", [2, 3, 1, 4]),
    ],
)
@pytest.mark.parametrize("order", ["asc", "desc"])
def test_payment_list_sort(test_server, payment_history, sort, asc_ids, order):
    response = test_server.get("/payments", params={"sort": sort, "order": order})
    assert response.status_code == 200
    expected = asc_ids if order == "asc" else list(reversed(asc_ids))
    assert [p["id"] for p in response.json()["items"]] == [
        str(uuid.UUID(int=index)) for index in expected
    ]


@pytest.mark.parametrize("order", ["asc", "desc"])
def test_payment_list_sort_status(test_server, payment_history, order):
    response = test_server.get("/payments", params={"sort": "status", "order": order})
    assert response.status_code == 200
    statuses = [p["status"] for p in response.json()["items"]]
    assert statuses == sorted(statuses, reverse=order == "desc")


def test_payment_list_unknown_sort(test_server, payment_history):
    response = test_server.get("/payments", params={"sort": "unknown"})
    assert response.status_code == 400


def test_payment_list_invalid_status(test_server):
    response = test_server.get("/payments", params={"status": "invalid"})
    assert response.status_code == 422


def test_payment_list_empty(test_server):
    response = test_server.get("/payments")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


@pytest.mark.parametrize(
    "params",
    [
        {"page": -1},
        {"page_size": 0},
        {"page_size": 101},
        {"order": "invalid"},
    ],
)
def test_payment_list_invalid_pagination(test_server, params):
    assert test_server.get("/payments", params=params).status_code == 422
