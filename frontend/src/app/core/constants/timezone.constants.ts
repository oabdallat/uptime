const _UTC_OFFSET_MINUTES: readonly number[] = [
  -12 * 60,
  -11 * 60,
  -10 * 60,
  -9.5 * 60,
  -9 * 60,
  -8 * 60,
  -7 * 60,
  -6 * 60,
  -5 * 60,
  -4.5 * 60,
  -4 * 60,
  -3.5 * 60,
  -3 * 60,
  -2 * 60,
  -1 * 60,
  0,
  1 * 60,
  2 * 60,
  3 * 60,
  3.5 * 60,
  4 * 60,
  4.5 * 60,
  5 * 60,
  5.5 * 60,
  5.75 * 60,
  6 * 60,
  6.5 * 60,
  7 * 60,
  8 * 60,
  8.75 * 60,
  9 * 60,
  9.5 * 60,
  10 * 60,
  10.5 * 60,
  11 * 60,
  12 * 60,
  12.75 * 60,
  13 * 60,
  14 * 60,
];

export interface TimezoneOffsetOption {
  label: string;
  value: string;
}

function _formatOffset(totalMinutes: number): string {
  const sign = totalMinutes < 0 ? '-' : '+';
  const abs = Math.abs(totalMinutes);
  const hh = String(Math.floor(abs / 60)).padStart(2, '0');
  const mm = String(Math.round(abs % 60)).padStart(2, '0');
  return `${sign}${hh}:${mm}`;
}

export const TIMEZONE_OFFSET_OPTIONS: TimezoneOffsetOption[] = _UTC_OFFSET_MINUTES.map(
  (minutes) => {
    const offset = _formatOffset(minutes);
    return { label: `UTC${offset}`, value: offset };
  },
);

export function deviceTimezoneOffset(): string {
  const deviceMinutes = -new Date().getTimezoneOffset();
  const target = _formatOffset(deviceMinutes);
  if (TIMEZONE_OFFSET_OPTIONS.some((o) => o.value === target)) return target;
  const closest = _UTC_OFFSET_MINUTES.reduce((best, m) =>
    Math.abs(m - deviceMinutes) < Math.abs(best - deviceMinutes) ? m : best,
  );
  return _formatOffset(closest);
}
