from datetime import date, datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.base import Base

if TYPE_CHECKING:
    from models.contas import Contas
    from models.ocorrencias_recorrentes import OcorrenciasRecorrentes


class TransacoesRecorrentes(Base):
    __tablename__ = "transacoes_recorrentes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conta_id: Mapped[int] = mapped_column(Integer, ForeignKey("contas.id"), nullable=False)
    tipo: Mapped[str] = mapped_column(Enum("entrada", "saida"), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    categoria: Mapped[str] = mapped_column(String(50), nullable=False)

    frequencia: Mapped[str] = mapped_column(Enum("semanal", "quinzenal", "mensal"), nullable=False)
    data_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    proxima_data: Mapped[date] = mapped_column(Date, nullable=False)

    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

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

    conta: Mapped["Contas"] = relationship(
        back_populates="transacoes_recorrentes",
    )

    ocorrencias: Mapped[list["OcorrenciasRecorrentes"]] = relationship(
        back_populates="transacao_recorrente",
        cascade="all, delete-orphan",
    )
