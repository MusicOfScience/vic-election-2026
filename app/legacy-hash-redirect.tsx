"use client";

import { useEffect } from "react";

// Before the multi-election restructure the Victorian dashboard lived at the
// site root, and people shared links such as "/#seats". Those section anchors
// now live under /vic/2026/, so forward any root URL that carries a hash.
export function LegacyHashRedirect() {
  useEffect(() => {
    const { hash, href } = window.location;
    if (hash && hash.length > 1) {
      window.location.replace(new URL(`vic/2026/${hash}`, href).toString());
    }
  }, []);
  return null;
}
