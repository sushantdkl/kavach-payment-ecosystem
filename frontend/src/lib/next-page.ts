/** Where to go after signing in. Only a path on this website is accepted, never another site. */
export function nextPage(wanted: unknown): string {
  if (typeof wanted !== "string" || !/^\/[a-z]/.test(wanted) || /[\\\s]/.test(wanted)) return "/customer";
  return wanted;
}
