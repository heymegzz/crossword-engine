export async function get(key) {
    const response = await fetch("data/" + key + ".json", {
        cache: "no-cache",
        signal: AbortSignal.timeout(12000),
    });
    if (!response.ok)
        throw Error("Unavailable edition");
    const body = await response.json();
    if (!body)
        throw Error("Empty record");
    return body;
}
export function one(selector, scope = document) {
    const found = scope.querySelector(selector);
    if (!found)
        throw Error("Missing " + selector);
    return found;
}
export function escapeText(s) {
    return s
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
}
export function day(d) {
    return new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
    });
}
export const pct = (n) => Math.round(n * 100) + "%";
export const persona = (name) => name.startsWith("sports")
    ? "Sports"
    : name.startsWith("entertainment")
        ? "Entertainment"
        : "Current affairs";
export function failure(parent, retry) {
    parent.innerHTML =
        '<p role="alert">Couldn’t load this edition. Check your connection.</p><button>Try again</button>';
    one("button", parent).onclick = retry;
}
