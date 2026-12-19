from http import HTTPStatus
from typing import Any

from fastapi import HTTPException

from mappers.conta_mapper import conta_to_dict
from repositories.contas_repository import ContasRepository
from schemas.conta_schema import ContaCreate, ContaUpdate


class ContaService:
    def __init__(self, repo: ContasRepository):
        self.repo = repo

    def buscar_conta(self, user_id: int, conta_id: int) -> dict[str, Any]:
        conta = self.repo.get_by_id(conta_id)

        if not conta:
            raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Conta não encontrada.")

        if conta.user_id != user_id:
            raise HTTPException(status_code=HTTPStatus.FORBIDDEN, detail="Acesso negado.")

        return conta_to_dict(conta)

    def criar_conta(self, user_id: int, account: ContaCreate) -> dict[str, Any]:
        if account.saldo < 0:
            raise HTTPException(
                status_code=HTTPStatus.BAD_REQUEST, detail="Saldo inicial não pode ser negativo."
            )

        conta = self.repo.create(user_id, account.name, account.saldo)
        return conta_to_dict(conta)

    def atualizar_conta(self, user_id: int, conta_id: int, account: ContaUpdate) -> dict[str, Any]:
        conta = self.repo.get_by_id_for_update(conta_id)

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

        conta = self.repo.update(
            user_id=user_id,
            conta_id=conta_id,
            name=account.name,
            commit=False,
        )

        if not conta:
            raise HTTPException(
                status_code=HTTPStatus.NOT_FOUND,
                detail="Conta não encontrada.",
            )

        # A resposta é montada antes do commit, enquanto a conta ainda está bloqueada.
        self.repo.session.flush()
        self.repo.session.refresh(conta, with_for_update=True)
        response = conta_to_dict(conta)
        self.repo.session.commit()

        return response

    def deletar_conta(self, user_id: int, conta_id: int) -> bool:
        conta = self.repo.get_by_id(conta_id)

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

        deleted = self.repo.delete(
            user_id=user_id,
            conta_id=conta_id,
        )

        if not deleted:
            raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Conta não encontrada.")

        return deleted
