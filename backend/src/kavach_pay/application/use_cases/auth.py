"""Registration, login and sessions."""

import uuid
from dataclasses import dataclass

from ...domain.accounts import Principal, Role, check_new_password
from ...domain.errors import Kind, Refused, conflict, forbidden, invalid, not_found, session_ended
from ..ports import Events, Hasher, Row, Secrets, Signer, Transaction


@dataclass(frozen=True)
class Limits:
    per_account: int
    per_address: int
    registrations: int
    window_seconds: int


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "Bearer"  # noqa: S105 - the scheme name


@dataclass
class Auth:
    transaction: Transaction
    hasher: Hasher
    signer: Signer
    secrets: Secrets
    events: Events
    limits: Limits
    common_passwords: frozenset[str]
    session_days: int

    async def _limit(self, name: str, key: str, allowed: int) -> None:
        async with self.transaction() as tx:
            attempts, wait = await tx.limits.count(key, self.limits.window_seconds)
        # Refused after the block, so the attempt stays counted.
        if attempts > allowed:
            self.events(name, "rate_limited")
            message = "Too many attempts. Wait a while, then try again."
            raise Refused(Kind.LIMITED, "rate_limited", message, retry_after=wait)

    async def register(self, email: str, full_name: str, password: str, address: str) -> uuid.UUID:
        check_new_password(password, email, self.common_passwords)
        await self._limit("register", f"register:{address}", self.limits.registrations)
        hashed = await self.hasher.hash(password)
        async with self.transaction() as tx:
            account_id = await tx.accounts.add(email, full_name, hashed)
            if account_id:
                await tx.ledger.open_wallet(account_id)
        if account_id is None:
            self.events("register", "email_taken")
            raise conflict("email_taken", "An account with this email already exists.", "email")
        self.events("register", "ok", account_id=account_id)
        return account_id

    async def login(self, email: str, password: str, address: str, agent: str) -> Tokens:
        by_address, by_account = f"login-address:{address}", f"login:{email}"
        # Counted before hashing, so a flood of guesses is refused cheaply.
        await self._limit("login", by_address, self.limits.per_address)
        await self._limit("login", by_account, self.limits.per_account)
        async with self.transaction() as tx:
            account = await tx.accounts.by_email(email)
        # An unknown email costs the same hash and gets the same answer.
        right = await self.hasher.verify(account.password_hash if account else None, password)
        if not right or account is None:
            self.events("login", "wrong_credentials")
            message = "The email or password is not right."
            raise Refused(Kind.UNAUTHENTICATED, "wrong_credentials", message)

        upgraded = None
        if account.active and self.hasher.outdated(account.password_hash):
            upgraded = await self.hasher.hash(password)
        refresh = self.secrets.refresh_token()
        async with self.transaction() as tx:
            session_id = await tx.sessions.open(
                account.id, self.secrets.digest(refresh), agent[:200], self.session_days
            )
            if session_id:
                # The address keeps its other attempts, or an attacker could reset them by
                # logging in to their own account.
                await tx.limits.clear(by_account)
                await tx.limits.give_back(by_address)
                if upgraded:
                    await tx.accounts.set_hash(account.id, account.password_hash, upgraded)
        if session_id is None:
            self.events("login", "frozen", account_id=account.id)
            raise forbidden("account_frozen", "This account is frozen. Contact support.")
        self.events("login", "ok", account_id=account.id, session_id=session_id)
        return Tokens(self.signer.issue(account.id, session_id), refresh, self.signer.lifetime)

    async def refresh(self, token: str) -> Tokens:
        new = self.secrets.refresh_token()
        async with self.transaction() as tx:
            found = await tx.sessions.spend(self.secrets.digest(token), self.secrets.digest(new))
        # Refused after the block: refusing inside would undo the revocation.
        if found is None or found[0] != "ok":
            self.events("refresh", "reused" if found else "invalid")
            raise session_ended()
        _, account_id, session_id = found
        self.events("refresh", "ok", account_id=account_id, session_id=session_id)
        return Tokens(self.signer.issue(account_id, session_id), new, self.signer.lifetime)

    async def identify(self, access_token: str) -> Principal:
        """Who is calling. Checked in the database, so a logout or a freeze works at once."""
        ids = self.signer.read(access_token)
        if ids is None:
            message = "Sign in again to continue."
            raise Refused(Kind.UNAUTHENTICATED, "invalid_token", message)
        async with self.transaction() as tx:
            row = await tx.sessions.live(*ids)
        if row is None:
            raise session_ended()
        return Principal(*ids, row["email"], row["full_name"], Role(row["role"]), row["expires_at"])

    async def logout(self, who: Principal) -> None:
        async with self.transaction() as tx:
            await tx.sessions.revoke(who.account_id, who.session_id, "logout")
        self.events("logout", "ok", account_id=who.account_id)

    async def logout_everywhere(self, who: Principal) -> None:
        async with self.transaction() as tx:
            await tx.sessions.revoke_all(who.account_id, "logout_everywhere")
        self.events("logout_everywhere", "ok", account_id=who.account_id)

    async def sessions(self, who: Principal) -> list[Row]:
        async with self.transaction() as tx:
            return await tx.sessions.list_live(who.account_id)

    async def end_session(self, who: Principal, session_id: uuid.UUID) -> None:
        async with self.transaction() as tx:
            if not await tx.sessions.revoke(who.account_id, session_id, "logout"):
                raise not_found("session")

    async def change_password(self, who: Principal, current: str, new: str) -> None:
        check_new_password(new, who.email, self.common_passwords)
        key = f"password:{who.account_id}"
        await self._limit("change_password", key, self.limits.per_account)
        async with self.transaction() as tx:
            account = await tx.accounts.by_id(who.account_id)
        if account is None or not await self.hasher.verify(account.password_hash, current):
            raise invalid("wrong_password", "Your current password is not right.", "current")
        hashed = await self.hasher.hash(new)
        async with self.transaction() as tx:
            await tx.accounts.set_hash(account.id, account.password_hash, hashed)
            await tx.sessions.revoke_all(account.id, "password_changed", keep=who.session_id)
            await tx.limits.clear(key)
            await tx.records.audit(account.id, "password_changed", f"account:{account.id}")
        self.events("change_password", "ok", account_id=account.id)
