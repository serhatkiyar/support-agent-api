from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.auth import require_admin
from ...core.database import get_db
from ...schemas.schemas import UserCreate, UserOut
from ...services.user_service import UserService

router = APIRouter(
    prefix="/users", tags=["Users"], dependencies=[Depends(require_admin)]
)


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    user_service = UserService(db)
    return await user_service.get_user_by_id(user_id)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_user(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    user_service = UserService(db)
    user = await user_service.create_user(user_in)

    return {
        "message": "Kullanıcı başarılı bir şekilde oluşturuldu.",
        "user": user,
    }


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, db: AsyncSession = Depends(get_db)):
    user_service = UserService(db)
    await user_service.delete_user(user_id)
