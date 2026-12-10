import pytest

from app.core.security import create_access_token
from app.library.model import Book
from app.user.model import User

BOOK_PAYLOAD = {
    "title": "New book",
    "actual_page": 100,
    "total_page": 200,
    "image_url": "example.com",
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

async def _make_book(
    db,
    owner,
    title="New book",
    actual_page=100,
    total_page=200,
    image_url="example.com",
) -> Book:
    book = Book(
        owner_id=owner.id,
        title=title,
        actual_page=actual_page,
        total_page=total_page,
        image_url=image_url
    )
    db.add(book)
    await db.commit()
    await db.refresh(book)
    return book

@pytest.mark.asyncio
async def test_get_books(client, db):
    user = await _make_user(db, "user@example")
    await _make_book(db, user, "Book")

    response = await client.get("/library/books", headers=_auth(user))

    assert response.status_code == 200
    titles = [item["title"] for item in response.json()]
    assert titles == ["Book"]

@pytest.mark.asyncio
async def test_create_book(client, db):
    user = await _make_user(db, "user@example")

    response = await client.post(
        "/library/book-create", json=BOOK_PAYLOAD, headers=_auth(user)
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == BOOK_PAYLOAD["title"]
    assert body["actual_page"] == BOOK_PAYLOAD["actual_page"]
    assert body["total_page"] == BOOK_PAYLOAD["total_page"]
    assert body["image_url"] == BOOK_PAYLOAD["image_url"]

@pytest.mark.asyncio
async def test_update_book(client, db):
    user = await _make_user(db, "user@example")
    book = await _make_book(db, user, "Book")

    response = await client.patch(
        f"/library/book-update/{book.id}",
        json={**BOOK_PAYLOAD, "title": "Update book"},
        headers=_auth(user),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Update book"
    assert body["actual_page"] == BOOK_PAYLOAD["actual_page"]
    assert body["total_page"] == BOOK_PAYLOAD["total_page"]
    assert body["image_url"] == BOOK_PAYLOAD["image_url"]

@pytest.mark.asyncio
async def test_delete_book(client, db):
    user = await _make_user(db, "user@example")
    book = await _make_book(db, user, "Book")

    response = await client.delete(
        f"/library/book-delete/{book.id}", headers=_auth(user)
    )
    assert response.status_code == 204
