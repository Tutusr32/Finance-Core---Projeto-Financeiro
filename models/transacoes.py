from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.base import Base

if TYPE_CHECKING:
    from models.contas import Contas
    from models.ocorrencias_recorrentes import OcorrenciasRecorrentes


class Transacoes(Base):
    __tablename__ = "transacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conta_id: Mapped[int] = mapped_column(Integer, ForeignKey("contas.id"), nullable=False)
    tipo: Mapped[str] = mapped_column(Enum("entrada", "saida"), nullable=False)
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    categoria: Mapped[str] = mapped_column(String(50), nullable=False)
    data: Mapped[datetime | None] = mapped_column(DateTime, server_default=func.now())

    conta: Mapped["Contas"] = relationship(
        back_populates="transacoes",
    )

    ocorrencia_recorrente: Mapped[list["OcorrenciasRecorrentes"]] = relationship(
        back_populates="transacao",
    )

    def __repr__(self) -> str:
        return (
            f"| ID:{self.id} | "
            f"{self.conta_id} | "
            f"{self.tipo} | "
            f"{self.valor} | "
            f"{self.categoria} | "
            f"{self.data} |"
        )
