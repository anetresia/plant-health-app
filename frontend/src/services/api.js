
const API_URL = (import.meta.env.VITE_API_URL?.trim() || "http://127.0.0.1:8000").replace(/\/+$/, "");

function request(path, options = {}) {
  const token = sessionStorage.getItem("plantCareToken");
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(path, { ...options, headers });
}

async function readResponse(response) {
  const text = await response.text();
  let data = {};

  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      throw new Error("The server returned an invalid response.");
    }
  }

  if (response.status === 401 && sessionStorage.getItem("plantCareToken")) {
    sessionStorage.removeItem("plantCareToken");
    window.dispatchEvent(new Event("plantcare:expired"));
  }
  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `Request failed (${response.status}).`
    );
  }

  return data;
}

export async function createPerson(name, email, password) {
  const response = await request(`${API_URL}/persons/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email, password }),
  });

  return readResponse(response);
}

export async function verifyPerson(email, password) {
  return readResponse(await request(`${API_URL}/persons/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  }));
}

export async function getCurrentPerson() {
  return readResponse(await request(`${API_URL}/persons/me`));
}

export async function editPlant(id, data) {
  return readResponse(await request(`${API_URL}/plants/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  }));
}

export async function getPlants(search = "") {
  const query = new URLSearchParams({
    search,
  });

  const response = await request(
    `${API_URL}/plants/?${query.toString()}`
  );

  return readResponse(response);
}

export async function addPlant(plant) {
  const response = await request(`${API_URL}/plants/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: plant.name,
      plant_type: plant.plant_type,
      location: plant.location || null,
    }),
  });

  return readResponse(response);
}

export async function deletePlant(id) {

  const response = await request(
    `${API_URL}/plants/${id}`,
    { method: "DELETE" }
  );

  return readResponse(response);
}

export async function createPlantCheck(checkData) {
  const formData = new FormData();

  formData.append("plant_id", String(checkData.plant_id));
  formData.append("symptoms", checkData.symptoms);
  formData.append("check_date", checkData.check_date);
  formData.append("request_id", checkData.request_id);

  const response = await request(`${API_URL}/plant-checks/`, {
    method: "POST",
    body: formData,
  });

  return readResponse(response);
}

export async function analyzePlantCheck(checkId, imageFile = null) {
  const formData = new FormData();

  if (imageFile instanceof File) {
    formData.append("image", imageFile);

  }

  const response = await request(
    `${API_URL}/plant-checks/${checkId}/analyze`,
    {
      method: "POST",
      body: formData,
    }
  );

  return readResponse(response);
}

export async function getPlantChecks(plantId) {
  const response = await request(
    `${API_URL}/plant-checks/plant/${plantId}`
  );

  return readResponse(response);
}

export async function getCommunityAssessments(filters, signal) {
  const query = new URLSearchParams(filters);
  return readResponse(await request(`${API_URL}/explore?${query}`, { signal, cache: "no-store" }));
}

export async function getCommunityAssessment(id, signal) {
  return readResponse(await request(`${API_URL}/explore/${encodeURIComponent(id)}`, { signal, cache: "no-store" }));
}

export async function getCommunityImage(id, signal) {
  const response = await request(`${API_URL}/explore/${encodeURIComponent(id)}/image`, { signal, cache: "no-store" });
  if (!response.ok) await readResponse(response);
  return response.blob();
}

export async function publishCommunityAssessment(id, preview, photo) {
  const body = new FormData();
  body.append("preview", JSON.stringify(preview));
  body.append("confirmed", "true");
  body.append("photo_approved", String(Boolean(photo)));
  if (photo) {
    const digest = await crypto.subtle.digest("SHA-256", await photo.arrayBuffer());
    body.append("image_digest", Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join(""));
    body.append("image", photo);
  }
  return readResponse(await request(`${API_URL}/plant-checks/${id}/community-share`, { method: "PUT", body }));
}

export async function unpublishCommunityAssessment(id) {
  return readResponse(await request(`${API_URL}/plant-checks/${id}/community-share`, { method: "DELETE" }));
}
