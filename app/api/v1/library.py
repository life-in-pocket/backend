from fastapi import APIRouter, Response, status
from loguru import logger

from app.api.deps import CurrentUser, SessionDep
from app.library import service as library_service
from app.library.schemas import BookCreate, BookResponse, BookUpdate

router = APIRouter(tags=["Library"], prefix="/library")


@router.get("/books", response_model=list[BookResponse])
async def get_books(db: SessionDep, user: CurrentUser):
    books = await library_service.get_books(db, user)
    logger.info("Books succesfully fetched")
    return books


@router.post(
    "/book-create", response_model=BookResponse, status_code=status.HTTP_201_CREATED
)
async def create_book(db: SessionDep, user: CurrentUser, book: BookCreate):
    create = await library_service.create_book(db, user, book)
    logger.info("Book succesfully created")
    return create


@router.patch("/book-update/{book_id}", response_model=BookResponse)
async def update_book(
    db: SessionDep, user: CurrentUser, book: BookUpdate, book_id: int
):
    update = await library_service.update_book(db, user, book, book_id)
    logger.info("Book succesfully updated")
    return update


@router.delete("/book-delete/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(db: SessionDep, user: CurrentUser, book_id: int):
    await library_service.delete_book(db, user, book_id)
    logger.info("Book succesfully deleted")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
