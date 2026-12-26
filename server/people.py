"""Accounts for riders, contractors and engineers, and what each of them may do.

Riders make their own account. Contractors join with a link from an engineer. Engineers need the engineer code.
"""

import hashlib
import hmac
import secrets
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AfterValidator, BaseModel, StringConstraints

from .store import Store


class Role(StrEnum):
    RIDER = "rider"
    CONTRACTOR = "contractor"
    ENGINEER = "engineer"


THE_ACCOUNT = {Role.RIDER: "a rider account", Role.CONTRACTOR: "a contractor account", Role.ENGINEER: "an engineer account"}
COOKIE = "pratyaksh_session"
STAYS_IN = timedelta(days=7)
MOST_WRONG, WRONG_COUNTS_FOR = 8, timedelta(minutes=15)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80), AfterValidator(lambda words: " ".join(words.split()))]
Company = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120), AfterValidator(lambda words: " ".join(words.split()))]
Username = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9._@+-]{3,60}$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=200)]


@dataclass(frozen=True)
class Person:
    id: str
    role: Role
    name: str


# --- Passwords: only a slow, salted hash is ever kept ---


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()}"


NOBODY = hash_password(secrets.token_hex())  # checked when a username doesn't exist, so both answers take as long


def password_is_right(password: str, kept: str | None) -> bool:
    kept = kept or NOBODY
    return hmac.compare_digest(hash_password(password, bytes.fromhex(kept.partition("$")[0])), kept) and kept != NOBODY


class Guesses:
    """Stops someone from trying password after password."""

    def __init__(self, clock: Callable[[], datetime]) -> None:
        self.clock, self.lock = clock, Lock()
        self.wrong: defaultdict[tuple[str, str], list[datetime]] = defaultdict(list)

    def check(self, request: Request, what: str) -> None:
        with self.lock:
            if len(self._recent(self._key(request, what))) >= MOST_WRONG:
                raise HTTPException(429, "Too many wrong tries. Wait 15 minutes and try again.")

    def add(self, request: Request, what: str) -> None:
        with self.lock:
            self.wrong[self._key(request, what)].append(self.clock())
            for key in list(self.wrong):
                self._recent(key)

    def _recent(self, key: tuple[str, str]) -> list[datetime]:
        recent = [at for at in self.wrong.get(key, []) if self.clock() - at < WRONG_COUNTS_FOR]
        if recent:
            self.wrong[key] = recent
        else:
            self.wrong.pop(key, None)
        return recent

    @staticmethod
    def _key(request: Request, what: str) -> tuple[str, str]:
        return (request.client.host if request.client else "", what)


# --- Who is asking? ---


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def who_is_it(request: Request) -> Person | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    store = _store(request)
    row = store.person_signed_in(_token_hash(token))
    if row is None or datetime.fromisoformat(row["expires_at"]) <= store.clock():
        return None
    return Person(row["id"], Role(row["role"]), row["name"])


def only(role: Role) -> Callable[[Request], Person]:
    def check(request: Request) -> Person:
        person = who_is_it(request)
        if person is None:
            raise HTTPException(401, "Please sign in again.")
        if person.role is not role:
            raise HTTPException(403, f"This needs {THE_ACCOUNT[role]}.")
        return person

    return check


Anyone = Annotated[Person | None, Depends(who_is_it)]
engineers_only = only(Role.ENGINEER)
Engineer = Annotated[Person, Depends(engineers_only)]
Contractor = Annotated[Person, Depends(only(Role.CONTRACTOR))]


# --- Signing in and out ---

router = APIRouter(prefix="/api")


class SignIn(BaseModel):
    role: Role
    username: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=200)]
    password: Annotated[str, StringConstraints(max_length=200)]


class NewLogin(BaseModel):
    username: Username
    password: Password


class NewRider(NewLogin):
    name: Name


class NewEngineer(NewRider):
    code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class NewContractor(BaseModel):
    name: Company


@router.get("/session")
def session(person: Anyone) -> dict | None:
    return _shown(person) if person else None


