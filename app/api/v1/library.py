from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, SessionDep
from app.library import service as library_service
from app.library.schemas import BookCreate, BookResponse, BookUpdate

router = APIRouter(tags=["Library"], prefix="/library")


@router.get("/books", response_model=list[BookResponse])
async def get_books(db: SessionDep, user: CurrentUser):
    return await library_service.get_books(db, user)


@router.post(
    "/book-create", response_model=BookResponse, status_code=status.HTTP_201_CREATED
)
async def create_book(db: SessionDep, user: CurrentUser, book: BookCreate):
    return await library_service.create_book(db, user, book)


@router.patch("/book-update/{book_id}", response_model=BookResponse)
async def update_book(
    db: SessionDep, user: CurrentUser, book: BookUpdate, book_id: int
):
    return await library_service.update_book(db, user, book, book_id)


@router.delete("/book-delete/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(db: SessionDep, user: CurrentUser, book_id: int):
    await library_service.delete_book(db, user, book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
