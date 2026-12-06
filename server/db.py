"""Tabele servera (SQLAlchemy 2). Migracije: alembic/ (alembic upgrade head)."""
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine,
                        event)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    google_sub: Mapped[str] = mapped_column(String(64), unique=True)
    email: Mapped[str] = mapped_column(String(320), index=True)
    ime: Mapped[str] = mapped_column(String(200), default="")
    trusted: Mapped[bool] = mapped_column(Boolean, default=False)
    salje_ispravke: Mapped[bool] = mapped_column(Boolean, default=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # sha256; sam token se ne čuva
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    zamijenjen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # vrijeme rotacije


class Song(Base):
    __tablename__ = "songs"
    id: Mapped[int] = mapped_column(primary_key=True)
    kljuc: Mapped[str] = mapped_column(String(400), unique=True)  # server.doc.song_key
    naziv: Mapped[str] = mapped_column(String(200))
    izvodjac: Mapped[str] = mapped_column(String(200))


class Version(Base):
    __tablename__ = "versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    song_id: Mapped[int] = mapped_column(ForeignKey("songs.id"), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    javno: Mapped[bool] = mapped_column(Boolean, default=False)
    tekst_javno: Mapped[bool] = mapped_column(Boolean, default=True)
    tonalitet: Mapped[str | None] = mapped_column(String(12), nullable=True)
    bpm: Mapped[float | None] = mapped_column(nullable=True)
    youtube: Mapped[str | None] = mapped_column(String(300), nullable=True)
    youtube_id: Mapped[str | None] = mapped_column(String(11), nullable=True)  # isti video i uz drugačiji link
    youtube_naslov: Mapped[str | None] = mapped_column(String(300), nullable=True)  # iz oEmbed provjere
    revizija: Mapped[int] = mapped_column(Integer, default=1)  # zadnja revizija dokumenta
    beat_map: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Revision(Base):
    __tablename__ = "revisions"
    __table_args__ = (UniqueConstraint("version_id", "broj"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("versions.id", ondelete="CASCADE"), index=True)
    broj: Mapped[int] = mapped_column(Integer)
    doc: Mapped[dict] = mapped_column(JSON)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    poruka: Mapped[str] = mapped_column(String(300), default="")
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Collaborator(Base):
    __tablename__ = "collaborators"
    version_id: Mapped[int] = mapped_column(ForeignKey("versions.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    prihvaceno: Mapped[bool] = mapped_column(Boolean, default=False)


class Proposal(Base):
    __tablename__ = "proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("versions.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    dio: Mapped[int] = mapped_column(Integer)
    takt: Mapped[int] = mapped_column(Integer)
    stari: Mapped[list] = mapped_column(JSON)
    novi: Mapped[list] = mapped_column(JSON)
    kontekst: Mapped[dict] = mapped_column(JSON)  # doc.bar_context u trenutku prijedloga (pomjeren takt → zastario)
    obrazlozenje: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="na_cekanju")  # na_cekanju | usvojen | odbijen
    razlog: Mapped[str] = mapped_column(String(200), default="")
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("versions.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    dio: Mapped[int | None] = mapped_column(Integer, nullable=True)
    takt: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tekst: Mapped[str] = mapped_column(Text)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Vote(Base):
    __tablename__ = "votes"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    vrsta: Mapped[str] = mapped_column(String(10), primary_key=True)  # verzija | komentar
    target_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)


class Collection(Base):
    __tablename__ = "collections"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    naziv: Mapped[str] = mapped_column(String(120))
    vidljivost: Mapped[str] = mapped_column(String(12), default="privatna")  # privatna | javna | zajednicka


class CollectionItem(Base):
    __tablename__ = "collection_items"
    collection_id: Mapped[int] = mapped_column(ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("versions.id", ondelete="CASCADE"), primary_key=True)


class CollectionMember(Base):
    __tablename__ = "collection_members"
    collection_id: Mapped[int] = mapped_column(ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    vrsta: Mapped[str] = mapped_column(String(30))
    podaci: Mapped[dict] = mapped_column(JSON)
    procitano: Mapped[bool] = mapped_column(Boolean, default=False)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Correction(Base):
    """Ispravka korisnika kao podatak za trening: akordi i vremena + otisak zvuka (ne audio)."""
    __tablename__ = "corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    version_id: Mapped[int | None] = mapped_column(ForeignKey("versions.id", ondelete="SET NULL"), nullable=True)
    model_verzija: Mapped[str] = mapped_column(String(40))
    otisak_verzija: Mapped[int] = mapped_column(Integer)
    akordi: Mapped[list] = mapped_column(JSON)
    otisak: Mapped[dict] = mapped_column(JSON)
    youtube: Mapped[str | None] = mapped_column(String(300), nullable=True)
    youtube_id: Mapped[str | None] = mapped_column(String(11), nullable=True)
    status: Mapped[str] = mapped_column(String(12))  # referenca | na_pregledu | odbijena
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


def make_sessionmaker(url: str):
    kw = {}
    if url.startswith("sqlite"):
        kw["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kw["poolclass"] = StaticPool
    engine = create_engine(url, **kw)
    if url.startswith("sqlite"):  # SQLite bez ovoga ne poštuje strane ključeve (ni ON DELETE CASCADE)
        @event.listens_for(engine, "connect")
        def _foreign_keys(conn, _record):
            conn.execute("PRAGMA foreign_keys=ON")
    return engine, sessionmaker(engine, expire_on_commit=False)