@router.post("/session")
def sign_in(details: SignIn, request: Request, response: Response) -> dict:
    guesses: Guesses = request.app.state.guesses
    guesses.check(request, details.username)
    row = _store(request).person_called(details.username)
    if not password_is_right(details.password, row["password"] if row else None):
        guesses.add(request, details.username)
        raise HTTPException(401, "That username or password isn’t right.")
    person = Person(row["id"], Role(row["role"]), row["name"])
    if person.role is not details.role:
        raise HTTPException(403, f"This is {THE_ACCOUNT[person.role]}. Choose “{person.role.capitalize()}” above to sign in.")
    return _start(person, request, response)


@router.post("/session/end")
def sign_out(request: Request, response: Response) -> None:
    if token := request.cookies.get(COOKIE):
        _store(request).end_session(_token_hash(token))
    response.delete_cookie(COOKIE, path="/api")


@router.post("/riders", status_code=201)
def join_as_rider(new: NewRider, request: Request, response: Response) -> dict:
    return _join(Role.RIDER, new, request, response)


@router.post("/engineers", status_code=201)
def join_as_engineer(new: NewEngineer, request: Request, response: Response) -> dict:
    guesses: Guesses = request.app.state.guesses
    guesses.check(request, " engineer code")
    if not hmac.compare_digest(new.code.encode(), request.app.state.code.encode()):
        guesses.add(request, " engineer code")
        raise HTTPException(403, "That engineer code isn’t right.")
    return _join(Role.ENGINEER, new, request, response)


@router.get("/join/{key}")
def who_is_joining(key: str, request: Request) -> dict:
    return {"name": _invited(key, request)["name"]}


@router.post("/join/{key}", status_code=201)
def join_as_contractor(key: str, login: NewLogin, request: Request, response: Response) -> dict:
    """The link works once. The company name comes from the engineer, so nobody can join under another name."""
    invited = _invited(key, request)
    if not _store(request).accept_invitation(key, login.username, hash_password(login.password)):
        raise _taken()
    return _start(Person(invited["id"], Role.CONTRACTOR, invited["name"]), request, response)


# --- Contractors, for engineers ---


@router.get("/contractors")
def list_contractors(engineer: Engineer, request: Request) -> list[dict]:
    return [
        {"id": c["id"], "name": c["name"], "joined": c["username"] is not None, "join_key": c["join_key"], "open_sites": c["open_sites"]}
        for c in _store(request).contractors()
    ]


@router.post("/contractors", status_code=201)
def add_contractor(new: NewContractor, engineer: Engineer, request: Request) -> dict:
    return {"name": _store(request).contractor_for(new.name)}


@router.post("/contractors/{contractor_id}/new-link")
def make_new_link(contractor_id: str, engineer: Engineer, request: Request) -> None:
    """For a lost password or a link that reached the wrong person. The old sign-in stops at once."""
    if not _store(request).invite_again(contractor_id):
        raise HTTPException(404, "No such contractor.")


def _join(role: Role, new: NewRider, request: Request, response: Response) -> dict:
    person_id = _store(request).add_person(role, new.name, new.username, hash_password(new.password))
    if person_id is None:
        raise _taken()
    return _start(Person(person_id, role, new.name), request, response)


def _start(person: Person, request: Request, response: Response) -> dict:
    store, token = _store(request), secrets.token_urlsafe(32)
    store.start_session(_token_hash(token), person.id, (store.clock() + STAYS_IN).isoformat())
    # Page scripts can't read this cookie, and other sites can't make the browser send it with a form.
    response.set_cookie(COOKIE, token, max_age=int(STAYS_IN.total_seconds()), path="/api", httponly=True, samesite="lax", secure=request.url.scheme == "https")
    return _shown(person)


def _shown(person: Person) -> dict:
    return {"role": person.role, "name": person.name}


def _invited(key: str, request: Request):
    invited = _store(request).invitation(key)
    if invited is None:
        raise HTTPException(404, "This joining link has been used or replaced. Sign in, or ask the engineer for a new one.")
    return invited


def _taken() -> HTTPException:
    return HTTPException(409, "That username is taken. Choose another one.")


def _store(request: Request) -> Store:
    return request.app.state.store
