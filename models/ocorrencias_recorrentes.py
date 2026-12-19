from datetime import date, datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.base import Base

if TYPE_CHECKING:
    from models.transacoes import Transacoes
    from models.transacoes_recorrentes import TransacoesRecorrentes


class OcorrenciasRecorrentes(Base):
    __tablename__ = "ocorrencias_recorrentes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transacao_recorrente_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("transacoes_recorrentes.id"), nullable=False
    )
    transacao_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("transacoes.id"), nullable=True
    )

    data_prevista: Mapped[date] = mapped_column(Date, nullable=False)
    data_processamento: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        Enum("pendente", "realizada", "falhou"), nullable=False, default="pendente"
    )
    motivo_falha: Mapped[str | None] = mapped_column(String(255), nullable=True)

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

    transacao_recorrente: Mapped["TransacoesRecorrentes"] = relationship(
        back_populates="ocorrencias",
    )

    transacao: Mapped["Transacoes | None"] = relationship(
        back_populates="ocorrencia_recorrente",
    )
