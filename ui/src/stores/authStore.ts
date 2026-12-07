// ui/src/stores/authStore.ts
import { defineStore } from 'pinia';
import type { User } from '../types/User';
import * as apiService from '../services/api-service';
import { useFuelStore } from './fuelStore';
import { useVehicleStore } from './vehicleStore';

interface AuthState {
  /** The signed-in user, or null. */
  user: User | null;
  /** Whether the server has been asked yet (once per page load). */
  checked: boolean;
}

/**
 * Who is signed in.
 *
 * The session itself lives in an HttpOnly cookie that page scripts cannot
 * read, so the UI learns who is signed in by asking the server (/auth/me)
 * once per page load, and from the answers to sign in and sign out.
 */
export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: null,
    checked: false,
  }),

  getters: {
    isSignedIn: (state): boolean => state.user !== null,
  },

  actions: {
    /** Ask the server who is signed in, the first time only. */
    async ensureChecked(): Promise<void> {
      if (this.checked) return;
      try {
        this.user = await apiService.getCurrentUser();
      } catch (err) {
        // Server unreachable: treat as signed out; signing in will show the error
        console.warn('Could not check the session:', err);
        this.user = null;
      } finally {
        this.checked = true;
      }
    },

    /** Sign in; throws ApiError with a readable message when it fails. */
    async signIn(loginName: string, password: string): Promise<void> {
      this.clear();
      this.user = await apiService.login(loginName, password);
    },

    /** Sign in to the shared demo account. */
    async signInDemo(): Promise<void> {
      this.clear();
      this.user = await apiService.demoLogin();
    },

    /** Delete the account on the server, then forget everything the UI holds. */
    async deleteAccount(password: string): Promise<void> {
      await apiService.deleteAccount(password);
      this.clear();
    },

    /** Sign out on the server, then forget everything the UI holds. */
    async signOut(): Promise<void> {
      try {
        await apiService.logout();
      } finally {
        this.clear();
      }
    },

    /**
     * Forget the user and their data in this browser tab, so the next person
     * to sign in on this computer never sees the previous user's entries.
     */
    clear(): void {
      this.user = null;
      this.checked = true;
      useFuelStore().$reset();
      useVehicleStore().$reset();
    },
  },
});
