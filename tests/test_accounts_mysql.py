"""Testes de concorrência que dependem do lock de linha do MySQL.

O SQLite ignora o FOR UPDATE, então estes testes só rodam quando a variável
TEST_MYSQL_URL aponta para um banco MySQL exclusivo de testes.
"""

import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from decimal import Decimal
from http import HTTPStatus
from threading import Event

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, delete, event, make_url
from sqlalchemy.orm import sessionmaker

from core.base import Base
from models import Contas, Users
from repositories.contas_repository import ContasRepository
from repositories.users_repository import UsersRepository
from schemas.conta_schema import ContaUpdate
from services.accounts_service import ContaService

TEST_MYSQL_URL = os.getenv("TEST_MYSQL_URL")
BLOCKED_SECONDS = 1
TIMEOUT_SECONDS = 15

pytestmark = pytest.mark.skipif(
    not TEST_MYSQL_URL,
    reason="Defina TEST_MYSQL_URL para rodar os testes de concorrência.",
)


class PausedContasRepository(ContasRepository):
    """Pausa entre a primeira busca e a atualização da conta."""

    def __init__(self, session):
        super().__init__(session)
        self.reached_update = Event()
        self.resume_update = Event()

    def update(self, *args, **kwargs):
        self.reached_update.set()
        assert self.resume_update.wait(TIMEOUT_SECONDS)
        return super().update(*args, **kwargs)


@pytest.fixture
def mysql_session_factory():
    database = make_url(TEST_MYSQL_URL).database or ""
    assert "test" in database, "O banco de TEST_MYSQL_URL precisa ter 'test' no nome."

    engine = create_engine(TEST_MYSQL_URL)
    Base.metadata.create_all(bind=engine)

    yield sessionmaker(autocommit=False, autoflush=False, bind=engine)

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def account_ids(mysql_session_factory):
    with mysql_session_factory() as session:
        user = Users(name="Teste", email="teste@teste.com", password="hash")
        session.add(user)
        session.commit()

        account = Contas(user_id=user.id, name="Nome antigo", saldo=Decimal("100.00"))
        session.add(account)
        session.commit()

        return user.id, account.id


def test_delete_waits_for_account_update(mysql_session_factory, account_ids):
    user_id, account_id = account_ids

    with (
        mysql_session_factory() as update_session,
        mysql_session_factory() as delete_session,
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        paused_repository = PausedContasRepository(update_session)

        try:
            update = executor.submit(
                ContaService(paused_repository).atualizar_conta,
                user_id,
                account_id,
                ContaUpdate(name="Nome novo"),
            )
            assert paused_repository.reached_update.wait(TIMEOUT_SECONDS)

            deletion = executor.submit(
                ContaService(ContasRepository(delete_session)).deletar_conta,
                user_id,
                account_id,
            )

            with pytest.raises(TimeoutError):
                deletion.result(timeout=BLOCKED_SECONDS)
        finally:
            paused_repository.resume_update.set()

        assert update.result(timeout=TIMEOUT_SECONDS)["name"] == "Nome novo"
        assert deletion.result(timeout=TIMEOUT_SECONDS) is True

    with mysql_session_factory() as session:
        assert session.get(Contas, account_id) is None


@pytest.mark.parametrize("new_name", ["Nome novo", None])
def test_update_returns_account_deleted_right_after_commit(
    mysql_session_factory, account_ids, new_name
):
    user_id, account_id = account_ids

    with mysql_session_factory() as update_session, mysql_session_factory() as delete_session:

        @event.listens_for(update_session, "after_commit")
        def delete_account(_):
            delete_session.execute(delete(Contas).where(Contas.id == account_id))
            delete_session.commit()

        result = ContaService(ContasRepository(update_session)).atualizar_conta(
            user_id, account_id, ContaUpdate(name=new_name)
        )

    assert result["id"] == account_id
    assert result["name"] == (new_name or "Nome antigo")

    with mysql_session_factory() as session:
        assert session.get(Contas, account_id) is None


def test_update_returns_not_found_when_account_is_deleted_first(mysql_session_factory, account_ids):
    user_id, account_id = account_ids

    with (
        mysql_session_factory() as update_session,
        mysql_session_factory() as delete_session,
        ThreadPoolExecutor(max_workers=1) as executor,
    ):
        # A autenticação lê o usuário antes, o que já fixa o snapshot da transação.
        assert UsersRepository(update_session).get_by_id(user_id) is not None

        delete_session.execute(delete(Contas).where(Contas.id == account_id))

        try:
            update = executor.submit(
                ContaService(ContasRepository(update_session)).atualizar_conta,
                user_id,
                account_id,
                ContaUpdate(name="Nome novo"),
            )

            with pytest.raises(TimeoutError):
                update.result(timeout=BLOCKED_SECONDS)
        finally:
            delete_session.commit()

        with pytest.raises(HTTPException) as error:
            update.result(timeout=TIMEOUT_SECONDS)

    assert error.value.status_code == HTTPStatus.NOT_FOUND
    assert error.value.detail == "Conta não encontrada."
