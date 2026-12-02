from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    actual_page: int = Field(ge=0)
    total_page: int = Field(gt=0)
    image_url: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_pages(self):
        if self.actual_page > self.total_page:
            raise ValueError("actual_page cannot be greater than total_page")
        return self


class BookCreate(BookBase):
    pass


class BookResponse(BookBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class BookUpdate(BookBase):
    pass
