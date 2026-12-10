from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.user.model import User
from app.task.model import Task, DayTask, TaskActivePeriod

TODAY = date(2026, 11, 2)
PAYLOAD = {
    "title": "Mine",
    "time": 2.0,
    "target": 2.0,
    "date": TODAY.isoformat(),
}

async def _make_user(db, email: str) -> User:
    user = User(username=email.split("@")[0], email=email,
                hashed_password="x", email_verified=True)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

def _auth(user: User) -> dict:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}

async def _make_task(
    db,
    owner: User,
    title: str = "task",
    time: float = 2.0,
    start_date: date = TODAY,
    active: bool = False,
) -> Task:
    task = Task(
        title=title,
        owner_id=owner.id,
        target_default=2.0,
        time_default=time,
        start_date=start_date,
    )
    db.add(task)
    await db.flush()
    if active:
        db.add(TaskActivePeriod(task_id=task.id, start_date=start_date, end_date=None))
        await db.flush()
    return task

async def _make_day_task(db, owner, title="task", time=1.0, target=2.0) -> DayTask:
    task = await _make_task(db, owner, title)
    day_task = DayTask(task_id=task.id, date=TODAY, time=time, target=target)
    db.add(day_task)
    await db.commit()
    await db.refresh(day_task)
    return day_task

