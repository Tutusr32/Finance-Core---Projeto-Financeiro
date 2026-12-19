from sqlalchemy.orm import Session

from models.users import Users


class UsersRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, name: str, email: str, password: str) -> Users:
        user = Users(name=name, email=email, password=password)

        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)

        return user

    def get_by_id(self, user_id: int) -> Users | None:
        return self.session.query(Users).filter(Users.id == user_id).first()

    def get_by_email(self, email: str) -> Users | None:
        return self.session.query(Users).filter(Users.email == email).first()

    def update(
        self,
        user_id: int,
        name: str | None = None,
        email: str | None = None,
        password: str | None = None,
    ) -> Users | None:
        user = self.get_by_id(user_id)

        if not user:
            return None

        if name is not None:
            user.name = name

        if email is not None:
            user.email = email

        if password is not None:
            user.password = password

        self.session.commit()
        self.session.refresh(user)

        return user

    def delete(self, user_id: int) -> bool:

        user = self.get_by_id(user_id)

        if not user:
            return False

        self.session.delete(user)
        self.session.commit()

        return True
