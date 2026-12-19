from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from models.contas import Contas


class ContasRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id_and_user(self, user_id: int, conta_id: int) -> Contas | None:
        return (
            self.session.query(Contas)
            .options(joinedload(Contas.user))
            .filter(Contas.user_id == user_id, Contas.id == conta_id)
            .first()
        )

    def get_by_id(self, conta_id: int) -> Contas | None:
        return (
            self.session.query(Contas)
            .options(joinedload(Contas.user))
            .filter(Contas.id == conta_id)
            .first()
        )

    def get_by_id_for_update(self, conta_id: int) -> Contas | None:
        return (
            self.session.execute(
                select(Contas)
                .options(joinedload(Contas.user))
                .where(Contas.id == conta_id)
                .with_for_update()
            )
            .unique()
            .scalar_one_or_none()
        )

    def create(self, user_id: int, name: str, saldo: Decimal) -> Contas:
        conta = Contas(user_id=user_id, name=name, saldo=saldo)
        self.session.add(conta)
        self.session.commit()
        self.session.refresh(conta)
        return conta

    def update(
        self, user_id: int, conta_id: int, name: str | None = None, commit: bool = True
    ) -> Contas | None:
        conta = (
            self.session.query(Contas)
            .filter(
                Contas.id == conta_id,
                Contas.user_id == user_id,
            )
            .first()
        )

        if not conta:
            return None

        if name is not None:
            conta.name = name

        if commit:
            self.session.commit()
            self.session.refresh(conta)

        return conta

    def delete(self, user_id: int, conta_id: int) -> bool | None:
        conta = (
            self.session.query(Contas)
            .filter(
                Contas.id == conta_id,
                Contas.user_id == user_id,
            )
            .first()
        )

        if not conta:
            return None

        self.session.delete(conta)
        self.session.commit()
        return True
