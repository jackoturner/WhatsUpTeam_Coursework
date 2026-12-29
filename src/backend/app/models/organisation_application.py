from sqlalchemy import BigInteger, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OrganisationApplication(Base):
    __tablename__ = "organisation_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organisation_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    business_address: Mapped[str] = mapped_column(String(255), nullable=False)
    registry_jurisdiction: Mapped[str] = mapped_column(String(100), nullable=False)
    registry_number: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    token_expires_at: Mapped[int | None] = mapped_column(BigInteger)
    expires_at: Mapped[int | None] = mapped_column(BigInteger)
    verified_business_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    registry_reference: Mapped[str | None] = mapped_column(String(100))
    authority_reference: Mapped[str | None] = mapped_column(String(100))
    organisation_id: Mapped[int | None] = mapped_column(ForeignKey("organisations.id", ondelete="RESTRICT"))
