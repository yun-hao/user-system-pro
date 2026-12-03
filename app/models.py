from datetime import datetime

from sqlalchemy import String, ForeignKey, Integer, DateTime, func
from sqlalchemy.orm import mapped_column, Mapped, relationship

from app.database import Base


class UserModel(Base):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(primary_key=True,autoincrement=True)
    name: Mapped[str] = mapped_column(String(50),nullable=False)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    tasks: Mapped[list["TaskModel"]] = relationship(back_populates="user",
                                              cascade="all, delete-orphan",)


class TaskModel(Base):
    __tablename__ = 'tasks'

    id: Mapped[int] = mapped_column(primary_key=True,autoincrement=True)
    title: Mapped[str] = mapped_column(String(100),nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False,default='todo')
    priority: Mapped[str] = mapped_column(String(20), nullable=False,default='medium')
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,server_default=func.now())
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', onupdate='CASCADE'),nullable=False)

    user: Mapped["UserModel"] = relationship(back_populates="tasks")