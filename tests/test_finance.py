import datetime

import pytest
from sqlalchemy import select, text

from app.core.security import create_access_token
from app.finance.migrations import (
    normalize_finance_amounts,
    remove_legacy_finance_types,
)
from app.finance.model import Finance, FinanceHistory, FinanceMonth, FinanceType
from app.finance.seed import DEFAULT_FINANCE_TYPES, seed_finance_types
from app.user.model import User

TODAY = datetime.date(2026, 12, 1)
START_DATE = TODAY
END_DATE = TODAY + datetime.timedelta(days=30)


async def _make_user(db, email: str) -> User:
    user = User(
        username=email.split("@")[0],
        email=email,
        hashed_password="x",
        email_verified=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def _auth(user: User) -> dict:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


async def _make_finance(
    db,
    owner: User,
    title: str = "Rent",
    type_name: str = "expense",
    amount: float = 100.0,
) -> tuple[Finance, FinanceMonth, FinanceType]:
    finance_type = FinanceType(name=f"{type_name}-{title}")
    db.add(finance_type)
    await db.flush()

    finance = Finance(
        owner_id=owner.id,
        finance_type_id=finance_type.id,
        title=title,
    )
    db.add(finance)
    await db.flush()

    month = FinanceMonth(
        finance_id=finance.id,
        start_date=START_DATE,
        end_date=END_DATE,
        amount=amount,
    )
    db.add(month)
    await db.commit()
    await db.refresh(finance)
    await db.refresh(month)
    await db.refresh(finance_type)
    return finance, month, finance_type


@pytest.mark.asyncio
async def test_update_finance_block_uses_path_id(client, db):
    me = await _make_user(db, "me@example.com")
    finance, month, finance_type = await _make_finance(db, me)
    payload = {
        "title": "Updated rent",
        "amount": 250.0,
        "finance_type": finance_type.name,
        "start_date": START_DATE.isoformat(),
        "end_date": END_DATE.isoformat(),
    }

    response = await client.put(
        f"/finance/update-finance-block/{finance.id}",
        json=payload,
        headers=_auth(me),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == finance.id
    assert body["title"] == "Updated rent"
    assert body["amount"] == 250.0
    assert body["finance_type"] == finance_type.name

    await db.refresh(finance)
    await db.refresh(month)
    assert finance.title == "Updated rent"
    assert finance.finance_type_id == finance_type.id
    assert month.amount == 250.0


@pytest.mark.asyncio
async def test_update_finance_block_ignores_body_id(client, db):
    me = await _make_user(db, "me@example.com")
    finance, month, finance_type = await _make_finance(db, me)
    payload = {
        "id": 999999,
        "title": "Path wins",
        "amount": 300.0,
        "finance_type": finance_type.name,
        "start_date": START_DATE.isoformat(),
        "end_date": END_DATE.isoformat(),
    }

    response = await client.put(
        f"/finance/update-finance-block/{finance.id}",
        json=payload,
        headers=_auth(me),
    )

    assert response.status_code == 200
    assert response.json()["id"] == finance.id
    await db.refresh(finance)
    assert finance.title == "Path wins"


@pytest.mark.asyncio
async def test_update_finance_block_hides_other_users_block(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    finance, _, finance_type = await _make_finance(db, other, title="Theirs")
    payload = {
        "title": "Hacked",
        "amount": 1.0,
        "finance_type": finance_type.name,
        "start_date": START_DATE.isoformat(),
        "end_date": END_DATE.isoformat(),
    }

    response = await client.put(
        f"/finance/update-finance-block/{finance.id}",
        json=payload,
        headers=_auth(me),
    )

    assert response.status_code == 404
    await db.refresh(finance)
    assert finance.title == "Theirs"


@pytest.mark.asyncio
async def test_update_money_uses_path_id_and_creates_history(client, db):
    me = await _make_user(db, "me@example.com")
    finance, month, finance_type = await _make_finance(db, me, amount=100.0)

    response = await client.patch(
        f"/finance/change-amount/{finance.id}",
        params={"current_date": TODAY.isoformat()},
        json={
            "id": 999999,
            "amount": 25.0,
            "title": "Coffee",
            "finance_type": finance_type.name,
        },
        headers=_auth(me),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == finance.id
    assert body["amount"] == 125.0

    await db.refresh(month)
    assert month.amount == 125.0

    history = (
        await db.scalars(
            select(FinanceHistory).where(FinanceHistory.owner_id == me.id)
        )
    ).all()
    assert len(history) == 1
    assert history[0].title == "Coffee"
    assert history[0].amount == 25.0
    assert history[0].finance_type_id == finance_type.id


@pytest.mark.asyncio
async def test_update_money_allows_only_amount(client, db):
    me = await _make_user(db, "me@example.com")
    finance, month, _ = await _make_finance(db, me, amount=50.0)

    response = await client.patch(
        f"/finance/change-amount/{finance.id}",
        params={"current_date": TODAY.isoformat()},
        json={"amount": 10.0},
        headers=_auth(me),
    )

    assert response.status_code == 200
    assert response.json()["amount"] == 60.0
    await db.refresh(month)
    assert month.amount == 60.0

    history = (
        await db.scalars(select(FinanceHistory).where(FinanceHistory.owner_id == me.id))
    ).one()
    assert history.title == finance.title


@pytest.mark.asyncio
async def test_update_money_hides_other_users_block(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    finance, _, _ = await _make_finance(db, other, title="Theirs")

    response = await client.patch(
        f"/finance/change-amount/{finance.id}",
        params={"current_date": TODAY.isoformat()},
        json={"amount": 10.0},
        headers=_auth(me),
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_seed_finance_types_is_idempotent(engine):
    async with engine.begin() as conn:
        await seed_finance_types(conn)
        await seed_finance_types(conn)

    async with engine.connect() as conn:
        names = (
            await conn.execute(text("select name from finance_type order by name"))
        ).scalars().all()

    assert names == sorted(DEFAULT_FINANCE_TYPES)


@pytest.mark.asyncio
async def test_create_finance_block_with_seeded_type(client, db):
    me = await _make_user(db, "me@example.com")
    await seed_finance_types(db)
    await db.commit()

    payload = {
        "title": "Rent",
        "amount": 1200.0,
        "finance_type": "outcome",
        "start_date": START_DATE.isoformat(),
        "end_date": END_DATE.isoformat(),
    }

    response = await client.post(
        "/finance/create-finance-block",
        json=payload,
        headers=_auth(me),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Rent"
    assert body["amount"] == -1200.0
    assert body["finance_type"] == "outcome"


@pytest.mark.asyncio
async def test_create_income_stores_positive_amount(client, db):
    me = await _make_user(db, "me@example.com")
    await seed_finance_types(db)
    await db.commit()

    response = await client.post(
        "/finance/create-finance-block",
        json={
            "title": "Salary",
            "amount": 1000.0,
            "finance_type": "income",
            "start_date": START_DATE.isoformat(),
            "end_date": END_DATE.isoformat(),
        },
        headers=_auth(me),
    )

    assert response.status_code == 201
    assert response.json()["amount"] == 1000.0


@pytest.mark.asyncio
async def test_update_finance_block_resigns_amount_on_type_change(client, db):
    me = await _make_user(db, "me@example.com")
    await seed_finance_types(db)
    await db.commit()

    created = await client.post(
        "/finance/create-finance-block",
        json={
            "title": "Rent",
            "amount": 1200.0,
            "finance_type": "outcome",
            "start_date": START_DATE.isoformat(),
            "end_date": END_DATE.isoformat(),
        },
        headers=_auth(me),
    )
    finance_id = created.json()["id"]

    response = await client.put(
        f"/finance/update-finance-block/{finance_id}",
        json={
            "title": "Rent",
            "amount": 1200.0,
            "finance_type": "income",
            "start_date": START_DATE.isoformat(),
            "end_date": END_DATE.isoformat(),
        },
        headers=_auth(me),
    )

    assert response.status_code == 200
    assert response.json()["amount"] == 1200.0


@pytest.mark.asyncio
async def test_update_money_on_outcome_stores_negative_delta(client, db):
    me = await _make_user(db, "me@example.com")
    await seed_finance_types(db)
    await db.commit()

    created = await client.post(
        "/finance/create-finance-block",
        json={
            "title": "Rent",
            "amount": 100.0,
            "finance_type": "outcome",
            "start_date": START_DATE.isoformat(),
            "end_date": END_DATE.isoformat(),
        },
        headers=_auth(me),
    )
    finance_id = created.json()["id"]

    response = await client.patch(
        f"/finance/change-amount/{finance_id}",
        params={"current_date": START_DATE.isoformat()},
        json={"amount": 25.0},
        headers=_auth(me),
    )

    assert response.status_code == 200
    assert response.json()["amount"] == -125.0

    history = (
        await db.scalars(
            select(FinanceHistory).where(FinanceHistory.owner_id == me.id)
        )
    ).all()
    assert len(history) == 1
    assert history[0].amount == -25.0


@pytest.mark.asyncio
async def test_normalize_finance_amounts_backfills_outcome(db):
    await seed_finance_types(db)
    me = await _make_user(db, "me@example.com")
    outcome_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "outcome")
    )

    finance = Finance(owner_id=me.id, finance_type_id=outcome_id, title="Old rent")
    db.add(finance)
    await db.flush()

    month = FinanceMonth(
        finance_id=finance.id,
        start_date=START_DATE,
        end_date=END_DATE,
        amount=50.0,
    )
    history = FinanceHistory(
        owner_id=me.id,
        finance_type_id=outcome_id,
        title="Old rent",
        amount=50.0,
        date=datetime.datetime.combine(TODAY, datetime.time.min),
    )
    db.add_all([month, history])
    await db.commit()

    await normalize_finance_amounts(db)
    await db.commit()

    await db.refresh(month)
    await db.refresh(history)
    assert month.amount == -50.0
    assert history.amount == -50.0

    await normalize_finance_amounts(db)
    await db.commit()
    await db.refresh(month)
    assert month.amount == -50.0


@pytest.mark.asyncio
async def test_history_returns_all_rows_newest_first(client, db):
    await seed_finance_types(db)
    me = await _make_user(db, "me@example.com")
    outcome_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "outcome")
    )
    income_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "income")
    )

    db.add_all(
        [
            FinanceHistory(
                owner_id=me.id,
                finance_type_id=outcome_id,
                title="Coffee",
                amount=-5.0,
                date=datetime.datetime.combine(TODAY, datetime.time(9, 0)),
            ),
            FinanceHistory(
                owner_id=me.id,
                finance_type_id=income_id,
                title="Salary",
                amount=1000.0,
                date=datetime.datetime.combine(TODAY, datetime.time(12, 0)),
            ),
        ]
    )
    await db.commit()

    response = await client.get("/finance/history", headers=_auth(me))

    assert response.status_code == 200
    body = response.json()
    assert [row["title"] for row in body] == ["Salary", "Coffee"]
    assert body[0]["amount"] == 1000.0
    assert body[1]["amount"] == -5.0
    assert body[0]["current_date"] == TODAY.isoformat()


@pytest.mark.asyncio
async def test_history_filters_by_date(client, db):
    await seed_finance_types(db)
    me = await _make_user(db, "me@example.com")
    outcome_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "outcome")
    )
    yesterday = TODAY - datetime.timedelta(days=1)

    db.add_all(
        [
            FinanceHistory(
                owner_id=me.id,
                finance_type_id=outcome_id,
                title="Today",
                amount=-10.0,
                date=datetime.datetime.combine(TODAY, datetime.time(10, 0)),
            ),
            FinanceHistory(
                owner_id=me.id,
                finance_type_id=outcome_id,
                title="Yesterday",
                amount=-20.0,
                date=datetime.datetime.combine(yesterday, datetime.time(10, 0)),
            ),
        ]
    )
    await db.commit()

    response = await client.get(
        "/finance/history",
        params={"current_date": TODAY.isoformat()},
        headers=_auth(me),
    )

    assert response.status_code == 200
    assert [row["title"] for row in response.json()] == ["Today"]


@pytest.mark.asyncio
async def test_history_hides_other_users_rows(client, db):
    await seed_finance_types(db)
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    outcome_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "outcome")
    )

    db.add(
        FinanceHistory(
            owner_id=other.id,
            finance_type_id=outcome_id,
            title="Theirs",
            amount=-30.0,
            date=datetime.datetime.combine(TODAY, datetime.time(11, 0)),
        )
    )
    await db.commit()

    response = await client.get("/finance/history", headers=_auth(me))

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_remove_legacy_balance_type_when_unused(db):
    await seed_finance_types(db)
    db.add(FinanceType(name="balance"))
    await db.commit()

    await remove_legacy_finance_types(db)
    await db.commit()

    balance_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "balance")
    )
    assert balance_id is None


@pytest.mark.asyncio
async def test_remove_legacy_balance_type_keeps_referenced_type(db):
    await seed_finance_types(db)
    me = await _make_user(db, "me@example.com")

    balance = FinanceType(name="balance")
    db.add(balance)
    await db.flush()

    db.add(Finance(owner_id=me.id, finance_type_id=balance.id, title="Legacy"))
    await db.commit()

    await remove_legacy_finance_types(db)
    await db.commit()

    balance_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == "balance")
    )
    assert balance_id == balance.id
