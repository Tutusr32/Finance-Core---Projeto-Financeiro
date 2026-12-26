"""Testes de concorrência das contas que exigem um MySQL real."""

import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from decimal import Decimal
from http import HTTPStatus
from threading import Event

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, delete, event, make_url
from sqlalchemy.orm import Session, sessionmaker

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
    def __init__(self, session: Session) -> None:
        super().__init__(session)
        self.reached_update = Event()
        self.resume_update = Event()

    def update(self, *args, **kwargs):
        self.reached_update.set()
        assert self.resume_update.wait(TIMEOUT_SECONDS)
        return super().update(*args, **kwargs)


class SignalingDeleteContasRepository(ContasRepository):
    def __init__(self, session: Session, delete_started: Event) -> None:
        super().__init__(session)
        self.delete_started = delete_started

    def delete(self, user_id: int, conta_id: int) -> bool | None:
        self.delete_started.set()
        return super().delete(user_id, conta_id)


class SignalingLockContasRepository(ContasRepository):
    def __init__(self, session: Session, lock_requested: Event) -> None:
        super().__init__(session)
        self.lock_requested = lock_requested

    def get_by_id_for_update(self, conta_id: int) -> Contas | None:
        self.lock_requested.set()
        return super().get_by_id_for_update(conta_id)


@pytest.fixture
def mysql_engine():
    database = make_url(TEST_MYSQL_URL).database or ""
    assert "test" in database, "O banco de TEST_MYSQL_URL precisa ter 'test' no nome."

    engine = create_engine(TEST_MYSQL_URL, pool_pre_ping=True)
    try:
        Base.metadata.create_all(bind=engine)
        yield engine
    finally:
        try:
            Base.metadata.drop_all(bind=engine)
        finally:
            engine.dispose()


@pytest.fixture
def mysql_session_factory(mysql_engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=mysql_engine)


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
    delete_started = Event()

    with (
        mysql_session_factory() as update_session,
        mysql_session_factory() as delete_session,
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        paused_repository = PausedContasRepository(update_session)
        delete_repository = SignalingDeleteContasRepository(delete_session, delete_started)

        try:
            update = executor.submit(
                ContaService(paused_repository).atualizar_conta,
                user_id,
                account_id,
                ContaUpdate(name="Nome novo"),
            )
            assert paused_repository.reached_update.wait(TIMEOUT_SECONDS)

            deletion = executor.submit(
                ContaService(delete_repository).deletar_conta,
                user_id,
                account_id,
            )
            assert delete_started.wait(TIMEOUT_SECONDS)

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
    lock_requested = Event()

    with (
        mysql_session_factory() as update_session,
        mysql_session_factory() as delete_session,
        ThreadPoolExecutor(max_workers=1) as executor,
    ):
        update_repository = SignalingLockContasRepository(update_session, lock_requested)

        # A autenticação lê o usuário antes, o que já fixa o snapshot da transação.
        assert UsersRepository(update_session).get_by_id(user_id) is not None
        delete_session.execute(delete(Contas).where(Contas.id == account_id))

        try:
            update = executor.submit(
                ContaService(update_repository).atualizar_conta,
                user_id,
                account_id,
                ContaUpdate(name="Nome novo"),
            )
            assert lock_requested.wait(TIMEOUT_SECONDS)

            with pytest.raises(TimeoutError):
                update.result(timeout=BLOCKED_SECONDS)
        finally:
            delete_session.commit()

        with pytest.raises(HTTPException) as error:
            update.result(timeout=TIMEOUT_SECONDS)

    assert error.value.status_code == HTTPStatus.NOT_FOUND
    assert error.value.detail == "Conta não encontrada."
