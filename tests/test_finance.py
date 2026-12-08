import datetime

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.finance.model import Finance, FinanceHistory, FinanceMonth, FinanceType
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
