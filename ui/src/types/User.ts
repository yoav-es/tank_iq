// ui/src/types/User.ts

/**
 * The signed-in user, as returned by /auth/login and /auth/me.
 */
export interface User {
  id: number;
  username: string;
  email: string;
}
