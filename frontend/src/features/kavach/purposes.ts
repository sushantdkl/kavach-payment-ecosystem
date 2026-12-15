export const purposes: [string, string][] = [
  ["", "All"],
  ["comparison", "Comparison"],
  ["collection", "Training data"],
  ["capacity", "Capacity"],
];

export const readPurpose = (wanted: unknown): string => (purposes.some(([p]) => p === wanted) ? String(wanted) : "");
