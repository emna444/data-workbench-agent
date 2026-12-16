export async function request(path, { method = "GET", data, form } = {}) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: data ? { "Content-Type": "application/json" } : undefined,
    body: form || (data ? JSON.stringify(data) : undefined),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const message = typeof payload?.detail === "string" ? payload.detail : "La requête a échoué.";
    throw new Error(message);
  }
  return payload;
}

export function uploadCsv(file) {
  const form = new FormData();
  form.append("file", file);
  return request("/workspaces", { method: "POST", form });
}

export function downloadJson(value, name) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
