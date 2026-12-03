// A readable label for a deliverable link when the original file name isn't known:
// the last part of the address, or "Attached file" for the API download route
// (which ends in ".../file"), never the raw path (R2-10).
export function fileLabel(url) {
  if (!url || typeof url !== "string") return "Attached file";
  const last = url.split("?")[0].split("/").filter(Boolean).pop() || "";
  if (!last || last === "file" || /^\d+$/.test(last)) return "Attached file";
  try {
    return decodeURIComponent(last);
  } catch {
    return last;
  }
}
