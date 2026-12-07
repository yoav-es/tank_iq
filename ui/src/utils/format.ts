// ui/src/utils/format.ts
// All numbers are shown in British English style: "74,078 km", "₪34,270.50", "16.15 km/L".

const LOCALE = 'en-GB';

/**
 * Format a date string into DD/MM/YYYY format.
 * Example: "2025-11-28" → "28/11/2025"
 */
export function formatDate(dateStr?: string | null): string {
  if (!dateStr) return '';
  const date = new Date(dateStr);
  if (isNaN(date.getTime())) return '';
  return date.toLocaleDateString(LOCALE); // en-GB gives DD/MM/YYYY
}

function isMissing(value?: number | null): value is null | undefined {
  return value === null || value === undefined || isNaN(value);
}

/**
 * Format a number with thousands separators and at most `decimals` decimals.
 * Example: 1234.5 → "1,234.5"; with minDecimals 2 → "1,234.50"
 */
export function formatNumber(value?: number | null, decimals = 2, minDecimals = 0): string {
  if (isMissing(value)) return '';
  return new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits: minDecimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

/**
 * Format a number as currency, with the symbol in front.
 * Example: 34270.5 → "₪34,270.50"; with decimals 0 → "₪34,271"
 */
export function formatCurrency(
  value?: number | null,
  currency = 'ILS',
  locale = LOCALE,
  decimals = 2,
): string {
  if (isMissing(value)) return '';
  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

/**
 * Format a percentage.
 */
export function formatPercentage(value?: number | null, decimals = 2): string {
  if (isMissing(value)) return '';
  return `${(value * 100).toFixed(decimals)}%`;
}

/**
 * Format a distance in kilometres.
 * Example: 74078.4 → "74,078 km"; with decimals 1 → "74,078.4 km"
 */
export function formatDistance(value?: number | null, decimals = 0): string {
  if (isMissing(value)) return '';
  return `${formatNumber(value, decimals)} km`;
}

/**
 * Format fuel efficiency.
 * Example: 16.153 → "16.15 km/L"
 */
export function formatEfficiency(value?: number | null, decimals = 2): string {
  if (isMissing(value)) return '';
  return `${formatNumber(value, decimals, decimals)} km/L`;
}
