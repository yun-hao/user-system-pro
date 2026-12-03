from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import UserCreate, UserResponse, UserUpdate, UserWithTasks
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(db)


@router.post("", response_model=UserResponse, status_code=201)
def create_user(user: UserCreate, service: UserService = Depends(get_user_service)):
    user = service.add_user(user.name, user.age, user.email, user.phone)
    return user


@router.get("", response_model=list[UserResponse])
def read_users(service: UserService = Depends(get_user_service)):
    return service.list_users()


@router.get("/{user_id}", response_model=UserWithTasks)
def read_user(user_id: int, service: UserService = Depends(get_user_service)):
    user = service.get_user(user_id)
    return user


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(user_id: int, user: UserUpdate, service: UserService = Depends(get_user_service)):
    user = service.update_user(user_id, user.name, user.age, user.email, user.phone)
    return user


@router.delete("/{user_id}",  status_code=204)
def delete_user(user_id: int, service: UserService = Depends(get_user_service)):
    service.delete_user(user_id)
