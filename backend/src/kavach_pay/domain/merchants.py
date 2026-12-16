import uuid
from dataclasses import dataclass
from enum import StrEnum

from .errors import conflict, forbidden


class MerchantStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"
    SUSPENDED = "suspended"


ALLOWED = {
    MerchantStatus.PENDING: {MerchantStatus.APPROVED, MerchantStatus.DECLINED},
    MerchantStatus.APPROVED: {MerchantStatus.SUSPENDED},
    MerchantStatus.SUSPENDED: {MerchantStatus.APPROVED},
    MerchantStatus.DECLINED: {MerchantStatus.APPROVED},
}


@dataclass(frozen=True)
class Merchant:
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    category: str
    status: MerchantStatus
    pay_id: str

    def check_trading(self) -> None:
        if self.status is not MerchantStatus.APPROVED:
            raise forbidden("shop_not_approved", "This shop cannot take payments at the moment.")

    def check_change(self, status: MerchantStatus) -> None:
        if status not in ALLOWED[self.status]:
            raise conflict("bad_status_change", f"This shop is already {self.status}.")
