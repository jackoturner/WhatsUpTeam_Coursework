from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ExternalThread(Base):
    __tablename__ = "external_threads"
    __table_args__ = (
        UniqueConstraint("first_user_id", "second_user_id", name="uq_external_thread_pair"),
        CheckConstraint("first_user_id < second_user_id", name="ck_external_thread_pair"),
        CheckConstraint("requester_id IN (first_user_id, second_user_id)", name="ck_external_requester"),
        CheckConstraint("status IN ('pending', 'accepted', 'declined')", name="ck_external_thread_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    first_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    second_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(16))
    introduction: Mapped[str | None] = mapped_column(String(200))


class ExternalMessage(Base):
    __tablename__ = "external_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("external_threads.id"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[int] = mapped_column(BigInteger)


class ExternalReport(Base):
    __tablename__ = "external_reports"
    __table_args__ = (
        UniqueConstraint("message_id", "reporter_id", name="uq_external_report"),
        UniqueConstraint("request_thread_id", name="uq_external_request_report"),
        CheckConstraint(
            "(message_id IS NULL) <> (request_thread_id IS NULL)",
            name="ck_external_report_target",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int | None] = mapped_column(ForeignKey("external_messages.id"))
    request_thread_id: Mapped[int | None] = mapped_column(
        ForeignKey("external_threads.id", name="fk_external_report_request")
    )
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"), index=True)
    reason: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[int] = mapped_column(BigInteger)


class ExternalBlock(Base):
    __tablename__ = "external_blocks"

    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"), primary_key=True)
    blocked_organisation_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"), primary_key=True)


class ExternalUserBlock(Base):
    __tablename__ = "external_user_blocks"

    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"), primary_key=True)
    blocked_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)


class ExternalPolicy(Base):
    __tablename__ = "external_policies"
    __table_args__ = (
        CheckConstraint("mode IN ('disabled', 'trusted', 'registered')", name="ck_external_policy_mode"),
    )

    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisations.id"), primary_key=True)
    mode: Mapped[str] = mapped_column(String(16))
    trusted_organisation_ids: Mapped[list[int]] = mapped_column(JSON)


class ExternalClosure(Base):
    __tablename__ = "external_closures"
    __table_args__ = (
        CheckConstraint("status IN ('cancelled', 'revoked', 'blocked')", name="ck_external_closure_status"),
    )

    thread_id: Mapped[int] = mapped_column(ForeignKey("external_threads.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
