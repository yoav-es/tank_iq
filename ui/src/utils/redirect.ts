// ui/src/utils/redirect.ts

/** The page to show after signing in when no other page was asked for. */
export const HOME = '/dashboard';

/**
 * Where to go after signing in: the page the user asked for, but only a
 * path inside this app. Accepting any URL here would let a crafted link
 * (/login?redirect=https://evil.example) send users to another site right
 * after they sign in (an "open redirect"). "//host" and "/\host" are also
 * read by browsers as other sites, so they are refused too.
 */
export function safeRedirect(target: unknown): string {
  if (typeof target !== 'string') return HOME;
  if (!target.startsWith('/') || target.startsWith('//') || target.startsWith('/\\')) return HOME;
  return target;
}
