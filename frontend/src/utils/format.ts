export const inr = (val: number | null | undefined, compact = false): string => {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  if (compact) {
    if (Math.abs(val) >= 10_000_000) return `₹${(val / 10_000_000).toFixed(2)} Cr`;
    if (Math.abs(val) >= 100_000) return `₹${(val / 100_000).toFixed(2)} L`;
    return `₹${Math.round(val).toLocaleString("en-IN")}`;
  }
  return `₹${Math.round(val).toLocaleString("en-IN")}`;
};

export const pct = (val: number | null | undefined, decimals = 1): string => {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return `${val.toFixed(decimals)}%`;
};

export const collateralLabel = (c: string): string => {
  const map: Record<string, string> = {
    rera_flat: "RERA Flat",
    freehold: "Freehold",
    society_patta: "Society Patta",
    gram_panchayat: "Gram Panchayat",
    lal_dora: "Lal Dora",
  };
  return map[c] || c;
};
