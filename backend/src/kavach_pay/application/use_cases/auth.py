"""Registration, login and sessions."""

import uuid
from dataclasses import dataclass

from ...domain.accounts import Principal, Role, check_new_password
from ...domain.errors import Kind, Refused, conflict, forbidden, invalid, not_found, session_ended
from ...domain.pins import check_new_pin, no_pin
from ..ports import Events, Hasher, Row, Secrets, Signer, Transaction
from .pins import Pins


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
    idle_hours: int
    device_days: int
    pins: Pins

    async def _limit(self, name: str, key: str, allowed: int) -> None:
        async with self.transaction() as tx:
            attempts, wait = await tx.limits.count(key, self.limits.window_seconds)
        # Refused after the block, so the attempt stays counted.
        if attempts > allowed:
            self.events(name, "rate_limited")
            message = "Too many attempts. Wait a while, then try again."
            raise Refused(Kind.LIMITED, "rate_limited", message, retry_after=wait)

    async def register(
        self, email: str, full_name: str, password: str, address: str, pin: str | None = None
    ) -> tuple[uuid.UUID, str]:
        """The new account and its recovery code, which is shown once."""
        check_new_password(password, email, self.common_passwords)
        if pin is not None:
            check_new_pin(pin)
        await self._limit("register", f"register:{address}", self.limits.registrations)
        hashed, code = await self.hasher.hash(password), self.secrets.recovery_code()
        async with self.transaction() as tx:
            account_id = await tx.accounts.add(email, full_name, hashed)
            if account_id:
                await tx.ledger.open_wallet(account_id)
                await tx.accounts.keep_recovery_code(account_id, self.secrets.digest(code))
        if account_id is None:
            self.events("register", "email_taken")
            raise conflict("email_taken", "An account with this email already exists.", "email")
        if pin is not None:
            # The hash needs the account's id. A failure here leaves an account without a PIN,
            # which its owner can set later.
            pin_hash = await self.pins.hash(account_id, pin)
            async with self.transaction() as tx:
                await tx.pins.keep(account_id, pin_hash)
        self.events("register", "ok", account_id=account_id)
        return account_id, code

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

    async def trust_device(self, who: Principal, password: str) -> str:
        """Lets this browser sign in with the PIN, which is worth nothing in another browser."""
        await self._prove(who, password)
        token = self.secrets.refresh_token()
        async with self.transaction() as tx:
            if await tx.pins.state(who.account_id) is None:
                raise no_pin()
            await tx.devices.trust(who.account_id, self.secrets.digest(token), self.device_days)
            await tx.records.audit(who.account_id, "device_trusted", f"account:{who.account_id}")
        return token

    async def login_with_pin(self, device: str, pin: str, address: str, agent: str) -> Tokens:
        by_address = f"login-address:{address}"
        await self._limit("login", by_address, self.limits.per_address)
        async with self.transaction() as tx:
            account = await tx.devices.owner(self.secrets.digest(device))
        if account is None or not account.active:
            self.events("login", "unknown_device")
            message = "Use your password this time."
            raise Refused(Kind.UNAUTHENTICATED, "unknown_device", message)
        await self.pins.check(account.id, pin, "login")
        refresh = self.secrets.refresh_token()
        async with self.transaction() as tx:
            session_id = await tx.sessions.open(
                account.id, self.secrets.digest(refresh), agent[:200], self.session_days
            )
            await tx.limits.give_back(by_address)
        if session_id is None:
            raise forbidden("account_frozen", "This account is frozen. Contact support.")
        self.events("login", "ok", account_id=account.id, session_id=session_id, with_pin=True)
        return Tokens(self.signer.issue(account.id, session_id), refresh, self.signer.lifetime)

    async def forget_device(self, device: str) -> None:
        async with self.transaction() as tx:
            await tx.devices.forget(self.secrets.digest(device))

    async def security(self, who: Principal) -> Row:
        async with self.transaction() as tx:
            return await tx.accounts.security(who.account_id)

    async def _prove(self, who: Principal, password: str) -> None:
        """Asks for the password again, because an open browser is not enough."""
        key = f"password:{who.account_id}"
        await self._limit("reauthenticate", key, self.limits.per_account)
        async with self.transaction() as tx:
            account = await tx.accounts.by_id(who.account_id)
        if account is None or not await self.hasher.verify(account.password_hash, password):
            raise invalid("wrong_password", "Your password is not right.", "password")
        async with self.transaction() as tx:
            await tx.limits.clear(key)

    async def set_pin(self, who: Principal, password: str, pin: str) -> None:
        """Also the way back from a forgotten or blocked PIN."""
        check_new_pin(pin)
        await self._prove(who, password)
        pin_hash = await self.pins.hash(who.account_id, pin)
        async with self.transaction() as tx:
            await tx.pins.keep(who.account_id, pin_hash)
            # Browsers that were trusted with the old PIN have to earn that again.
            await tx.devices.forget_all(who.account_id)
            await tx.records.audit(who.account_id, "pin_set", f"account:{who.account_id}")
        self.events("set_pin", "ok", account_id=who.account_id)

    async def new_recovery_code(self, who: Principal, password: str) -> str:
        await self._prove(who, password)
        code, target = self.secrets.recovery_code(), f"account:{who.account_id}"
        async with self.transaction() as tx:
            await tx.accounts.keep_recovery_code(who.account_id, self.secrets.digest(code))
            await tx.records.audit(who.account_id, "recovery_code_made", target)
        return code

    async def recover(self, email: str, code: str, password: str, address: str) -> None:
        """For a forgotten password. The code was shown once, and works once."""
        check_new_password(password, email, self.common_passwords)
        await self._limit("recover", f"login-address:{address}", self.limits.per_address)
        await self._limit("recover", f"recover:{email}", self.limits.per_account)
        digest = self.secrets.digest(code.strip().upper())
        hashed = await self.hasher.hash(password)  # before looking, so both answers take as long
        async with self.transaction() as tx:
            account = await tx.accounts.spend_recovery_code(email, digest)
            if account:
                await tx.accounts.set_hash(account.id, account.password_hash, hashed)
                await tx.sessions.revoke_all(account.id, "recovered")
                await tx.devices.forget_all(account.id)
                await tx.limits.clear(f"login:{email}")
                await tx.records.audit(account.id, "password_recovered", f"account:{account.id}")
        if account is None:
            self.events("recover", "wrong_code")
            raise invalid("wrong_code", "The email or the recovery code is not right.", "code")
        self.events("recover", "ok", account_id=account.id)

    async def refresh(self, token: str) -> Tokens:
        new = self.secrets.refresh_token()
        async with self.transaction() as tx:
            found = await tx.sessions.spend(
                self.secrets.digest(token), self.secrets.digest(new), self.idle_hours
            )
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
            await tx.devices.forget_all(who.account_id)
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
            await tx.devices.forget_all(account.id)
            await tx.limits.clear(key)
            await tx.records.audit(account.id, "password_changed", f"account:{account.id}")
        self.events("change_password", "ok", account_id=account.id)
