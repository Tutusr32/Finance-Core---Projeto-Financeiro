from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.base import Base

if TYPE_CHECKING:
    from models.transacoes import Transacoes
    from models.transacoes_recorrentes import TransacoesRecorrentes
    from models.users import Users


class Contas(Base):
    __tablename__ = "contas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column("nome", String(100), nullable=False)
    saldo: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user: Mapped["Users"] = relationship(back_populates="contas")
    transacoes: Mapped[list["Transacoes"]] = relationship(
        back_populates="conta",
        cascade="all, delete-orphan",
    )

    transacoes_recorrentes: Mapped[list["TransacoesRecorrentes"]] = relationship(
        back_populates="conta",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<Conta(id={self.id}, user_id={self.user_id}, name='{self.name}', saldo={self.saldo})>"
        )
