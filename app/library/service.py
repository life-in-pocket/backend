from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.model import Book
from app.library.schemas import BookCreate, BookUpdate
from app.user.model import User


async def get_books(db: AsyncSession, user: User) -> list[Book]:
    stmt = select(Book).where(Book.owner_id == user.id).order_by(Book.id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def _get_owned_book(db: AsyncSession, user: User, book_id: int) -> Book:
    book = await db.scalar(
        select(Book).where(Book.owner_id == user.id, Book.id == book_id)
    )
    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Book not found"
        )
    return book


async def create_book(db: AsyncSession, user: User, book: BookCreate) -> Book:
    exists = await db.scalar(
        select(Book.id).where(Book.owner_id == user.id, Book.title == book.title)
    )
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Book already exists"
        )

    new_book = Book(
        owner_id=user.id,
        title=book.title,
        actual_page=book.actual_page,
        total_page=book.total_page,
        image_url=book.image_url,
    )

    db.add(new_book)
    await db.commit()
    await db.refresh(new_book)

    return new_book


async def update_book(
    db: AsyncSession, user: User, book: BookUpdate, book_id: int
) -> Book:
    updated_book = await _get_owned_book(db, user, book_id)

    updated_book.title = book.title
    updated_book.actual_page = book.actual_page
    updated_book.total_page = book.total_page
    updated_book.image_url = book.image_url

    await db.commit()
    await db.refresh(updated_book)
    return updated_book


async def delete_book(db: AsyncSession, user: User, book_id: int) -> None:
    deleted_book = await _get_owned_book(db, user, book_id)
    await db.delete(deleted_book)
    await db.commit()
