from sqlalchemy.ext.asyncio import AsyncSession

from ..core import security
from ..errors import EmailAlreadyExistsError, UserNotFoundError
from ..repositories.user_repo import UserRepository
from ..schemas.schemas import UserCreate, UserOut


class UserService:
    def __init__(self, db: AsyncSession):
        self.user_repo = UserRepository(db)

    async def get_user_by_id(self, user_id: int) -> UserOut:
        user = await self.user_repo.get_user_by_id(user_id)
        if user is None:
            raise UserNotFoundError()

        return UserOut.model_validate(user)

    async def create_user(self, user: UserCreate) -> UserOut:
        user_exists = await self.user_repo.get_user_by_email(user.email)
        if user_exists is not None:
            raise EmailAlreadyExistsError()

        user_created = await self.user_repo.create_user(
            name=user.name,
            email=user.email,
            hashed_password=await security.hash_password(user.password),
        )

        return UserOut.model_validate(user_created)

    async def delete_user(self, user_id: int) -> None:
        if not await self.user_repo.delete_user(user_id):
            raise UserNotFoundError
