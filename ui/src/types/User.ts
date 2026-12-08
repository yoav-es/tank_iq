// ui/src/types/User.ts

/**
 * The signed-in user, as returned by /auth/login and /auth/me.
 */
export interface User {
  id: number;
  username: string;
  email: string;
  /** The shared demo account: its password cannot be changed and it cannot be deleted. */
  is_demo: boolean;
}

/** Everything stored about the user, as downloaded from the Account page. */
export interface AccountExport {
  exported_at: string;
  account: { username: string; email: string; created_at: string };
  vehicles: unknown[];
  entries: unknown[];
}
