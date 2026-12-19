from http import HTTPStatus
from typing import Any

from fastapi import HTTPException

from mappers.transaction_mapper import transacao_to_dict
from models.transacoes import Transacoes
from repositories.contas_repository import ContasRepository
from repositories.transacao_repository import TransacaoRepository
from schemas.transaction_schema import TransactionCreate, TransactionFilter


class TransacoesService:
    def __init__(self, repo: TransacaoRepository, contas_repo: ContasRepository):
        self.repo = repo
        self.contas_repo = contas_repo

    def criar_transacao(
        self, user_id: int, conta_id: int, transaction: TransactionCreate, commit: bool = True
    ) -> Transacoes:
        conta = self.contas_repo.get_by_id_for_update(conta_id)

        if not conta:
            raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Conta não encontrada.")

        if conta.user_id != user_id:
            raise HTTPException(status_code=HTTPStatus.FORBIDDEN, detail="Acesso negado.")

        if transaction.type == "saida":
            if conta.saldo < transaction.amount:
                raise HTTPException(
                    status_code=HTTPStatus.BAD_REQUEST, detail="Saldo insuficiente."
                )

            conta.saldo -= transaction.amount

        if transaction.type == "entrada":
            conta.saldo += transaction.amount

        transacao = self.repo.create(
            conta_id,
            transaction.type,
            transaction.amount,
            transaction.category,
        )

        if commit:
            try:
                self.repo.session.commit()
            except Exception:
                self.repo.session.rollback()
                raise

            self.repo.session.refresh(transacao)

        return transacao

    def listar_transacoes(
        self, user_id: int, conta_id: int, limit: int, offset: int, filters: TransactionFilter
    ) -> list[dict[str, Any]]:
        conta = self.contas_repo.get_by_id(conta_id)

        if not conta:
            raise HTTPException(
                status_code=HTTPStatus.NOT_FOUND,
                detail="Conta não encontrada.",
            )

        if conta.user_id != user_id:
            raise HTTPException(
                status_code=HTTPStatus.FORBIDDEN,
                detail="Acesso negado.",
            )

        transacoes = self.repo.get_by_conta(
            conta_id=conta_id,
            limit=limit,
            offset=offset,
            tipo=filters.type,
            categoria=filters.category,
            start_date=filters.start_date,
            end_date=filters.end_date,
        )

        return [transacao_to_dict(t) for t in transacoes]