@pytest.mark.asyncio
async def test_returns_only_current_users_tasks(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")

    my_task = await _make_task(db, me, "mine")
    their_task = await _make_task(db, other, "theirs")

    db.add_all([
        DayTask(task_id=my_task.id, date=TODAY, time=1.0, target=2.0),
        DayTask(task_id=their_task.id, date=TODAY, time=1.0, target=2.0),
    ])
    await db.commit()

    response = await client.get(f"/days/{TODAY.isoformat()}/tasks", headers=_auth(me))

    assert response.status_code == 200
    titles = [item["task"]["title"] for item in response.json()]
    assert titles == ["mine"]


@pytest.mark.asyncio
async def test_filters_by_date(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(db, me, "mine")
    db.add(task)
    await db.flush()
    db.add(DayTask(task_id=task.id, date=TODAY + timedelta(days=1), time=1, target=2))
    await db.commit()

    response = await client.get(f"/days/{TODAY.isoformat()}/tasks", headers=_auth(me))

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_requires_auth(client):
    response = await client.get(f"/days/{TODAY.isoformat()}/tasks")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_creates_task(client, db):
    me = await _make_user(db, "me@example.com")

    response = await client.post(
        "/days/day-tasks",
        json=PAYLOAD,
        headers=_auth(me)
    )
    assert response.status_code == 201
    body = response.json()
    assert body["date"] == TODAY.isoformat()
    assert body["task"]["title"] == "Mine"

    tasks = (await db.scalars(select(Task).where(Task.owner_id == me.id))).all()
    assert len(tasks) == 1
    assert tasks[0].target_default == 2.0

@pytest.mark.asyncio
async def test_new_task_belongs_to_current_user(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    payload = {"title": "Read", "date": TODAY.isoformat(), "time": 1.0, "target": 2.0}

    await client.post("/days/day-tasks", json=payload, headers=_auth(me))

    other_tasks = (await db.scalars(select(Task).where(Task.owner_id == other.id))).all()
    assert other_tasks == []

@pytest.mark.asyncio
async def test_update_block_changes_fields(client, db):
    me = await _make_user(db, "me@example.com")
    day_task = await _make_day_task(db, me, "old")
    payload = {"title": "new", "date": TODAY.isoformat(), "time": 3.0, "target": 5.0, "active": False}

    response = await client.put(f"days/{day_task.id}", json=payload, headers=_auth(me))

    assert response.status_code == 200
    await db.refresh(day_task, ["task"])
    assert day_task.task.title == "new"
    assert day_task.time == 3.0
    assert day_task.target == 5.0

@pytest.mark.asyncio
async def test_update_block_of_another_user_is_forbidden(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    day_task = await _make_day_task(db, other, "theirs")
    payload = {"title": "hacked", "date": TODAY.isoformat(), "time": 1.0, "target": 1.0}

    response = await client.put(f"days/{day_task.id}", json=payload, headers=_auth(me))

    assert response.status_code in (403, 404)
    await db.refresh(day_task, ["task"])
    assert day_task.task.title == "theirs"

@pytest.mark.asyncio
async def test_update_description(client, db):
    me = await _make_user(db, "me@example.com")
    day_task = await _make_day_task(db, me)

    response = await client.put(
        f"days/{day_task.id}/description",
        json={"description": "Notes"},
        headers=_auth(me),
    )

    assert response.status_code == 200
    assert response.json()["description"] == "Notes"


@pytest.mark.asyncio
async def test_update_time(client, db):
    me = await _make_user(db, "me@example.com")
    day_task = await _make_day_task(db, me, time=1.0)

    response = await client.patch(
        f"days/{day_task.id}/time", json={"time": 4.5}, headers=_auth(me)
    )

    assert response.status_code == 200
    await db.refresh(day_task)
    assert day_task.time == 4.5


@pytest.mark.asyncio
async def test_update_active_status(client, db):
    me = await _make_user(db, "me@example.com")
    day_task = await _make_day_task(db, me, time=1.0)

    response = await client.patch(
        f"days/{day_task.id}/active", json={"status": False}, headers=_auth(me)
    )

    assert response.status_code == 200
    assert response.json()["is_active"] == False

@pytest.mark.asyncio
async def test_delete_block(client, db):
    me = await _make_user(db, "me@example.com")
    day_task = await _make_day_task(db, me)
    day_id = day_task.id

    response = await client.delete(f"days/{day_id}", headers=_auth(me))

    assert response.status_code == 204
    assert await db.get(DayTask, day_id) is None


@pytest.mark.asyncio
async def test_get_current_user(client, db):
    me = await _make_user(db, "me@example.com")

    response = await client.get("users/me", headers=_auth(me))

    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"
    assert "hashed_password" not in response.json()


@pytest.mark.asyncio
async def test_statistic_includes_only_own_data(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    await _make_day_task(db, me, "mine", time=2.0)
    await _make_day_task(db, other, "theirs", time=9.0)

    response = await client.get(
        "statistic/histogram",
        params={"first_date": TODAY.isoformat(), "last_date": TODAY.isoformat()},
        headers=_auth(me),
    )

    assert response.status_code == 200
    titles = [item["title"] for item in response.json()]
    assert "theirs" not in titles
    assert "mine" in titles


@pytest.mark.asyncio
async def test_circle_statistic_requires_auth(client):
    response = await client.get(
        "statistic/circle-statistic",
        params={"first_date": TODAY.isoformat(), "last_date": TODAY.isoformat()},
    )
    assert response.status_code in (401, 403)


@pytest.mark.asyncio
async def test_create_stores_defaults_and_open_period(client, db):
    me = await _make_user(db, "me@example.com")

    response = await client.post("/days/day-tasks", json=PAYLOAD, headers=_auth(me))

    assert response.status_code == 201
    task = (await db.scalars(select(Task).where(Task.owner_id == me.id))).one()
    assert task.start_date == TODAY
    assert task.time_default == PAYLOAD["time"]

    periods = (
        await db.scalars(
            select(TaskActivePeriod).where(TaskActivePeriod.task_id == task.id)
        )
    ).all()
    assert len(periods) == 1
    assert periods[0].start_date == TODAY
    assert periods[0].end_date is None


@pytest.mark.asyncio
async def test_create_inactive_block_has_no_period(client, db):
    me = await _make_user(db, "me@example.com")
    payload = {**PAYLOAD, "title": "Inactive", "active": False}

    response = await client.post("/days/day-tasks", json=payload, headers=_auth(me))

    assert response.status_code == 201
    assert response.json()["is_active"] is False
    task = (await db.scalars(select(Task).where(Task.owner_id == me.id))).one()
    periods = (
        await db.scalars(
            select(TaskActivePeriod).where(TaskActivePeriod.task_id == task.id)
        )
    ).all()
    assert periods == []


@pytest.mark.asyncio
async def test_get_next_day_generates_block_from_latest(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(db, me, "daily", time=3.0, active=True)
    db.add(
        DayTask(
            task_id=task.id,
            date=TODAY,
            time=3.0,
            target=2.0,
            description="from yesterday",
        )
    )
    await db.commit()
    target_date = TODAY + timedelta(days=1)

    response = await client.get(
        f"/days/{target_date.isoformat()}/tasks", headers=_auth(me)
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["date"] == target_date.isoformat()
    assert body[0]["time"] == 3.0
    assert body[0]["target"] == 2.0
    assert body[0]["description"] == "from yesterday"
    assert body[0]["task"]["title"] == "daily"

    row = await db.scalar(
        select(DayTask).where(
            DayTask.task_id == task.id, DayTask.date == target_date
        )
    )
    assert row is not None


@pytest.mark.asyncio
async def test_get_does_not_backfill_skipped_dates(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(db, me, "daily", active=True)
    db.add(DayTask(task_id=task.id, date=TODAY, time=1.0, target=2.0))
    await db.commit()
    target_date = TODAY + timedelta(days=3)

    response = await client.get(
        f"/days/{target_date.isoformat()}/tasks", headers=_auth(me)
    )

    assert response.status_code == 200
    assert response.json() == []
    rows = (
        await db.scalars(
            select(DayTask).where(
                DayTask.task_id == task.id, DayTask.date == target_date
            )
        )
    ).all()
    assert rows == []


@pytest.mark.asyncio
async def test_get_does_not_generate_before_start_date(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(
        db, me, "later", start_date=TODAY + timedelta(days=3), active=True
    )

    response = await client.get(f"/days/{TODAY.isoformat()}/tasks", headers=_auth(me))

    assert response.status_code == 200
    assert response.json() == []
    rows = (await db.scalars(select(DayTask).where(DayTask.task_id == task.id))).all()
    assert rows == []


@pytest.mark.asyncio
async def test_get_does_not_create_next_day_from_inactive_block(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(db, me, "daily", active=True)
    db.add(
        DayTask(
            task_id=task.id,
            date=TODAY,
            time=1.0,
            target=2.0,
            is_active=False,
        )
    )
    await db.commit()

    response = await client.get(
        f"/days/{(TODAY + timedelta(days=1)).isoformat()}/tasks", headers=_auth(me)
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_get_generation_is_idempotent(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(db, me, "daily", active=True)
    db.add(DayTask(task_id=task.id, date=TODAY, time=1.0, target=2.0))
    await db.commit()
    target_date = TODAY + timedelta(days=1)
    url = f"/days/{target_date.isoformat()}/tasks"

    first = await client.get(url, headers=_auth(me))
    second = await client.get(url, headers=_auth(me))

    assert first.status_code == second.status_code == 200
    assert len(first.json()) == len(second.json()) == 1
    rows = (
        await db.scalars(
            select(DayTask).where(
                DayTask.task_id == task.id, DayTask.date == target_date
            )
        )
    ).all()
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_generation_ignores_other_users_blocks(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    task = await _make_task(db, other, "theirs", active=True)
    db.add(DayTask(task_id=task.id, date=TODAY, time=1.0, target=2.0))
    await db.commit()
    target_date = TODAY + timedelta(days=1)

    response = await client.get(
        f"/days/{target_date.isoformat()}/tasks", headers=_auth(me)
    )

    assert response.status_code == 200
    assert response.json() == []
    row = await db.scalar(
        select(DayTask).where(
            DayTask.task_id == task.id, DayTask.date == target_date
        )
    )
    assert row is None


@pytest.mark.asyncio
async def test_generation_preserves_existing_per_day_values(client, db):
    me = await _make_user(db, "me@example.com")
    task = await _make_task(db, me, "daily", time=3.0, active=True)
    target_date = TODAY + timedelta(days=1)
    existing = DayTask(
        task_id=task.id,
        date=target_date,
        time=9.5,
        target=8.0,
        description="my note",
        is_active=True,
    )
    db.add(existing)
    await db.commit()

    await client.get(f"/days/{target_date.isoformat()}/tasks", headers=_auth(me))

    await db.refresh(existing)
    assert existing.time == 9.5
    assert existing.target == 8.0
    assert existing.description == "my note"


@pytest.mark.asyncio
async def test_get_block_by_id_returns_owned_day_task(client, db):
    me = await _make_user(db, "me@example.com")
    day_task = await _make_day_task(db, me, "mine", time=3.5, target=4.0)

    response = await client.get(f"/days/{day_task.id}", headers=_auth(me))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == day_task.id
    assert body["task_id"] == day_task.task_id
    assert body["date"] == TODAY.isoformat()
    assert body["time"] == 3.5
    assert body["target"] == 4.0
    assert body["task"]["title"] == "mine"


@pytest.mark.asyncio
async def test_get_block_by_id_hides_other_users_block(client, db):
    me = await _make_user(db, "me@example.com")
    other = await _make_user(db, "other@example.com")
    day_task = await _make_day_task(db, other, "theirs")

    response = await client.get(f"/days/{day_task.id}", headers=_auth(me))

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_block_by_id_rejects_non_numeric_id(client, db):
    me = await _make_user(db, "me@example.com")

    response = await client.get("/days/not-an-id", headers=_auth(me))

    assert response.status_code == 422