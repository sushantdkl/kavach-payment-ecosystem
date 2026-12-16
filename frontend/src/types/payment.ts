/** What the payment platform answers. Every amount is a whole number of paisa. */
export type Permission =
  | "see"
  | "freeze"
  | "decide_merchant"
  | "check_ledger"
  | "change_roles"
  | "see_kavach"
  | "operate_kavach";
export type Role = "customer" | "viewer" | "operator" | "finance" | "administrator";
export type Session = {
  account_id: string;
  email: string;
  full_name: string;
  session_id: string;
  session_expires_at: string;
  role: Role;
  permissions: Permission[];
};
export type Tokens = { access_token: string; refresh_token: string; expires_in: number };
export type Page<T> = { items: T[]; next: string | null };

export type Wallet = { pay_id: string; balance: number; top_up_left_today: number };
export type MovementKind = "top_up" | "transfer" | "payment" | "refund";
export type Movement = {
  position: number;
  id: string;
  kind: MovementKind;
  amount: number;
  balance_after: number;
  note: string;
  created_at: string;
  counterparty: string;
  payment_reference: string | null;
};
export type PaymentState = "created" | "completed" | "cancelled" | "expired";
export type Checkout = {
  reference: string;
  amount: number;
  description: string;
  state: PaymentState;
  expires_at: string;
  merchant: string;
  category: string;
  merchant_open: boolean;
};
export type Payment = {
  reference: string;
  amount: number;
  refunded: number;
  description: string;
  order_ref: string;
  state: PaymentState;
  created_at: string;
  expires_at: string;
  completed_at: string | null;
  merchant: string;
  payer: string | null;
};
export type Refund = { id: string; amount: number; reason: string; created_at: string };
export type MerchantStatus = "pending" | "approved" | "declined" | "suspended";
export type Merchant = {
  pay_id: string;
  id: string;
  name: string;
  category: string;
  status: MerchantStatus;
  created_at: string;
  balance: number;
  sales_today: number;
  payments_today: number;
};
export type SalesDay = { day: string; payments: number; sales: number; refunds: number };
export type ApiKey = { id: string; name: string; start: string; created_at: string };
export type Webhooks = {
  webhooks: { id: string; url: string; created_at: string }[];
  deliveries: {
    id: string;
    topic: string;
    state: string;
    attempts: number;
    last_result: string | null;
    created_at: string;
    url: string;
  }[];
};
export type Device = { id: string; user_agent: string; last_used_at: string; current: boolean };

export type Overview = {
  customers: number;
  merchants: number;
  waiting_merchants: number;
  payments_today: number;
  volume_today: number;
  transfers_today: number;
  held: number;
};
export type PlatformDay = {
  day: string;
  payments: number;
  volume: number;
  transfers: number;
  transferred: number;
  refunds: number;
  added: number;
};
export type Customer = {
  id: string;
  email: string;
  full_name: string;
  status: "active" | "frozen";
  role: Role;
  created_at: string;
  balance: number;
};
export type CustomerDetails = Customer & { merchant: string | null; sessions: number; transactions: Movement[] };
export type MerchantRow = Omit<Merchant, "sales_today" | "payments_today"> & { owner: string };
export type AuditRow = {
  id: number;
  action: string;
  target: string;
  detail: Record<string, unknown>;
  created_at: string;
  actor: string;
};
export type Reconciliation = {
  id: string;
  findings: { check: string; subject: string; difference: number }[];
  checked: { transactions: number; entries: number; accounts: number; sum_of_all_balances: number };
  created_at: string;
  run_by: string | null;
};
