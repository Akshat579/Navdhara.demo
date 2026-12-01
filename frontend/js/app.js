
// ==========================================
// NAVDHARA AI VERSE - FRONTEND APPLICATION
// ==========================================

// NAVDHARA: Global API Authentication
(() => {
    const originalFetch = window.fetch.bind(window);

    window.fetch = function (input, init = {}) {
        const url = typeof input === "string"
            ? input
            : input.url;

        const isBackendRequest =
            url.startsWith("http://127.0.0.1:8000") ||
            url.startsWith("http://localhost:8000");

        if (isBackendRequest) {
            const headers = new Headers(
                input instanceof Request ? input.headers : undefined
            );

            new Headers(init.headers || {}).forEach((value, key) => {
                headers.set(key, value);
            });

            const token = sessionStorage.getItem("navdhara_token");

            if (token && !headers.has("Authorization")) {
                headers.set("Authorization", `Bearer ${token}`);
            }

            init = { ...init, headers };
        }

        return originalFetch(input, init);
    };
})();

const API_BASE_URL = "http://127.0.0.1:8000";

// ==========================================
// AUTHENTICATION GUARD + CENTRAL API AUTH
// ==========================================

const AUTH_TOKEN_KEY = "navdhara_token";
const AUTH_USER_KEY = "navdhara_user";

// Redirect users who are not logged in.
if (!sessionStorage.getItem(AUTH_TOKEN_KEY)) {
    window.location.replace("login.html");
}

// Automatically attach JWT to every backend request.
const originalFetch = window.fetch.bind(window);

window.fetch = async function (input, init = {}) {

    const requestUrl =
        typeof input === "string" || input instanceof URL
            ? String(input)
            : input.url;

    // Leave external requests untouched.
    if (!requestUrl.startsWith(API_BASE_URL)) {
        return originalFetch(input, init);
    }

    const headers = new Headers(
        input instanceof Request ? input.headers : undefined
    );

    new Headers(init.headers || {}).forEach((value, key) => {
        headers.set(key, value);
    });

    const token = sessionStorage.getItem(AUTH_TOKEN_KEY);

    if (token) {
        headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await originalFetch(input, {
        ...init,
        headers
    });

    // Invalid or expired login.
    if (response.status === 401) {

        sessionStorage.removeItem(AUTH_TOKEN_KEY);
        sessionStorage.removeItem(AUTH_USER_KEY);

        if (!window.location.pathname.toLowerCase().endsWith("/login.html")) {
            window.location.replace("login.html");
        }
    }

    return response;
};

// ==========================================
// LOGOUT
// ==========================================

document.addEventListener("DOMContentLoaded", function () {

    document.querySelectorAll(
        "#logoutButton, #logoutBtn, #logout, [data-logout], .logout-button, .logout-btn"
    ).forEach(element => {

        element.addEventListener("click", function (event) {

            event.preventDefault();

            sessionStorage.removeItem(AUTH_TOKEN_KEY);
            sessionStorage.removeItem(AUTH_USER_KEY);

            window.location.replace("login.html");
        });

    });

});

let cows = [];
let activeProfileCowTag = null;


// ==========================================
// API REQUEST HELPER
// ==========================================

async function apiRequest(endpoint, options = {}) {
    const headers = { ...options.headers };

    // Do not set JSON Content-Type for FormData.
    // The browser must set its own multipart boundary.
    if (!(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        const detail = data.detail;
        const errorMessage = typeof detail === "string"
            ? detail
            : (detail && typeof detail === "object"
                ? (detail.message || detail.error || JSON.stringify(detail))
                : (data.message || `Request failed: ${response.status}`));
        throw new Error(errorMessage);
    }

    return data;
}


// ==========================================
// LOAD COW RECORDS
// ==========================================

async function loadCows() {
    const recentContainer = document.getElementById("recentCows");
    const registryContainer = document.getElementById("cowRegistryList");

    try {
        cows = await apiRequest("/cows/");

        if (!Array.isArray(cows)) {
            throw new Error("Unexpected response from cow registry.");
        }

        updateDashboardStats();
        displayRecentCows(cows.slice(-5).reverse());
        displayCowRegistry(cows);

    } catch (error) {
        console.error("Unable to load cows:", error);

        if (recentContainer) {
            recentContainer.innerHTML = `
                <p class="empty-state">
                    Unable to load cow records. Check whether the backend is running.
                </p>
            `;
        }

        if (registryContainer) {
            registryContainer.innerHTML = `
                <p class="empty-state">
                    Could not connect to the cow registry.
                </p>
            `;
        }

        const total = document.getElementById("totalCows");
        const healthy = document.getElementById("healthyCows");

        if (total) total.textContent = "--";
        if (healthy) healthy.textContent = "--";
    }
}


// ==========================================
// DASHBOARD STATISTICS
// ==========================================

function updateDashboardStats() {
    const total = document.getElementById("totalCows");
    const healthy = document.getElementById("healthyCows");

    const reportTotal = document.getElementById("reportTotalCows");

    // Dashboard statistics
    if (total) {
        total.textContent = cows.length;
    }

    if (healthy) {
        healthy.textContent = "--";
    }

    // Reports summary
    if (reportTotal) {
        reportTotal.textContent = cows.length;
    }
}


// ==========================================
// DISPLAY RECENT COWS
// ==========================================

function displayRecentCows(recentCows) {
    const container = document.getElementById("recentCows");

    if (!container) return;

    if (recentCows.length === 0) {
        container.innerHTML = `
            <p class="empty-state">No cows registered yet.</p>
        `;
        return;
    }

    container.innerHTML = recentCows.map(cow => `
        <div class="cow-row">
            <div class="cow-avatar">🐄</div>
            <div class="cow-info">
                <strong>${escapeHTML(cow.name)}</strong>
                <small>
                    ${escapeHTML(cow.cow_tag)}
                    ${cow.breed ? " • " + escapeHTML(cow.breed) : ""}
                </small>
            </div>
        </div>
    `).join("");
}


// ==========================================
// DISPLAY COW REGISTRY
// ==========================================

function displayCowRegistry(cowList) {
    const container = document.getElementById("cowRegistryList");

    if (!container) return;

    if (cowList.length === 0) {
        container.innerHTML = `
            <p class="empty-state">No registered cows found.</p>
        `;
        return;
    }

    container.innerHTML = `
        <div class="registry-table-wrapper">
            <table class="registry-table">
                <thead>
                    <tr>
                        <th>Cow ID</th>
                        <th>Name</th>
                        <th>Breed</th>
                        <th>Age</th>
                        <th>Gender</th>
                        <th>Actions</th>
                    </tr>
                </thead>

                <tbody>
                    ${cowList.map(cow => `
                        <tr>
                            <td>${escapeHTML(cow.cow_tag)}</td>
                            <td>${escapeHTML(cow.name)}</td>
                            <td>${escapeHTML(cow.breed || "Not specified")}</td>
                            <td>${cow.age ?? "—"}</td>
                            <td>${escapeHTML(cow.gender || "—")}</td>
                            <td>
                                <button
                                    class="view-button"
                                    data-view-cow="${escapeHTML(cow.cow_tag)}">
                                    View
                                </button>

                                <button
                                    class="edit-button"
                                    data-edit-cow="${escapeHTML(cow.cow_tag)}">
                                    Edit
                                </button>

                                <button
                                    class="delete-button"
                                    data-delete-cow="${escapeHTML(cow.cow_tag)}">
                                    Delete
                                </button>
                            </td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
    `;
}


// ==========================================
// SAFE HTML OUTPUT
// ==========================================

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}


// ==========================================
// REGISTER A NEW COW
// ==========================================


function initializeCowRegistration() {
    const form = document.getElementById("registerCowForm");
    if (!form) return;

    const photoInput = document.getElementById("registrationCowPhoto");
    const selectPhotoButton = document.getElementById("selectRegistrationCowPhoto");
    const registrationCowCameraButton =
    document.getElementById("openRegistrationCowCamera");
    const removePhotoButton = document.getElementById("removeRegistrationCowPhoto");
    const previewContainer = document.getElementById("registrationCowPhotoPreviewContainer");
    const previewImage = document.getElementById("registrationCowPhotoPreview");
    const photoMessage = document.getElementById("registrationCowPhotoMessage");

    const message = document.getElementById("registrationMessage");
    const submitButton = form.querySelector('button[type="submit"]');

    let photoPreviewURL = null;

    function clearRegistrationPhoto() {
        if (photoPreviewURL) {
            URL.revokeObjectURL(photoPreviewURL);
            photoPreviewURL = null;
        }

        photoInput.value = "";
        previewImage.removeAttribute("src");
        previewContainer.hidden = true;

        photoMessage.textContent =
            "A clear JPG or PNG photo is required. Maximum size: 5 MB.";
        photoMessage.style.color = "";
    }

    function showPhotoError(text) {
        photoMessage.textContent = text;
        photoMessage.style.color = "#c0392b";
    }

    selectPhotoButton.addEventListener("click", () => {
        photoInput.click();
    });

    photoInput.addEventListener("change", function () {
        const photo = photoInput.files?.[0];

        if (registrationCowCameraButton) {
    registrationCowCameraButton.addEventListener("click", function () {
        openCamera(
            document.getElementById("registrationCowPhoto")
        );
    });
}

        if (!photo) {
            clearRegistrationPhoto();
            return;
        }

        if (!["image/jpeg", "image/png"].includes(photo.type)) {
            clearRegistrationPhoto();
            showPhotoError("Only JPG and PNG images are allowed.");
            return;
        }

        if (photo.size === 0 || photo.size > 5 * 1024 * 1024) {
            clearRegistrationPhoto();
            showPhotoError("Photo must be non-empty and smaller than 5 MB.");
            return;
        }

        if (photoPreviewURL) {
            URL.revokeObjectURL(photoPreviewURL);
        }

        photoPreviewURL = URL.createObjectURL(photo);
        previewImage.src = photoPreviewURL;
        previewContainer.hidden = false;

        photoMessage.textContent = photoInput.files.length + " muzzle photo(s) selected. Minimum 1; no maximum.";
        photoMessage.style.color = "#286b45";
    });

    removePhotoButton.addEventListener("click", clearRegistrationPhoto);

    form.addEventListener("submit", async function (event) {
        event.preventDefault();

        const cowTag = document.getElementById("cowId").value.trim();
        const name = document.getElementById("cowName").value.trim();
        const breed = document.getElementById("breed").value.trim();
        const age = document.getElementById("age").value;
        const gender = document.getElementById("gender").value;
        const selectedPhotos = Array.from(photoInput.files || []);
        const photo = selectedPhotos[0];

        if (!cowTag || !name) {
            message.textContent = "Cow ID and name are required.";
            message.style.color = "#c0392b";
            return;
        }

        if (!photo) {
            message.textContent =
                "Please upload or capture a cow photograph before registration.";
            message.style.color = "#c0392b";

            photoMessage.scrollIntoView({
                behavior: "smooth",
                block: "center"
            });

            return;
        }

        if (selectedPhotos.some(item =>
            !["image/jpeg", "image/png"].includes(item.type) ||
            item.size === 0 || item.size > 5 * 1024 * 1024
        )) {
            message.textContent = "Every muzzle photo must be a valid JPG or PNG smaller than 5 MB.";
            message.style.color = "#c0392b";
            return;
        }

        const formData = new FormData();

        formData.append("cow_tag", cowTag);
        formData.append("name", name);
        formData.append("breed", breed);
        formData.append("age", age);
        formData.append("gender", gender);
        formData.append("photo", photo);

        try {
            submitButton.disabled = true;
            submitButton.textContent = "Registering cow...";
            
            message.textContent =
                "Saving cow details and generating AI reference. Please wait...";
            message.style.color = "#849087";

            const result = await apiRequest("/cows/register", {
                method: "POST",
                body: formData
            });

            let savedPhotoCount = 1;
            if (selectedPhotos.length > 1) {
                const extraPhotoData = new FormData();
                selectedPhotos.slice(1).forEach(item => extraPhotoData.append("photos", item));
                try {
                    const extraResult = await apiRequest(
                        "/cows/" + encodeURIComponent(cowTag) + "/muzzle-photos",
                        { method: "POST", body: extraPhotoData }
                    );
                    savedPhotoCount = extraResult.total_reference_photos || selectedPhotos.length;
                } catch (extraError) {
                    message.textContent = "Cow registered with 1 muzzle photo, but additional angles failed: " + extraError.message + ". You can add them later from the cow profile.";
                    message.style.color = "#b7791f";
                    await loadCows();
                    return;
                }
            }

            message.textContent =
                (result.message || "Cow registered successfully!") + " AI reference angles saved: " + savedPhotoCount + ".";
            message.style.color = "#286b45";

            form.reset();
            clearRegistrationPhoto();

            await loadCows();

        } catch (error) {
            console.error("Cow registration error:", error);

            message.textContent = error.message;
            message.style.color = "#c0392b";

        } finally {
            submitButton.disabled = false;
            submitButton.textContent = "Save Cow Details";
        }
    });
}

// ==========================================
// SEARCH COWS
// ==========================================

function initializeCowSearch() {
    const searchInput = document.getElementById("cowSearch");

    if (!searchInput) return;

    searchInput.addEventListener("input", function() {
        const query = this.value.trim().toLowerCase();

        const filteredCows = cows.filter(cow => {
            return (
                String(cow.cow_tag || "").toLowerCase().includes(query) ||
                String(cow.name || "").toLowerCase().includes(query) ||
                String(cow.breed || "").toLowerCase().includes(query)
            );
        });

        displayCowRegistry(filteredCows);
    });
}


// ==========================================
// DELETE COW
// ==========================================

function initializeCowDeletion() {
    const container = document.getElementById("cowRegistryList");

    if (!container) return;

    container.addEventListener("click", async function(event) {
        const button = event.target.closest("[data-delete-cow]");

        if (!button) return;

        const cowTag = button.dataset.deleteCow;

        const confirmed = window.confirm(
            `Are you sure you want to delete cow ${cowTag}?`
        );

        if (!confirmed) return;

        try {
            button.disabled = true;

            await apiRequest(
                `/cows/${encodeURIComponent(cowTag)}`,
                { method: "DELETE" }
            );

            await loadCows();

        } catch (error) {
            alert(`Unable to delete cow: ${error.message}`);
            button.disabled = false;
        }
    });
}


// ==========================================
// DASHBOARD NAVIGATION
// ==========================================

function initializeNavigation() {
    const navLinks = document.querySelectorAll(
        ".sidebar .nav-link[href^='#']"
    );

    const sections = document.querySelectorAll(".page-section");

    function showSection(sectionId) {
        const target = document.getElementById(sectionId);

        if (!target || !target.classList.contains("page-section")) {
            return;
        }

        sections.forEach(section => {
            section.hidden = section.id !== sectionId;
            section.style.display = section.id === sectionId ? "block" : "none";
        });

        navLinks.forEach(link => {
            link.classList.toggle(
                "active",
                link.getAttribute("href") === `#${sectionId}`
            );
        });

        window.scrollTo({ top: 0, behavior: "smooth" });
        if (sectionId === "reports") loadProductionAnalytics();
    }

    navLinks.forEach(link => {
        link.addEventListener("click", function(event) {
            const sectionId = this.getAttribute("href").slice(1);

            if (!document.getElementById(sectionId)) return;

            event.preventDefault();

            history.replaceState(null, "", `#${sectionId}`);
            showSection(sectionId);
        });
    });

    document.querySelectorAll("a[href^='#']").forEach(link => {
        link.addEventListener("click", function(event) {
            const sectionId = this.getAttribute("href").slice(1);
            const target = document.getElementById(sectionId);

            if (!target || !target.classList.contains("page-section")) {
                return;
            }

            event.preventDefault();

            history.replaceState(null, "", `#${sectionId}`);
            showSection(sectionId);
        });
    });

    const initialSection = window.location.hash.slice(1);

    showSection(
        document.getElementById(initialSection)?.classList.contains("page-section")
            ? initialSection
            : "dashboard"
    );
}


// ==========================================
// CURRENT DATE
// ==========================================

function displayCurrentDate() {
    const dateElement = document.getElementById("currentDate");

    if (!dateElement) return;

    dateElement.textContent = new Intl.DateTimeFormat(
        navigator.language || "en-IN",
        {
            day: "numeric",
            month: "short",
            year: "numeric"
        }
    ).format(new Date());
}


// ==========================================
// COW EDITING
// ==========================================

function initializeCowEditing() {
    const container = document.getElementById("cowRegistryList");
    const modal = document.getElementById("editCowModal");
    const form = document.getElementById("editCowForm");

    if (!container || !modal || !form) {
        console.error("Edit modal elements are missing.");
        return;
    }

    function closeModal() {
        modal.hidden = true;
    }

    container.addEventListener("click", function(event) {
        const button = event.target.closest("[data-edit-cow]");

        if (!button) return;

        const cowTag = button.dataset.editCow;
        const cow = cows.find(item => item.cow_tag === cowTag);

        if (!cow) return;

        document.getElementById("editCowId").value = cow.cow_tag;
        document.getElementById("editCowName").value = cow.name || "";
        document.getElementById("editBreed").value = cow.breed || "";
        document.getElementById("editAge").value = cow.age ?? "";
        document.getElementById("editGender").value = cow.gender || "";

        document.getElementById("editMessage").textContent = "";

        modal.hidden = false;
    });

    document.getElementById("closeEditModal")
        .addEventListener("click", closeModal);

    document.getElementById("cancelEdit")
        .addEventListener("click", closeModal);

    modal.addEventListener("click", function(event) {
        if (event.target === modal) closeModal();
    });

    form.addEventListener("submit", async function(event) {
        event.preventDefault();

        const cowTag = document.getElementById("editCowId").value;

        const payload = {
            name: document.getElementById("editCowName").value.trim(),
            breed: document.getElementById("editBreed").value.trim() || null,
            age: document.getElementById("editAge").value === ""
                ? null
                : Number(document.getElementById("editAge").value),
            gender: document.getElementById("editGender").value || null
        };

        const message = document.getElementById("editMessage");
        const submitButton = form.querySelector('button[type="submit"]');

        try {
            submitButton.disabled = true;

            await apiRequest(`/cows/${encodeURIComponent(cowTag)}`, {
                method: "PUT",
                body: JSON.stringify(payload)
            });

            message.textContent = "Cow updated successfully!";
            message.style.color = "#286b45";

            await loadCows();

            setTimeout(closeModal, 700);

        } catch (error) {
            message.textContent = error.message;
            message.style.color = "#c0392b";

        } finally {
            submitButton.disabled = false;
        }
    });
}


// ==========================================
// LOAD COW PROFILE PHOTO
// ==========================================

let activeCowPhotoObjectURL = null;

async function displayCowPhoto(cowTag) {
    const photoContainer = document.getElementById("profileCowPhoto");

    if (!photoContainer) return;

    photoContainer.innerHTML = "🐄";

    const cow = cows.find(item => item.cow_tag === cowTag);

    if (!cow || !cow.photo_filename) return;

    try {
        const response = await fetch(
            `${API_BASE_URL}/cows/${encodeURIComponent(cowTag)}/photo?t=${Date.now()}`
        );

        if (!response.ok) {
            throw new Error("Unable to load cow photo.");
        }

        const photoBlob = await response.blob();

        if (activeCowPhotoObjectURL) {
            URL.revokeObjectURL(activeCowPhotoObjectURL);
        }

        activeCowPhotoObjectURL = URL.createObjectURL(photoBlob);

        const image = document.createElement("img");
        image.src = activeCowPhotoObjectURL;
        image.alt = `Photo of ${cow.name || cowTag}`;

        image.onerror = function() {
            photoContainer.innerHTML = "🐄";
        };

        photoContainer.innerHTML = "";
        photoContainer.appendChild(image);

    } catch (error) {
        console.error("Cow photo loading error:", error);
        photoContainer.innerHTML = "🐄";
    }
}

// ==========================================
// COW PROFILE
// ==========================================

function initializeCowProfiles() {
    const container = document.getElementById("cowRegistryList");
    const modal = document.getElementById("cowProfileModal");

    if (!container || !modal) {
        console.error("Cow profile elements are missing.");
        return;
    }

    function closeProfile() {
        modal.hidden = true;
        activeProfileCowTag = null;
    }

    container.addEventListener("click", function(event) {
        const button = event.target.closest("[data-view-cow]");

        if (!button) return;

        const cowTag = button.dataset.viewCow;
        const cow = cows.find(item => item.cow_tag === cowTag);

        if (!cow) return;

        activeProfileCowTag = cowTag;
        activeProfileMatchSimilarity = null;

        document.getElementById("profileCowName").textContent =
            cow.name || "Unnamed Cow";

        document.getElementById("profileCowTag").textContent =
            cow.cow_tag || "—";

        document.getElementById("profileId").textContent =
            cow.cow_tag || "—";

        document.getElementById("profileBreed").textContent =
            cow.breed || "Not specified";

        document.getElementById("profileAge").textContent =
            cow.age == null ? "Not specified" : `${cow.age} years`;

        document.getElementById("profileGender").textContent =
            cow.gender || "Not specified";

        document.getElementById("photoUploadMessage").textContent = "";

        displayCowPhoto(cowTag);

        modal.hidden = false;
        loadCowProfileOverview(cowTag);
    });

    document.getElementById("closeProfileModal")
        .addEventListener("click", closeProfile);

    document.getElementById("profileEditButton")
        .addEventListener("click", function() {
            const cowTag = activeProfileCowTag;

            closeProfile();

            if (!cowTag) return;

            const editButton = document.querySelector(
                `[data-edit-cow="${CSS.escape(cowTag)}"]`
            );

            if (editButton) editButton.click();
        });

    modal.addEventListener("click", function(event) {
        if (event.target === modal) closeProfile();
    });
}


// ==========================================
// COW PHOTO UPLOAD
// ==========================================

function initializeCowPhotoUpload() {
    const uploadButton = document.getElementById("uploadCowPhotoButton");
    const photoInput = document.getElementById("cowPhotoInput");
    const message = document.getElementById("photoUploadMessage");

    if (!uploadButton || !photoInput || !message) {
        console.error("Cow photo upload elements are missing.");
        return;
    }

    uploadButton.addEventListener("click", function() {
        if (!activeProfileCowTag) {
            message.textContent = "Open a cow profile first.";
            return;
        }

        photoInput.click();
    });

    photoInput.addEventListener("change", async function() {
        const photo = photoInput.files[0];

        if (!photo || !activeProfileCowTag) return;

        const cowTag = activeProfileCowTag;

        if (!["image/jpeg", "image/png"].includes(photo.type)) {
            message.textContent = "Only JPG and PNG images are allowed.";
            message.style.color = "#c0392b";
            photoInput.value = "";
            return;
        }

        if (photo.size > 5 * 1024 * 1024) {
            message.textContent = "Image must be smaller than 5 MB.";
            message.style.color = "#c0392b";
            photoInput.value = "";
            return;
        }

        const formData = new FormData();
        formData.append("photo", photo);

        try {
            uploadButton.disabled = true;
            uploadButton.textContent = "Uploading...";
            message.textContent = "Uploading cow photo...";
            message.style.color = "#849087";

            await apiRequest(
                `/cows/${encodeURIComponent(cowTag)}/upload-photo`,
                {
                    method: "POST",
                    body: formData
                }
            );

            message.textContent = "Photo uploaded successfully!";
            message.style.color = "#286b45";

            // Refresh cow data so photo_filename is available.
            await loadCows();

            // Display the newly uploaded image.
            displayCowPhoto(cowTag);

        } catch (error) {
            console.error("Photo upload error:", error);
            message.textContent = error.message;
            message.style.color = "#c0392b";

        } finally {
            uploadButton.disabled = false;
            uploadButton.textContent = "📷 Upload / Change Photo";
            photoInput.value = "";
        }
    });
}


// ==========================================
// LIVE SENSOR MONITORING
// ==========================================

function parseSensorDate(value) {
    if (!value) return null;
    const normalized = String(value).replace(" ", "T");
    return new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(normalized) ? normalized : normalized + "Z");
}

function formatSensorTime(value) {
    if (!value) return "—";
    const date = parseSensorDate(value);
    return !date || Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

function sensorReadingValue(value, digits = 1) {
    if (value === null || value === undefined || value === "") return "—";
    return typeof value === "number" ? value.toFixed(digits) : String(value);
}

function renderCowHeatProfiles(result) {
    const environment = document.getElementById("cowHeatEnvironment");
    const profiles = document.getElementById("cowHeatProfiles");
    if (!environment || !profiles) return;

    const env = result.environment || {};
    const hasThi = env.thi !== null && env.thi !== undefined;
    const riskClass = String(env.risk || "NO_DATA").toLowerCase();
    // Play the entrance animation only once per page session, not on every poll.
    const animateHeatGauges = !window.__navdharaHeatGaugeIntroPlayed;
    environment.innerHTML = hasThi ? `
        <div class="cow-heat-shared-reading">
            <div><small>SHARED FARM TEMPERATURE</small><strong>${Number(env.temperature_c).toFixed(1)} °C</strong></div>
            <div><small>SHARED FARM HUMIDITY</small><strong>${Number(env.humidity_percent).toFixed(1)} %</strong></div>
            <div><small>ENVIRONMENTAL THI</small><strong>${Number(env.thi).toFixed(1)}</strong></div>
            <div><small>ENVIRONMENTAL RISK</small><strong class="heat-risk-${riskClass}">${escapeHTML(env.risk_label || "Unavailable")}</strong></div>
        </div>
        <div class="heat-gauge-block${animateHeatGauges ? " animate-in" : ""}">
            <div class="heat-gauge-title"><span>Farm heat-stress index</span><strong>${Number(env.thi).toFixed(1)} <small>/ 100</small></strong></div>
            <div class="heat-gauge-track" role="img" aria-label="Shared farm THI ${Number(env.thi).toFixed(1)} out of 100">
                <div class="heat-gauge-fill heat-risk-fill-${riskClass}" style="--gauge-level:${Math.max(0, Math.min(100, Number(env.thi)))}%"></div>
                <span class="heat-gauge-marker" style="--gauge-level:${Math.max(0, Math.min(100, Number(env.thi)))}%"></span>
            </div>
            <div class="heat-gauge-scale"><span>0 · Start</span><span>68 · Mild</span><span>72 · Moderate</span><span>80 · High</span><span>100</span></div>
        </div>
        <p class="cow-heat-source">Source: ${escapeHTML(env.device_id || "ESP32")} · Updated: ${escapeHTML(formatSensorTime(env.received_at))}</p>
    ` : '<p class="sensor-history-empty">Waiting for valid live temperature and humidity from ESP32. No risk estimate is available yet.</p>';

    const cows = result.profiles || [];
    profiles.innerHTML = cows.length ? cows.map(cow => `
        <article class="cow-heat-profile">
            <div class="cow-heat-avatar">🐄</div>
            <div class="cow-heat-identity">
                <button type="button" class="cow-inline-link" data-open-cow-profile="${escapeHTML(cow.cow_tag)}">
                    ${escapeHTML(cow.name || "Unnamed cow")} · ${escapeHTML(cow.cow_tag)}
                </button>
                <span>${escapeHTML(cow.breed || "Breed not specified")}</span>
            </div>
            <div class="cow-heat-status heat-risk-${String(cow.environmental_risk || "NO_DATA").toLowerCase()}">
                ${escapeHTML(hasThi ? (env.risk_label || "Unavailable") : "No data")}
                <small>${hasThi ? "Shared farm THI " + Number(cow.thi).toFixed(1) : "Awaiting ESP32 data"}</small>
            </div>
            <span class="cow-heat-shared-tag">Shared reading</span>
            <div class="cow-profile-gauge${animateHeatGauges ? " animate-in" : ""}">
                <div class="cow-profile-gauge-label"><span>Current farm exposure level</span><strong>${hasThi ? Number(cow.thi).toFixed(1) : "—"} / 100</strong></div>
                <div class="heat-gauge-track compact" role="img" aria-label="Shared farm THI exposure level">
                    <div class="heat-gauge-fill heat-risk-fill-${String(cow.environmental_risk || "NO_DATA").toLowerCase()}" style="--gauge-level:${hasThi ? Math.max(0, Math.min(100, Number(cow.thi))) : 0}%"></div>
                    <span class="heat-gauge-marker" style="--gauge-level:${hasThi ? Math.max(0, Math.min(100, Number(cow.thi))) : 0}%"></span>
                </div>
            </div>
            <div class="cow-heat-history">
                <div class="cow-heat-history-heading">
                    <strong>Environmental history</strong>
                    <small>Recent THI samples · shared farm data</small>
                </div>
                <div class="cow-heat-sparkline" aria-label="Recent shared farm THI trend">
                    ${(cow.history || []).slice(-24).map(sample => {
                        const height = Math.max(8, Math.min(100, ((Number(sample.thi) - 55) / 35) * 100));
                        return `<span title="THI ${Number(sample.thi).toFixed(1)} · ${escapeHTML(formatSensorTime(sample.received_at))}" style="height:${height}%"></span>`;
                    }).join("") || '<small>No historical samples yet</small>'}
                </div>
                <div class="cow-heat-exposure">
                    ${Object.entries(cow.estimated_exposure_minutes || {}).map(([level, minutes]) =>
                        `<span><b>${escapeHTML(level)}</b> ${Number(minutes).toFixed(0)} min</span>`
                    ).join("")}
                </div>
            </div>
        </article>
    `).join("") : '<p class="sensor-history-empty">No cows registered in this farm yet. Register cows to create their individual profiles.</p>';
    if (animateHeatGauges) window.__navdharaHeatGaugeIntroPlayed = true;
}

function renderSensorDeviceCard(reading) {
    const received = parseSensorDate(reading.received_at);
    const online = received && !Number.isNaN(received.getTime()) &&
        (Date.now() - received.getTime()) <= 15000;
    const isDairy = (reading.milk_weight_kg != null || reading.hx711_raw != null || reading.milk_ph != null || reading.ph_raw_adc != null || reading.turbidity_ntu != null || reading.turbidity_raw_adc != null || reading.turbidity_raw != null || reading.tds_ppm != null || reading.milk_temperature_c != null);
    const matchedCow = reading.cow_tag
        ? cows.find(cow => cow.cow_tag === reading.cow_tag)
        : null;

    const environmentMetrics = (reading.temperature_c != null || reading.humidity_percent != null || reading.mq135_corrected_resistance_ohms != null || reading.mq135_raw_adc != null || reading.mqRaw != null || reading.mq135_voltage_v != null || reading.mqVoltage != null || reading.heat_index_c != null || reading.heatIndexC != null || reading.dew_point_c != null || reading.dewPoint != null) ? `
        <div class="sensor-device-metrics">
            <div><small>TEMPERATURE</small><strong>${sensorReadingValue(reading.temperature_c, 2)}<span> ?C</span></strong></div>
            <div><small>HUMIDITY</small><strong>${sensorReadingValue(reading.humidity_percent, 1)}<span> %</span></strong></div>
            <div><small>HEAT INDEX</small><strong>${sensorReadingValue(reading.heat_index_c ?? reading.heatIndexC, 2)}<span> °C</span></strong></div>
            <div><small>DEW POINT</small><strong>${sensorReadingValue(reading.dew_point_c ?? reading.dewPoint, 2)}<span> °C</span></strong></div>
            <div><small>MQ135 RAW ADC</small><strong>${sensorReadingValue(reading.mq135_raw_adc ?? reading.mqRaw, 0)}<span> / 4095</span></strong></div>
            <div><small>MQ135 VOLTAGE</small><strong>${sensorReadingValue(reading.mq135_voltage_v ?? reading.mqVoltage, 3)}<span> V</span></strong></div>
        </div>` : "";

    const dairyMetrics = (reading.milk_weight_kg != null || reading.hx711_raw != null || reading.milk_ph != null || reading.ph_raw_adc != null || reading.turbidity_ntu != null || reading.turbidity_raw_adc != null || reading.turbidity_raw != null || reading.tds_ppm != null || reading.milk_temperature_c != null) ? `
        <div class="sensor-device-metrics">
            <div><small>MILK WEIGHT</small><strong>${reading.weight_source === "SIMULATED" && reading.weight_g != null ? sensorReadingValue(reading.weight_g, 0) + " g · SIMULATED" : (reading.milk_weight_kg == null ? (reading.hx711_raw == null ? "—" : "Raw " + sensorReadingValue(reading.hx711_raw, 0) + " counts") : sensorReadingValue(reading.milk_weight_kg, 3) + " kg")}</strong></div>
            <div><small>DS18B20 TEMPERATURE</small><strong>${reading.ds18b20_connected === false || reading.dsConnected === false ? "Disconnected" : sensorReadingValue(reading.milk_temperature_c ?? reading.ds18b20_temperature_c ?? reading.dsTempC, 2) + " °C"}</strong></div>
            <div><small>TDS ESTIMATE</small><strong>${sensorReadingValue(reading.tds_ppm ?? reading.tdsEstimate, 1)}<span> ppm*</span></strong></div>
            <div><small>TDS RAW / VOLTAGE</small><strong>${sensorReadingValue(reading.tds_raw_adc ?? reading.tdsRaw, 0)}<span> ADC · </span>${sensorReadingValue(reading.tds_voltage_v ?? reading.tdsVoltage, 3)}<span> V</span></strong></div>
            <div><small>TURBIDITY</small><strong>${reading.turbidity_ntu == null ? ((reading.turbidity_raw_adc == null && reading.turbidity_raw == null && reading.turbRaw == null) ? "—" : "Raw " + sensorReadingValue(reading.turbidity_raw_adc ?? reading.turbRaw ?? reading.turbidity_raw, 0) + " ADC") : sensorReadingValue(reading.turbidity_ntu, 1) + " NTU"}</strong></div>
            <div><small>TURBIDITY VOLTAGE</small><strong>${sensorReadingValue(reading.turbidity_voltage_v ?? reading.turbVoltage, 3)}<span> V</span></strong></div>
            <div><small>pH</small><strong>${reading.milk_ph == null ? (reading.ph_raw_adc == null ? "Not connected" : "Raw " + sensorReadingValue(reading.ph_raw_adc, 0)) : sensorReadingValue(reading.milk_ph, 2)}</strong></div>
        </div>
        <p class="sensor-device-footnote">${matchedCow
            ? "Cow: " + escapeHTML(matchedCow.name) + " ? " + escapeHTML(matchedCow.cow_tag)
            : (reading.cow_tag ? "Unrecognized cow tag: " + escapeHTML(reading.cow_tag) : "No cow assigned to this live reading")} ? Period: ${escapeHTML(reading.milking_period || "Not supplied")}</p>` : "";

    const metrics = (environmentMetrics || dairyMetrics)
        ? environmentMetrics + dairyMetrics
        : '<p class="sensor-device-footnote">No recognised sensor fields in the latest payload.</p>';

    return `
        <article class="sensor-device-card">
            <div class="sensor-device-card-heading">
                <div><span class="sensor-device-icon">📡</span><div>
                    <strong>${escapeHTML(reading.device_id || "Unknown device")}</strong>
                    <p>Last received: ${escapeHTML(formatSensorTime(reading.received_at))}</p>
                    ${dairyMetrics && matchedCow ? '<button type="button" class="cow-inline-link" data-open-cow-profile="' + escapeHTML(matchedCow.cow_tag) + '">Open ' + escapeHTML(matchedCow.name) + ' profile</button>' : ""}
                </div></div>
                <span class="sensor-device-status ${online ? "online" : "offline"}">${online ? "ONLINE" : "STALE"}</span>
            </div>
            ${metrics}
        </article>`;
}

function renderSensorTrendCharts(items) {
    const container = document.getElementById("sensorTrendCharts");
    if (!container) return;
    const valid = (items || []).filter(item =>
        Number.isFinite(Number(item.temperature_c)) &&
        Number.isFinite(Number(item.humidity_percent))
    ).slice().reverse();

    if (valid.length < 2) {
        container.innerHTML = '<p class="sensor-history-empty">At least two valid live samples are needed to draw a trend. Keep the ESP32 connected to EMQX; Navdhara receives telemetry directly through MQTT.</p>';
        return;
    }

    const chart = (label, key, unit, minPad = 1) => {
        const values = valid.map(item => Number(item[key]));
        const min = Math.min(...values), max = Math.max(...values);
        const span = Math.max(max - min, minPad);
        const points = values.map((value, index) => {
            const x = 12 + (index / (values.length - 1)) * 376;
            const y = 92 - ((value - min) / span) * 70;
            return x.toFixed(1) + "," + y.toFixed(1);
        }).join(" ");
        return `<div class="sensor-trend">
            <div class="sensor-trend-heading"><strong>${label}</strong><span>${min.toFixed(1)}–${max.toFixed(1)} ${unit}</span></div>
            <svg viewBox="0 0 400 110" role="img" aria-label="${label} trend from ${values.length} recent live samples">
                <line x1="12" y1="92" x2="388" y2="92" class="sensor-chart-axis"/>
                <polyline points="${points}" class="sensor-chart-line"/>
                <circle cx="388" cy="${points.split(" ").at(-1).split(",")[1]}" r="4" class="sensor-chart-point"/>
            </svg>
            <div class="sensor-trend-foot"><span>Oldest: ${escapeHTML(formatSensorTime(valid[0].received_at))}</span><span>Latest: ${escapeHTML(formatSensorTime(valid.at(-1).received_at))}</span></div>
        </div>`;
    };

    const thiItems = valid.map(item => {
        const t = Number(item.temperature_c), rh = Number(item.humidity_percent);
        return { ...item, thi: (1.8 * t + 32) - (0.55 - 0.0055 * rh) * (1.8 * t - 26) };
    });
    const thiChart = (() => {
        const values = thiItems.map(item => item.thi);
        const min = Math.min(...values), max = Math.max(...values), span = Math.max(max - min, 1);
        const points = values.map((value, index) =>
            (12 + index / (values.length - 1) * 376).toFixed(1) + "," +
            (92 - (value - min) / span * 70).toFixed(1)
        ).join(" ");
        return `<div class="sensor-trend">
            <div class="sensor-trend-heading"><strong>Temperature-Humidity Index (THI)</strong><span>${min.toFixed(1)}–${max.toFixed(1)}</span></div>
            <svg viewBox="0 0 400 110" role="img" aria-label="THI trend from recent live samples">
                <line x1="12" y1="92" x2="388" y2="92" class="sensor-chart-axis"/>
                <polyline points="${points}" class="sensor-chart-line thi"/>
                <circle cx="388" cy="${points.split(" ").at(-1).split(",")[1]}" r="4" class="sensor-chart-point"/>
            </svg>
            <div class="sensor-trend-foot"><span>68 mild reference band</span><span>72 moderate · 80 high</span></div>
        </div>`;
    })();

    container.innerHTML = chart("Ambient temperature", "temperature_c", "°C") +
        chart("Relative humidity", "humidity_percent", "%", 2) + thiChart;
}

function renderSensorAlerts(devices, historyItems) {
    const container = document.getElementById("sensorAlertList");
    if (!container) return;
    const latest = (devices || []).slice().sort((a, b) =>
        (parseSensorDate(b.received_at)?.getTime() || 0) -
        (parseSensorDate(a.received_at)?.getTime() || 0)
    )[0];
    const alerts = [];

    if (!latest) {
        alerts.push({ level: "warning", title: "No live sensor data", detail: "No ESP32 telemetry is currently available." });
    } else {
        const stamp = parseSensorDate(latest.received_at);
        const age = stamp ? (Date.now() - stamp.getTime()) / 1000 : Infinity;
        if (age > 15000) {
            alerts.push({ level: "warning", title: "ESP32 device is stale or offline", detail: "Last message: " + formatSensorTime(latest.received_at) });
        } else {
            alerts.push({ level: "ok", title: "ESP32 connection active", detail: "Latest message: " + formatSensorTime(latest.received_at) });
        }
        const t = Number(latest.temperature_c), rh = Number(latest.humidity_percent);
        if (Number.isFinite(t) && Number.isFinite(rh) && t >= -20 && t <= 60 && rh >= 0 && rh <= 100) {
            const thi = (1.8 * t + 32) - (0.55 - 0.0055 * rh) * (1.8 * t - 26);
            const level = thi >= 80 ? "warning" : thi >= 72 ? "caution" : thi >= 68 ? "caution" : "ok";
            const title = thi >= 80 ? "High environmental heat-risk" : thi >= 72 ? "Moderate environmental heat-risk" : thi >= 68 ? "Mild environmental heat-risk" : "Low environmental heat-risk";
            alerts.push({ level, title, detail: "THI " + thi.toFixed(1) + " from shared farm temperature and humidity." });
        } else {
            alerts.push({ level: "warning", title: "Environmental readings unavailable", detail: "Temperature or humidity is missing or outside valid limits." });
        }
        if (latest.dht_ok === false) {
            alerts.push({ level: "warning", title: "DHT sensor reports a fault", detail: "Check the DHT11 sensor and its wiring." });
        }
        if (latest.mq135_corrected_resistance_ohms == null) {
            alerts.push({ level: "info", title: "MQ135 reading unavailable", detail: "The sensor may still be warming up or not reporting a valid resistance." });
        }
    }

    container.innerHTML = alerts.map(alert =>
        `<div class="sensor-alert-item ${alert.level}"><span class="sensor-alert-icon">${alert.level === "ok" ? "✓" : alert.level === "warning" ? "!" : alert.level === "caution" ? "◒" : "i"}</span><div><strong>${escapeHTML(alert.title)}</strong><small>${escapeHTML(alert.detail)}</small></div></div>`
    ).join("");
}

async function refreshSensorMonitoring() {
    const section = document.getElementById("monitoring");
    if (!section) return;

    try {
        // Keep the cow heat-risk panel independent: a failure in this
        // additional endpoint must not block the existing device/history UI.
        const [latestResult, historyResult] = await Promise.all([
            apiRequest("/sensors/latest"),
            apiRequest("/sensors/history?limit=200")
        ]);

        try {
            const heatResult = await apiRequest("/sensors/heat-stress");
            renderCowHeatProfiles(heatResult);
        } catch (heatError) {
            console.error("Cow heat-risk load failed:", heatError);
            const environment = document.getElementById("cowHeatEnvironment");
            const profiles = document.getElementById("cowHeatProfiles");
            if (environment) environment.innerHTML =
                '<p class="sensor-history-empty">Could not load farm heat-risk data. ' +
                escapeHTML(heatError.message || "Please refresh or sign in again.") + '</p>';
            if (profiles) profiles.innerHTML = "";
        }

        const devices = latestResult.devices || [];
        const onlineCount = devices.filter(device => {
            const date = parseSensorDate(device.received_at);
            return date && !Number.isNaN(date.getTime()) && Date.now() - date.getTime() <= 15000;
        }).length;

        document.getElementById("sensorTotalDevices").textContent = devices.length;
        document.getElementById("sensorOnlineDevices").textContent = onlineCount;
        document.getElementById("sensorOfflineDevices").textContent = devices.length - onlineCount;

        const grid = document.getElementById("sensorDeviceGrid");
        if (grid) {
            grid.innerHTML = devices.length
                ? devices.map(renderSensorDeviceCard).join("")
                : '<div class="sensor-history-empty">No live devices discovered yet. Check the ESP32 Wi-Fi connection and the backend MQTT subscriber.</div>';
        }

        const connection = document.getElementById("sensorConnection");
        const connectionText = document.getElementById("sensorConnectionText");
        if (connection) connection.classList.toggle("is-online", onlineCount > 0);
        if (connectionText) connectionText.textContent = onlineCount
            ? `${onlineCount} device${onlineCount === 1 ? "" : "s"} online`
            : "No devices online";

        const newest = devices.reduce((latest, item) => {
            const date = parseSensorDate(item.received_at);
            return date && (!latest || date > latest) ? date : latest;
        }, null);
        document.getElementById("sensorLastUpdated").textContent =
            newest ? newest.toLocaleString() : "Waiting for data";

        const body = document.getElementById("sensorHistoryBody");
        const items = historyResult.items || [];
        renderSensorTrendCharts(items);
        renderSensorAlerts(devices, items);
        if (body) {
            body.innerHTML = items.length ? items.map(item => `
                <tr>
                    <td>${escapeHTML(item.device_id || "—")}</td>
                    <td>${item.cow_tag && cows.some(cow => cow.cow_tag === item.cow_tag)
                        ? '<button type="button" class="cow-inline-link" data-open-cow-profile="' + escapeHTML(item.cow_tag) + '">' +
                          escapeHTML((cows.find(cow => cow.cow_tag === item.cow_tag) || {}).name || item.cow_tag) + ' · ' + escapeHTML(item.cow_tag) + '</button>'
                        : (item.device_id === "navdhara_esp32_v2" ? "Farm-wide" : "Unassigned / no cow tag")}</td>
                    <td>${escapeHTML(formatSensorTime(item.received_at))}</td>
                    <td>${item.temperature_c == null ? "—" : Number(item.temperature_c).toFixed(2) + " °C"}</td>
                    <td>${item.humidity_percent == null ? "—" : Number(item.humidity_percent).toFixed(1) + " %"}</td>
                    <td>${item.mq135_corrected_resistance_ohms == null ? "—" : Math.round(Number(item.mq135_corrected_resistance_ohms)).toLocaleString("en-IN") + " Ω"}</td>
                    <td>${item.milk_weight_kg == null ? (item.weight_kg == null ? (item.hx711_raw == null ? "—" : "Raw " + sensorReadingValue(item.hx711_raw, 0)) : sensorReadingValue(item.weight_kg) + " kg") : sensorReadingValue(item.milk_weight_kg) + " kg"}</td>
                    <td>${item.milk_ph == null ? (item.ph_raw_adc == null ? "—" : "Raw " + sensorReadingValue(item.ph_raw_adc, 0)) : sensorReadingValue(item.milk_ph, 2)}</td>
                    <td>${item.turbidity_ntu == null ? (item.turbidity_raw_adc == null ? "—" : "Raw " + sensorReadingValue(item.turbidity_raw_adc, 0)) : sensorReadingValue(item.turbidity_ntu) + " NTU"}</td>
                    <td><span class="sensor-source-live">${escapeHTML(item.data_source || "LIVE_SENSOR")}</span></td>
                </tr>
            `).join("") : '<tr><td colspan="10" class="sensor-history-empty">No live sensor messages have been stored yet. Check the ESP32 connection to EMQX and the backend MQTT subscriber.</td></tr>';
        }
    } catch (error) {
        console.error("Sensor monitoring refresh failed:", error);
        const connectionText = document.getElementById("sensorConnectionText");
        if (connectionText) connectionText.textContent = "Unable to load sensor data";
    }
}

// ==========================================
// DAIRY SENSOR SESSIONS + CALIBRATION UI
// ==========================================
function buildLiveMilkQualityComparison(category, ph, turbidity, tds, milkTemperature) {
    const standards = {
        cow: { fat: 3.2, snf: 8.3 },
        buffalo: { fat: 5.0, snf: 9.0 },
        mixed_cow_buffalo: { fat: 4.5, snf: 8.5 }
    };
    const ref = standards[category] || standards.mixed_cow_buffalo;
    const p = Number(ph), t = Number(milkTemperature), td = Number(tds), tu = Number(turbidity);
    const phValid = ph != null && Number.isFinite(p) && p >= 0 && p <= 14;
    const tempValid = milkTemperature != null && Number.isFinite(t) && t >= -5 && t <= 60;
    const tdsValid = tds != null && Number.isFinite(td) && td >= 0;
    const turbValid = turbidity != null && Number.isFinite(tu) && tu >= 0;
    const phOk = phValid && p >= 6.6 && p <= 6.8;
    const tempStatus = !tempValid ? "NOT_AVAILABLE" : t <= 4 ? "CHILLED_RANGE" : t <= 10 ? "COOLING_RECOMMENDED" : "COOLING_REQUIRED";
    let score = 100, reasons = [];
    if (tempValid && t > 4) { score -= t <= 10 ? 15 : 35; reasons.push(t <= 10 ? "Milk is above the preferred chilled range; cool promptly." : "Milk temperature is high for chilled storage; rapid cooling is recommended."); }
    if (phValid && !phOk) { score -= 25; reasons.push("pH is outside the provisional fresh-milk reference band."); }
    if (!tempValid && !phValid) { score = 70; reasons.push("Only indirect sensor indicators are available; score is a low-confidence estimate."); }
    score = Math.max(0, Math.min(100, score));
    const label = score >= 85 ? "Favourable sensor indications" : score >= 65 ? "Attention recommended" : "High attention required";
    return {
        fat: { measured_percent: null, minimum_percent: ref.fat, status: "NOT_MEASURED_BY_CURRENT_SENSORS" },
        snf: { measured_percent: null, minimum_percent: ref.snf, status: "NOT_MEASURED_BY_CURRENT_SENSORS" },
        ph: { measured: phValid ? p : null, reference_range: "6.6-6.8 (provisional)", status: !phValid ? "NOT_AVAILABLE" : phOk ? "WITHIN_PROVISIONAL_REFERENCE" : "OUTSIDE_PROVISIONAL_REFERENCE" },
        milk_temperature: { measured_c: tempValid ? t : null, reference: "Chilled storage target <=4 C", status: tempStatus },
        tds: { measured_ppm: tdsValid ? td : null, status: tdsValid ? "READING_RECORDED_TREND_ONLY" : "NOT_AVAILABLE" },
        turbidity: { measured_raw: turbValid ? tu : null, reference: "Raw sensor trend; NTU calibration required", status: turbValid ? "READING_RECORDED_TREND_ONLY" : "NOT_AVAILABLE" },
        screening_score: score,
        screening_label: label,
        reasons,
        overall_status: score >= 85 ? "FAVOURABLE_INDICATIONS" : score >= 65 ? "ATTENTION_RECOMMENDED" : "HIGH_ATTENTION",
        notice: "Heuristic sensor-based screening estimate, not a laboratory grade, fat/SNF measurement, adulteration test or food-safety certificate. TDS and turbidity are trend indicators until calibrated with known milk samples."
    };
}

function renderMilkQualityComparison(quality) {
    if (!quality) return '<p class="dairy-quality-note">Milk quality assessment unavailable.</p>';
    const statusLabel = value => String(value || "NOT_AVAILABLE").replaceAll("_", " ");
    const metric = (label, measured, reference, status, unit = "") =>
        '<div class="dairy-quality-metric"><small>' + escapeHTML(label) + '</small>' +
        '<strong>' + escapeHTML(measured == null ? "—" : Number(measured).toFixed(2) + unit) + '</strong>' +
        '<span>Reference: ' + escapeHTML(reference) + '</span>' +
        '<em>' + escapeHTML(statusLabel(status)) + '</em></div>';
    return '<section class="dairy-quality-comparison"><div class="dairy-quality-heading">' +
        '<strong>Milk quality screening · ' + escapeHTML(quality.screening_score) + '/100</strong><span>' + escapeHTML(quality.screening_label) + '</span></div>' +
        '<div class="dairy-quality-grid">' +
        metric("Milk temperature", quality.milk_temperature?.measured_c, quality.milk_temperature?.reference || "Chilled storage <=4 C", quality.milk_temperature?.status, " °C") +
        metric("Milk pH", quality.ph?.measured, quality.ph?.reference_range || "Provisional 6.6-6.8", quality.ph?.status) +
        metric("TDS", quality.tds?.measured_ppm, "Trend indicator; calibration needed", quality.tds?.status, " ppm") +
        metric("Turbidity raw", quality.turbidity?.measured_raw, quality.turbidity?.reference || "Trend indicator", quality.turbidity?.status) +
        metric("Fat", quality.fat?.measured_percent, "Minimum " + quality.fat?.minimum_percent + "%", quality.fat?.status, "%") +
        metric("SNF", quality.snf?.measured_percent, "Minimum " + quality.snf?.minimum_percent + "%", quality.snf?.status, "%") +
        '</div><p class="dairy-quality-note">' + escapeHTML((quality.reasons || []).join(" ") || "No temperature or pH warning detected in the available readings.") + " " + escapeHTML(quality.notice) + '</p></section>';
}

async function refreshDairySensorPanels() {
    const cowSelect = document.getElementById("dairyCowTag");
    if (!cowSelect) return;
    try {
        // Keep active-session visibility independent from history/calibration APIs.
        // A failure in any secondary panel must never hide an already ACTIVE session.
        const [cowsResult, sessionsResult, calibrationsResult, activeSessionsResult] = await Promise.allSettled([
            apiRequest("/cows/"),
            apiRequest("/dairy-sensors/sessions?limit=30"),
            apiRequest("/dairy-sensors/calibrations"),
            apiRequest("/dairy-sensors/sessions/active")
        ]);
        const cows = cowsResult.status === "fulfilled" ? cowsResult.value : [];
        const sessions = sessionsResult.status === "fulfilled" ? sessionsResult.value : { items: [] };
        const calibrations = calibrationsResult.status === "fulfilled" ? calibrationsResult.value : { items: [] };
        const activeSessions = activeSessionsResult.status === "fulfilled" ? activeSessionsResult.value : { items: [] };
        if (activeSessionsResult.status === "rejected") {
            console.error("Active milking session refresh failed:", activeSessionsResult.reason);
        }
        const selected = cowSelect.value;
        cowSelect.innerHTML = '<option value="">Select a cow</option>' +
            (Array.isArray(cows) ? cows.map(cow =>
                '<option value="' + escapeHTML(cow.cow_tag) + '">' +
                escapeHTML(cow.name || cow.cow_tag) + ' · ' + escapeHTML(cow.cow_tag) +
                '</option>').join("") : "");
        if (selected) cowSelect.value = selected;

        const activeBox = document.getElementById("dairyActiveSession");
        if (activeBox) {
            const activeRows = activeSessions.items || [];
            const cards = await Promise.all(activeRows.map(async row => {
                let readings = { milk_weight_kg: null, milk_ph: null, turbidity_ntu: null };
                let lastReceived = null;
                try {
                    const live = await apiRequest("/dairy-sensors/sessions/active/" +
                        encodeURIComponent(row.id) + "/readings");
                    readings = live.readings || readings;
                    lastReceived = live.last_received_at;
                } catch (liveError) {
                    console.warn("Could not refresh active milking readings:", liveError);
                }
                const metric = (value, digits, unit) => value == null
                    ? "Waiting for sensor" : Number(value).toFixed(digits) + unit;
                return '<article class="dairy-history-row"><strong>ACTIVE · ' +
                    escapeHTML(row.cow_name || row.cow_tag) + ' · ' + escapeHTML(row.cow_tag) +
                    '</strong><span>Device: ' + escapeHTML(row.device_id) + ' · ' +
                    escapeHTML(row.milking_period) + ' · ' + escapeHTML(row.sample_type || "fresh_raw") +
                    ' · ' + escapeHTML(row.milk_category || "mixed_cow_buffalo") +
                    ' · Started: ' + escapeHTML(row.started_at) +
                    '</span><div class="sensor-device-metrics">' +
                    '<div><small>MILK WEIGHT</small><strong>' + metric(readings.milk_weight_kg, 3, " kg") + '</strong></div>' +
                    '<div><small>MILK pH</small><strong>' + metric(readings.milk_ph, 2, "") + '</strong></div>' +
                    '<div><small>TURBIDITY · RAW ADC</small><strong>' + metric(readings.turbidity_raw_adc, 0, "") + '</strong><small>Voltage: ' + metric(readings.turbidity_voltage_v, 3, " V") + ' · NTU calibration not supplied</small></div>' +
                    '<div><small>TDS · WATER-BASED ESTIMATE</small><strong>' + metric(readings.tds_ppm, 1, " ppm") + '</strong><small>Raw ADC: ' + metric(readings.tds_raw_adc, 0, "") + ' · Voltage: ' + metric(readings.tds_voltage_v, 3, " V") + '</small></div>' +
                    '<div><small>DHT11 · AMBIENT TEMPERATURE</small><strong>' + metric(readings.dht_temperature_c, 2, " °C") + '</strong><small>' + metric(readings.dht_temperature_f, 2, " °F") + ' · Humidity: ' + metric(readings.humidity_percent, 1, " %") + '</small></div>' +
                    '<div><small>DHT11 · HEAT INDEX / DEW POINT</small><strong>' + metric(readings.heat_index_c, 2, " °C") + '</strong><small>Heat index: ' + metric(readings.heat_index_f, 2, " °F") + ' · Dew point: ' + metric(readings.dew_point_c, 2, " °C") + '</small></div>' +
                    '<div><small>MQ135 · RAW ADC / VOLTAGE</small><strong>' + metric(readings.mq135_raw_adc, 0, "") + '</strong><small>Voltage: ' + metric(readings.mq135_voltage_v, 3, " V") + ' · Gas ppm requires calibration</small></div>' +
                    '<div><small>DS18B20 · TEMPERATURE</small><strong>' + metric(readings.ds18b20_temperature_c, 2, " °C") + '</strong><small>Sensor: ' + (readings.ds18b20_connected == null ? "Waiting" : (readings.ds18b20_connected ? "Connected" : "Disconnected")) + ' · ' + metric(readings.ds18b20_temperature_f, 2, " °F") + ' · ' + metric(readings.ds18b20_temperature_k, 2, " K") + '</small></div>' +
                    '</div>' + renderMilkQualityComparison(buildLiveMilkQualityComparison(
                        row.milk_category, readings.milk_ph, readings.turbidity_ntu
                    )) + '<small>' + (lastReceived ? 'Last sensor message: ' + escapeHTML(lastReceived) : 'No assigned sensor messages received yet') +
                    '</small><button type="button" class="primary-button" data-finish-milking="' +
                    Number(row.id) + '">Finish & Save Session</button></article>';
            }));
            activeBox.innerHTML = cards.length ? cards.join("") :
                '<p class="sensor-history-empty">No active milking session.</p>';
        }

        const sessionBox = document.getElementById("dairySessionHistory");
        if (sessionBox) {
            const rows = sessions.items || [];
            sessionBox.innerHTML = rows.length ? rows.map(row =>
                '<article class="dairy-history-row"><button type="button" class="cow-inline-link" data-open-cow-profile="' + escapeHTML(row.cow_tag) + '">' + escapeHTML(row.cow_name || row.cow_tag) +
                ' · ' + escapeHTML(row.cow_tag) + '</button><span>' +
                escapeHTML(row.milking_period) + ' · ' + escapeHTML(row.sample_type || "fresh_raw") +
                ' · ' + escapeHTML(row.milk_category || "mixed_cow_buffalo") +
                ' · ' + Number(row.milk_weight_kg).toFixed(2) +
                ' kg</span><small>pH: ' + (row.milk_ph == null ? 'Not recorded' : Number(row.milk_ph).toFixed(2)) +
                ' · Turbidity: ' + (row.turbidity_ntu == null ? 'Not recorded' : Number(row.turbidity_ntu).toFixed(1) + ' NTU') +
                '</small><small>Calibration — pH: ' + escapeHTML(row.ph_calibration_status) +
                ', Turbidity: ' + escapeHTML(row.turbidity_calibration_status) +
                ', Load cell: ' + escapeHTML(row.load_cell_calibration_status) +
                '</small><small>Screening: ' + escapeHTML(row.overall_screening_status || "REVIEW_REQUIRED") +
                ' · pH: ' + escapeHTML(row.ph_screening_status || "NOT_RECORDED") +
                ' · Turbidity: ' + escapeHTML(row.turbidity_screening_status || "NOT_VALIDATED") +
                '</small>' + renderMilkQualityComparison(row.quality_comparison) +
                '</article>').join("") : '<p class="sensor-history-empty">No milking sessions recorded yet.</p>';
        }

        const calibrationBox = document.getElementById("dairyCalibrationHistory");
        if (calibrationBox) {
            const rows = calibrations.items || [];
            calibrationBox.innerHTML = rows.length ? rows.map(row =>
                '<article class="dairy-history-row"><strong>' + escapeHTML(row.sensor_type) +
                ' · ' + escapeHTML(row.device_id) + '</strong><span>Reference: ' +
                escapeHTML(row.reference_value) + ' ' + escapeHTML(row.unit) +
                (row.measured_value == null ? '' : ' · Measured: ' + escapeHTML(row.measured_value)) +
                '</span><small>' + escapeHTML(row.method) + ' · ' +
                escapeHTML(row.calibrated_at) + '</small></article>').join("") :
                '<p class="sensor-history-empty">No calibration records. Sensors remain UNCALIBRATED.</p>';
        }
    } catch (error) {
        console.error("Dairy sensor panels failed:", error);
        const box = document.getElementById("dairySessionHistory");
        if (box) box.textContent = "Unable to load dairy sensor data: " + error.message;
    }
}

async function loadProductionAnalytics() {
    const summaryBox = document.getElementById("productionAnalyticsSummary");
    if (!summaryBox) return;
    try {
        const data = await apiRequest("/dairy-sensors/analytics/production");
        const totals = data.totals || {};
        summaryBox.innerHTML = [
            ["Lifetime milk", Number(totals.lifetime_milk_kg || 0).toFixed(2) + " kg"],
            ["Completed sessions", totals.completed_sessions || 0],
            ["Producing cows", totals.producing_cows || 0]
        ].map(([label, value]) =>
            '<article class="stat-card"><p>' + escapeHTML(label) +
            '</p><h2>' + escapeHTML(value) + '</h2><span>Saved milking records</span></article>'
        ).join("");

        const dailyBox = document.getElementById("productionDailyTrend");
        if (dailyBox) {
            const rows = data.daily || [];
            const max = Math.max(0.001, ...rows.map(row => Number(row.milk_kg || 0)));
            dailyBox.innerHTML = rows.length ? rows.map(row =>
                '<div class="production-day-row"><span>' + escapeHTML(row.day) +
                '</span><div class="production-bar-track"><div class="production-bar-fill" style="width:' +
                Math.max(0, Math.min(100, Number(row.milk_kg || 0) / max * 100)) +
                '%"></div></div><strong>' + Number(row.milk_kg || 0).toFixed(2) + ' kg</strong>' +
                '<small>' + Number(row.sessions || 0) + ' sessions</small></div>'
            ).join("") : '<p class="sensor-history-empty">No completed milking sessions in the last 14 days.</p>';
        }

        const alertsBox = document.getElementById("productionAlerts");
        if (alertsBox) {
            const alerts = data.alerts || [];
            alertsBox.innerHTML = alerts.length ? alerts.map(alert =>
                '<article class="dairy-history-row"><strong>' + escapeHTML(alert.cow_name) +
                ' · ' + escapeHTML(alert.cow_tag) + '</strong><span>' +
                escapeHTML(alert.message) + '</span><small>Previous 7 days: ' +
                Number(alert.previous_7d_kg).toFixed(2) + ' kg · Recent 7 days: ' +
                Number(alert.recent_7d_kg).toFixed(2) + ' kg · Change: ' +
                Number(alert.change_percent).toFixed(1) + '%</small></article>'
            ).join("") : '<p class="sensor-history-empty">No production-drop alerts from the available 14-day comparison.</p>';
        }

        const leaderboard = document.getElementById("cowProductionLeaderboard");
        if (leaderboard) {
            const cows = data.cow_leaderboard || [];
            leaderboard.innerHTML = cows.length ? cows.map((cow, index) =>
                '<article class="dairy-history-row"><strong>#' + (index + 1) + ' · ' +
                '<button type="button" class="cow-inline-link" data-open-cow-profile="' +
                escapeHTML(cow.cow_tag) + '">' + escapeHTML(cow.name || cow.cow_tag) +
                ' · ' + escapeHTML(cow.cow_tag) + '</button></strong><div class="sensor-device-metrics">' +
                '<div><small>LIFETIME MILK</small><strong>' + Number(cow.total_kg || 0).toFixed(2) + ' kg</strong></div>' +
                '<div><small>SESSIONS</small><strong>' + Number(cow.session_count || 0) + '</strong></div>' +
                '<div><small>AVG / SESSION</small><strong>' + Number(cow.avg_session_kg || 0).toFixed(2) + ' kg</strong></div>' +
                '</div><small>Last milked: ' + escapeHTML(cow.last_milked_at || "No completed session") +
                '</small></article>'
            ).join("") : '<p class="sensor-history-empty">No registered cows found.</p>';
        }
    } catch (error) {
        console.error("Production analytics failed:", error);
        summaryBox.innerHTML = '<p class="sensor-history-empty">Unable to load production analytics: ' +
            escapeHTML(error.message) + '</p>';
    }
}

function initializeDairySensorForms() {
    const analyticsRefresh = document.getElementById("refreshProductionAnalytics");
    if (analyticsRefresh) analyticsRefresh.addEventListener("click", loadProductionAnalytics);
    const sessionForm = document.getElementById("dairySessionForm");
    if (sessionForm) sessionForm.addEventListener("submit", async event => {
        event.preventDefault();
        const message = document.getElementById("dairySessionMessage");
        const cowTag = document.getElementById("dairyCowTag").value;
        if (!cowTag) {
            message.textContent = "Confirm a registered cow before starting.";
            return;
        }
        const payload = {
            cow_tag: cowTag,
            milking_period: document.getElementById("dairyMilkingPeriod").value,
            sample_type: document.getElementById("dairySampleType").value,
            milk_category: document.getElementById("dairyMilkCategory").value,
            device_id: document.getElementById("dairyDeviceId").value.trim()
        };
        try {
            const result = await apiRequest("/dairy-sensors/sessions/start", {
                method: "POST", body: JSON.stringify(payload)
            });
            message.textContent = "Milking started · Session #" + result.active_session_id +
                ". ESP32 readings will now be assigned to " + result.cow_tag + ".";
            await refreshDairySensorPanels();
        } catch (error) {
            // Refresh the active-session panel even when a start is rejected,
            // so the operator can see which cow currently owns the ESP32.
            await refreshDairySensorPanels();
            message.textContent = error.message || "Could not start milking session.";
        }
    });

    document.addEventListener("click", async event => {
        const button = event.target.closest("[data-finish-milking]");
        if (!button) return;
        const sessionId = button.dataset.finishMilking;
        const message = document.getElementById("dairySessionMessage");
        button.disabled = true;
        if (message) message.textContent = "Collecting the latest assigned ESP32 readings…";
        try {
            const result = await apiRequest("/dairy-sensors/sessions/" + encodeURIComponent(sessionId) + "/finish", {
                method: "POST"
            });
            if (message) message.textContent = "Session saved · " + result.cow_tag +
                " · " + result.milk_weight_kg.toFixed(2) + " kg · Screening: " +
                (result.screening?.overall_status || "REVIEW_REQUIRED") +
                ". This is a screening aid, not a food-safety certification.";
            await refreshDairySensorPanels();
        } catch (error) {
            if (message) message.textContent = error.message || "Could not finish session.";
            button.disabled = false;
        }
    });

    const calibrationForm = document.getElementById("dairyCalibrationForm");
    if (calibrationForm) calibrationForm.addEventListener("submit", async event => {
        event.preventDefault();
        const message = document.getElementById("dairyCalibrationMessage");
        const valueOrNull = id => document.getElementById(id).value === "" ? null : Number(document.getElementById(id).value);
        const payload = {
            device_id: "navdhara_esp32_v2",
            sensor_type: document.getElementById("dairyCalibrationType").value,
            reference_value: Number(document.getElementById("dairyReferenceValue").value),
            measured_value: valueOrNull("dairyMeasuredValue"),
            unit: document.getElementById("dairyCalibrationUnit").value.trim(),
            method: document.getElementById("dairyCalibrationMethod").value.trim(),
            calibration_factor: valueOrNull("dairyCalibrationFactor"),
            notes: document.getElementById("dairyCalibrationNotes").value.trim() || null
        };
        try {
            const result = await apiRequest("/dairy-sensors/calibrations", {
                method: "POST", body: JSON.stringify(payload)
            });
            message.textContent = result.message || "Calibration record saved.";
            calibrationForm.reset();
            await refreshDairySensorPanels();
        } catch (error) {
            message.textContent = error.message || "Could not save calibration record.";
        }
    });
    refreshDairySensorPanels();
    window.setInterval(() => {
        const activeBox = document.getElementById("dairyActiveSession");
        if (activeBox) refreshDairySensorPanels();
    }, 3000);
}

// ==========================================
// APPLICATION INITIALIZATION
// ==========================================

document.addEventListener("DOMContentLoaded", function() {
    initializeLanguage();
    initializeNavigation();
    initializeDairySensorForms();
    initializeCowProfileQuickLinks();

    const refreshSensorsButton = document.getElementById("refreshSensorsButton");
    if (refreshSensorsButton) {
        refreshSensorsButton.addEventListener("click", refreshSensorMonitoring);
    }
    refreshSensorMonitoring();
    window.setInterval(() => {
        const monitoringSection = document.getElementById("monitoring");
        if (monitoringSection && !monitoringSection.hidden) {
            refreshSensorMonitoring();
        }
    }, 3000);

    initializeCowRegistration();
    initializeCowSearch();
    initializeCowDeletion();

    initializeCowEditing();
    initializeCowProfiles();
    initializeCowPhotoUpload();

    displayCurrentDate();
    loadCows();

    console.log("NAVDHARA AI VERSE initialized successfully!");
});


// =====================================
// AI IDENTIFICATION IMAGE UPLOAD
// =====================================


// =====================================
// NAVDHARA V2 - AI COW IDENTIFICATION
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const imageInput = document.getElementById("identificationImage");
    const selectButton = document.getElementById("selectIdentificationImage");
    const previewContainer = document.getElementById("identificationPreviewContainer");
    const previewImage = document.getElementById("identificationPreview");
    const removeButton = document.getElementById("removeIdentificationImage");
    const identifyButton = document.getElementById("identifyCowButton");
    const message = document.getElementById("identificationMessage");
    const dropzone = document.getElementById("identificationDropzone");

    const emptyResult = document.getElementById("identificationResult");
    const matchResult = document.getElementById("identificationMatch");

    if (
        !imageInput ||
        !selectButton ||
        !identifyButton ||
        !message
    ) {
        console.error("AI identification elements are missing.");
        return;
    }

    let selectedImageURL = null;

    // ---------------------------------
    // SELECT IMAGE
    // ---------------------------------

    selectButton.addEventListener("click", function () {
        imageInput.click();
    });
-
    // ---------------------------------
    // IMAGE PREVIEW
    // ---------------------------------

    imageInput.addEventListener("change", function () {

        const file = imageInput.files[0];

        if (!file) return;

        if (!["image/jpeg", "image/png"].includes(file.type)) {
            message.textContent = "Please select a JPG or PNG image.";
            message.style.color = "#c0392b";
            imageInput.value = "";
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            message.textContent = "Image must be smaller than 5 MB.";
            message.style.color = "#c0392b";
            imageInput.value = "";
            return;
        }

        if (selectedImageURL) {
            URL.revokeObjectURL(selectedImageURL);
        }

        selectedImageURL = URL.createObjectURL(file);

        previewImage.src = selectedImageURL;

        previewContainer.hidden = false;
        dropzone.hidden = true;

        identifyButton.disabled = false;

        message.textContent = "Image selected successfully.";
        message.style.color = "#286b45";

        if (emptyResult) emptyResult.hidden = false;
        if (matchResult) matchResult.hidden = true;
    });

    // ---------------------------------
    // REMOVE IMAGE
    // ---------------------------------

    removeButton.addEventListener("click", function () {

        if (selectedImageURL) {
            URL.revokeObjectURL(selectedImageURL);
            selectedImageURL = null;
        }

        imageInput.value = "";
        previewImage.removeAttribute("src");

        previewContainer.hidden = true;
        dropzone.hidden = false;

        identifyButton.disabled = true;

        message.textContent = "";

        if (emptyResult) emptyResult.hidden = false;
        if (matchResult) matchResult.hidden = true;
    });

    // ---------------------------------
    // DISPLAY IDENTIFICATION RESULTS
    // ---------------------------------

async function displayIdentificationResults(data) {

    if (emptyResult) emptyResult.hidden = true;
    if (!matchResult) return;

    matchResult.hidden = false;

    if (!Array.isArray(data.matches) || data.matches.length === 0) {
        matchResult.innerHTML = `
            <div class="identification-empty">
                <div class="result-icon">🔍</div>
                <h3>No Matching Candidates</h3>
                <p>No registered cow matches were found.</p>
            </div>`;
        return;
    }

    const safe = value => String(value ?? "—").replace(/[&<>"']/g, ch => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[ch]);

    const value = (v, suffix = "") =>
        v === null || v === undefined || v === ""
            ? "Not recorded"
            : `${safe(v)}${suffix}`;

    // Fetch profile, milk and health information for each candidate.
    const detailedCandidates = await Promise.all(
        data.matches.map(async candidate => {

            const tag = candidate.cow_tag;

            const [profile, milk, health] = await Promise.allSettled([
                apiRequest(`/cows/${encodeURIComponent(tag)}`),
                apiRequest(`/milk/cow/${encodeURIComponent(tag)}`),
                apiRequest(`/health/cow/${encodeURIComponent(tag)}`)
            ]);

            return {
                candidate,
                profile: profile.status === "fulfilled"
                    ? profile.value : {},
                milk: milk.status === "fulfilled" &&
                    Array.isArray(milk.value) ? milk.value : [],
                health: health.status === "fulfilled" &&
                    Array.isArray(health.value) ? health.value : [],
                loadErrors: [profile, milk, health]
                    .some(result => result.status === "rejected")
            };
        })
    );

    // Milk history display.
    const renderMilk = records => {

        if (!records.length) {
            return `<p class="ai-record-empty">
                No daily milk production records available.
            </p>`;
        }

        return `
            <div class="ai-record-table">

                <div class="ai-record-row ai-record-head">
                    <span>Date</span>
                    <span>Morning</span>
                    <span>Afternoon</span>
                    <span>Evening</span>
                    <span>Total</span>
                </div>

                ${records.slice(0, 5).map(r => `
                    <div class="ai-record-row">
                        <span>${safe(r.production_date)}</span>
                        <span>${value(r.morning_litres, " L")}</span>
                        <span>${value(r.afternoon_litres, " L")}</span>
                        <span>${value(r.evening_litres, " L")}</span>
                        <strong>${value(r.total_litres, " L")}</strong>
                    </div>
                `).join("")}

            </div>
        `;
    };

    // Health history display.
   
// Health history display - SHOW ALL MANUALLY ENTERED RECORDS.

const renderHealth = records => {

    if (!records.length) {
        return `
            <div class="ai-health-empty">
                <span>🩺</span>
                <p>No health records available.</p>
            </div>
        `;
    }

    return `
        <div class="ai-health-list">

            ${records.map(r => `
                <article class="ai-health-item">

                    <div class="ai-health-top">

                        <div class="ai-health-heading">
                            <span class="ai-health-icon">🩺</span>
                            <div>
                                <strong>
                                    ${safe(r.title || r.record_type || "Health Record")}
                                </strong>
                                <small>Veterinary Health Record</small>
                            </div>
                        </div>

                        <span class="ai-health-type">
                            ${safe(r.record_type || "General")}
                        </span>

                    </div>

                    <div class="ai-health-date">
                        <span>📅</span>
                        <span>
                            Recorded on <strong>${safe(r.record_date || "Date unavailable")}</strong>
                        </span>
                    </div>

                    <div class="ai-health-description">
                        ${safe(r.description || "No description provided.")}
                    </div>

                    <div class="ai-health-details">

                        <div class="ai-health-detail">
                            <span>👨‍⚕️ Veterinarian</span>
                            <strong>${safe(r.veterinarian || "Not recorded")}</strong>
                        </div>

                        <div class="ai-health-detail">
                            <span>💊 Medication</span>
                            <strong>${safe(r.medication || "Not recorded")}</strong>
                        </div>

                        <div class="ai-health-detail ai-health-due">
                            <span>⏰ Next Due Date</span>
                            <strong>${safe(r.next_due_date || "Not scheduled")}</strong>
                        </div>

                    </div>

                </article>
            `).join("")}

        </div>
    `;
};


    // Render all candidates. First candidate expanded by default.
    matchResult.innerHTML = `

        <div class="match-status">
            <span>✓</span>
            <strong>AI Candidates Found</strong>
        </div>

        <p class="ai-verification-note">
            Candidates are ranked by muzzle similarity. The score is not a probability or an identity guarantee.
            Confirm the correct cow before starting a milking session.
        </p>

        <div class="ai-candidate-list">

            ${detailedCandidates.map((item, index) => {

                const c = item.candidate;
                const p = item.profile;

                const pct = Math.max(
                    0,
                    Math.min(100, Number(c.similarity || 0) * 100)
                );

                const latestMilk = item.milk[0];

                return `

                    <details class="ai-candidate-card"
                        ${index === 0 ? "open" : ""}>

                        <summary class="ai-candidate-summary">

                            <span class="ai-candidate-rank">
                                ${index + 1}
                            </span>

                            <span class="ai-candidate-title">

                                <strong>
                                    ${safe(p.name || c.cow_name || c.name || "Unnamed Cow")}
                                </strong>

                                <small>
                                    ${safe(p.cow_tag || c.cow_tag)}
                                    ·
                                    ${safe(p.breed || c.breed || "Breed not recorded")}
                                </small>

                            </span>

                            <span class="ai-candidate-score">
                                ${pct.toFixed(2)}%
                            </span>

                            <span class="ai-expand-label">
                                ${index === 0 ? "Top candidate" : "View details"}
                            </span>

                        </summary>

                        <div class="ai-candidate-body">

                            <div class="ai-similarity-track">
                                <span style="width:${pct}%"></span>
                            </div>

                            <div class="ai-candidate-actions">
                                <button type="button" class="primary-button cow-open-profile-button ai-full-profile-action"
                                    data-open-cow-profile="${safe(p.cow_tag || c.cow_tag)}"
                                    data-match-similarity="${Number(c.similarity || 0)}"
                                    aria-label="View full details for ${safe(p.name || c.cow_name || c.name || "this cow")}">
                                    View full cow details →
                                </button>
                                <button type="button" class="secondary-button ai-confirm-cow-action"
                                    data-confirm-cow="${safe(c.cow_tag)}">
                                    Confirm this cow for milking
                                </button>
                            </div>

                            <h4>🐄 Cow Profile</h4>

                            <div class="ai-profile-grid">

                                <div>
                                    <small>Cow ID</small>
                                    <strong>${value(p.cow_tag || c.cow_tag)}</strong>
                                </div>

                                <div>
                                    <small>Name</small>
                                    <strong>${value(p.name || c.cow_name || c.name)}</strong>
                                </div>

                                <div>
                                    <small>Breed</small>
                                    <strong>${value(p.breed || c.breed)}</strong>
                                </div>

                                <div>
                                    <small>Age</small>
                                    <strong>${value(p.age, " years")}</strong>
                                </div>

                                <div>
                                    <small>Gender</small>
                                    <strong>${value(p.gender)}</strong>
                                </div>

                                <div>
                                    <small>Registration Date</small>
                                    <strong>${value(p.registration_date)}</strong>
                                </div>

                            </div>

                            <h4>🥛 Latest Milk Production</h4>

                            ${
                                latestMilk
                                ? `
                                    <div class="ai-profile-grid">

                                        <div>
                                            <small>Date</small>
                                            <strong>${value(latestMilk.production_date)}</strong>
                                        </div>

                                        <div>
                                            <small>Morning</small>
                                            <strong>${value(latestMilk.morning_litres, " L")}</strong>
                                        </div>

                                        <div>
                                            <small>Afternoon</small>
                                            <strong>${value(latestMilk.afternoon_litres, " L")}</strong>
                                        </div>

                                        <div>
                                            <small>Evening</small>
                                            <strong>${value(latestMilk.evening_litres, " L")}</strong>
                                        </div>

                                        <div>
                                            <small>Total</small>
                                            <strong>${value(latestMilk.total_litres, " L")}</strong>
                                        </div>

                                    </div>
                                `
                                : `
                                    <p class="ai-record-empty">
                                        No milk production recorded.
                                    </p>
                                `
                            }

                            <h4>📊 Milk Production History</h4>

                            ${renderMilk(item.milk)}

                            <h4>🩺 Health Records</h4>

                            ${renderHealth(item.health)}

                            ${
                                item.loadErrors
                                ? `
                                    <p class="ai-data-warning">
                                        Some records could not be loaded.
                                        Available information is displayed.
                                    </p>
                                `
                                : ""
                            }

                        </div>

                    </details>

                `;

            }).join("")}

        </div>

        <p class="ai-model-note">
            Model: ${safe(data.model_version || "Navdhara V2")}
            · Manual identity verification required
        </p>

    `;
}


    // ---------------------------------
    // IDENTIFY COW USING V2 API
    // ---------------------------------

    identifyButton.addEventListener("click", async function () {

        const photo = imageInput.files[0];

        if (!photo) {
            message.textContent = "Please select a photograph first.";
            return;
        }

        const formData = new FormData();

        formData.append("photo", photo);

        try {

            identifyButton.disabled = true;
            identifyButton.textContent = "Analysing...";
            
            message.textContent =
                "Navdhara V2 AI is analysing the muzzle photograph...";

            message.style.color = "#849087";

            if (emptyResult) emptyResult.hidden = false;
            if (matchResult) matchResult.hidden = true;

            const data = await apiRequest("/ai/identify", {
                method: "POST",
                body: formData
            });

            if (data.status === "NO_REFERENCES") {

                message.textContent =
                    "No reference photos registered for this farm. Upload a cow profile photo first.";

                message.style.color = "#c0392b";

                return;
            }

            if (data.status === "NO_VALID_REFERENCES") {

                message.textContent =
                    "No valid reference embeddings were found.";

                message.style.color = "#c0392b";

                return;
            }

            if (
                data.status !== "CANDIDATES_FOUND" ||
                !Array.isArray(data.matches)
            ) {
                throw new Error("Unexpected AI identification response.");
            }

            await displayIdentificationResults(data);

            message.textContent =
                "AI analysis completed. Review the candidate results.";

            message.style.color = "#286b45";

        } catch (error) {

            console.error("AI identification error:", error);

            message.textContent =
                "Identification failed: " + error.message;

            message.style.color = "#c0392b";

        } finally {

            identifyButton.disabled = !imageInput.files.length;
            identifyButton.textContent = "🧬 Identify Cow";

        }

    });

    // Operator confirmation is required before a candidate can be used for milking.
    document.addEventListener("click", async function (event) {
        const confirmButton = event.target.closest("[data-confirm-cow]");
        if (!confirmButton) return;

        const cowTag = confirmButton.dataset.confirmCow;
        const cowSelect = document.getElementById("dairyCowTag");
        const sessionMessage = document.getElementById("dairySessionMessage");
        if (!cowSelect || !cowTag) return;

        confirmButton.disabled = true;
        confirmButton.textContent = "Confirming…";
        try {
            await refreshDairySensorPanels();
            const optionExists = Array.from(cowSelect.options).some(option => option.value === cowTag);
            if (!optionExists) throw new Error("This cow is not available in the active farm.");
            cowSelect.value = cowTag;
            if (sessionMessage) {
                sessionMessage.textContent = "Cow " + cowTag +
                    " confirmed by operator. Check the selected cow and start milking when ready.";
            }
            confirmButton.textContent = "✓ Cow confirmed";
            confirmButton.classList.add("is-confirmed");
            document.querySelector('[data-section="monitoring"]')?.click();
            document.getElementById("dairySessionForm")?.scrollIntoView({ behavior: "smooth", block: "center" });
        } catch (error) {
            confirmButton.disabled = false;
            confirmButton.textContent = "Confirm this cow for milking";
            if (sessionMessage) sessionMessage.textContent = error.message;
        }
    });

});



// =====================================
// FARM SETTINGS - BACKEND INTEGRATION
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const SETTINGS_API = "http://127.0.0.1:8000/settings";

    const farmName = document.getElementById("farmName");
    const farmLocation = document.getElementById("farmLocation");
    const farmOwner = document.getElementById("farmOwner");

    const saveFarmButton = document.getElementById("saveFarmSettings");
    const farmMessage = document.getElementById("farmSettingsMessage");

    const healthNotifications = document.getElementById("healthNotifications");
    const milkNotifications = document.getElementById("milkNotifications");
    const deviceNotifications = document.getElementById("deviceNotifications");

    const saveNotificationButton =
        document.getElementById("saveNotificationSettings");

    const notificationMessage =
        document.getElementById("notificationSettingsMessage");


    // ---------------------------------
    // LOAD FARM PROFILE
    // ---------------------------------

    async function loadFarmSettings() {

        try {
            const response = await fetch(`${SETTINGS_API}/farm`);

            if (!response.ok) {
                throw new Error("Unable to load farm settings.");
            }

            const data = await response.json();

            if (farmName) farmName.value = data.farm_name || "";
            if (farmLocation) farmLocation.value = data.farm_location || "";
            if (farmOwner) farmOwner.value = data.farm_owner || "";

        } catch (error) {
            if (farmMessage) {
                farmMessage.textContent = error.message;
                farmMessage.style.color = "#c0392b";
            }
        }
    }


    // ---------------------------------
    // SAVE FARM PROFILE
    // ---------------------------------

    if (saveFarmButton) {

        saveFarmButton.addEventListener("click", async function () {

            const payload = {
                farm_name: farmName?.value.trim() || "",
                farm_location: farmLocation?.value.trim() || "",
                farm_owner: farmOwner?.value.trim() || ""
            };

            try {
                const response = await fetch(`${SETTINGS_API}/farm`, {
                    method: "PUT",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.detail || "Unable to save farm settings.");
                }

                if (farmMessage) {
                    farmMessage.textContent = "Farm settings saved successfully!";
                    farmMessage.style.color = "#286b45";
                }

            } catch (error) {
                if (farmMessage) {
                    farmMessage.textContent = error.message;
                    farmMessage.style.color = "#c0392b";
                }
            }
        });
    }


    // ---------------------------------
    // LOAD NOTIFICATION PREFERENCES
    // ---------------------------------

    async function loadNotificationSettings() {

        try {
            const response = await fetch(`${SETTINGS_API}/notifications`);

            if (!response.ok) {
                throw new Error("Unable to load notification preferences.");
            }

            const data = await response.json();

            if (healthNotifications) {
                healthNotifications.checked = data.health_notifications;
            }

            if (milkNotifications) {
                milkNotifications.checked = data.milk_notifications;
            }

            if (deviceNotifications) {
                deviceNotifications.checked = data.device_notifications;
            }

        } catch (error) {
            if (notificationMessage) {
                notificationMessage.textContent = error.message;
                notificationMessage.style.color = "#c0392b";
            }
        }
    }


    // ---------------------------------
    // SAVE NOTIFICATION PREFERENCES
    // ---------------------------------

    if (saveNotificationButton) {

        saveNotificationButton.addEventListener("click", async function () {

            const payload = {
                health_notifications: healthNotifications?.checked ?? true,
                milk_notifications: milkNotifications?.checked ?? true,
                device_notifications: deviceNotifications?.checked ?? true
            };

            try {
                const response = await fetch(`${SETTINGS_API}/notifications`, {
                    method: "PUT",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        data.detail || "Unable to save notification preferences."
                    );
                }

                if (notificationMessage) {
                    notificationMessage.textContent =
                        "Notification preferences saved successfully!";

                    notificationMessage.style.color = "#286b45";
                }

            } catch (error) {
                if (notificationMessage) {
                    notificationMessage.textContent = error.message;
                    notificationMessage.style.color = "#c0392b";
                }
            }
        });
    }


    // Load saved settings when the page opens
    loadFarmSettings();
    loadNotificationSettings();

});



// =====================================
// REPORTS - BACKEND INTEGRATION
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const REPORTS_API = "http://127.0.0.1:8000/reports";

    const generateButton = document.getElementById("generateReportButton");
    const reportType = document.getElementById("reportType");
    const startDate = document.getElementById("reportStartDate");
    const endDate = document.getElementById("reportEndDate");
    const message = document.getElementById("reportMessage");
    const totalElement = document.getElementById("reportTotalCows");


    // ---------------------------------
    // LOAD REPORT SUMMARY
    // ---------------------------------

    async function loadReportSummary() {
        try {
            const response = await fetch(`${REPORTS_API}/summary`);

            if (!response.ok) {
                throw new Error("Unable to load report summary.");
            }

            const data = await response.json();

            if (totalElement) {
                totalElement.textContent = data.total_cows;
            }

        } catch (error) {
            console.error("Report summary error:", error);
        }
    }


    // ---------------------------------
    // GENERATE REPORT
    // ---------------------------------

    if (generateButton) {

        generateButton.addEventListener("click", async function () {

            const type = reportType.value;

            const endpoints = {
                cattle: "cattle",
                milk: "milk",
                health: "health"
            };

            if (!endpoints[type]) {
                message.textContent =
                    "AI identification reports will be available after AI integration.";
                message.style.color = "#c0392b";
                return;
            }

            if (
                startDate.value &&
                endDate.value &&
                startDate.value > endDate.value
            ) {
                message.textContent =
                    "Start date cannot be after end date.";
                message.style.color = "#c0392b";
                return;
            }

            generateButton.disabled = true;
            generateButton.textContent = "Generating...";

            try {

                const params = new URLSearchParams();

                if (type !== "cattle") {
                    if (startDate.value) {
                        params.append("start_date", startDate.value);
                    }

                    if (endDate.value) {
                        params.append("end_date", endDate.value);
                    }
                } else if (startDate.value || endDate.value) {
                    message.textContent =
                        "Cattle registration date filtering is not currently available in this report API.";
                    message.style.color = "#c0392b";
                    return;
                }

                const query = params.toString();

                const url = `${REPORTS_API}/${endpoints[type]}` +
                    (query ? `?${query}` : "");

                const response = await fetch(url);

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(
                        data.detail || "Report generation failed."
                    );
                }

                const records = Array.isArray(data)
                    ? data
                    : data.records;

                if (!Array.isArray(records) || records.length === 0) {
                    message.textContent =
                        "No records found for the selected report.";
                    message.style.color = "#c0392b";
                    return;
                }

                // Determine CSV columns from returned records
                const columns = Object.keys(records[0]);

                function escapeCSV(value) {
                    let text = String(value ?? "");

                    if (/^[=+\-@\t\r]/.test(text)) {
                        text = "'" + text;
                    }

                    return `"${text.replace(/"/g, '""')}"`;
                }

                const csvContent = [
                    columns.map(escapeCSV).join(","),
                    ...records.map(record =>
                        columns.map(column =>
                            escapeCSV(record[column])
                        ).join(",")
                    )
                ].join("\r\n");

                const blob = new Blob(
                    ["\uFEFF" + csvContent],
                    { type: "text/csv;charset=utf-8;" }
                );

                const downloadUrl = URL.createObjectURL(blob);
                const link = document.createElement("a");

                link.href = downloadUrl;
                link.download = `navdhara_${type}_report.csv`;

                document.body.appendChild(link);
                link.click();
                link.remove();

                setTimeout(() => {
                    URL.revokeObjectURL(downloadUrl);
                }, 1000);

                message.textContent =
                    `${type.charAt(0).toUpperCase() + type.slice(1)} report generated successfully! ${records.length} records exported.`;

                message.style.color = "#286b45";

            } catch (error) {

                message.textContent = error.message;
                message.style.color = "#c0392b";

                console.error("Report generation error:", error);

            } finally {

                generateButton.disabled = false;
                generateButton.textContent = "Generate Report";

            }

        });
    }

    loadReportSummary();

});
// =====================================
// FARM RECORDS - BACKEND INTEGRATION
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const API = "http://127.0.0.1:8000";

    // Elements
    const healthTab = document.getElementById("healthTabButton");
    const milkTab = document.getElementById("milkTabButton");

    const healthPanel = document.getElementById("healthRecordsPanel");
    const milkPanel = document.getElementById("milkRecordsPanel");

    const healthCow = document.getElementById("healthCowTag");
    const milkCow = document.getElementById("milkCowTag");
    const vetCaseCow = document.getElementById("vetCaseCow");

    const healthForm = document.getElementById("healthRecordForm");
    const milkForm = document.getElementById("milkRecordForm");

    const healthMessage = document.getElementById("healthFormMessage");
    const milkMessage = document.getElementById("milkFormMessage");

    const healthList = document.getElementById("healthRecordList");
    const milkList = document.getElementById("milkRecordList");

    const morning = document.getElementById("morningLitres");
    const afternoon = document.getElementById("afternoonLitres");
    const evening = document.getElementById("eveningLitres");
    const totalPreview = document.getElementById("milkTotalPreview");


    // ---------------------------------
    // TAB SWITCHING
    // ---------------------------------

    
// ---------------------------------
// FARM RECORDS TAB SWITCHING
// ---------------------------------

if (healthTab && milkTab && healthPanel && milkPanel) {

    function switchRecordsTab(selectedTab) {

        const showHealth = selectedTab === "health";

        healthPanel.hidden = !showHealth;
        milkPanel.hidden = showHealth;

        healthTab.classList.toggle("is-active", showHealth);
        milkTab.classList.toggle("is-active", !showHealth);

        healthTab.setAttribute(
            "aria-selected",
            String(showHealth)
        );

        milkTab.setAttribute(
            "aria-selected",
            String(!showHealth)
        );
    }

    healthTab.addEventListener("click", function () {
        switchRecordsTab("health");
    });

    milkTab.addEventListener("click", function () {
        switchRecordsTab("milk");
    });

    // Default selected tab
    switchRecordsTab("health");
}


    // ---------------------------------
    // LOAD REGISTERED COWS
    // ---------------------------------

    async function loadFarmCows() {

        try {
            const response = await fetch(`${API}/cows/`);

            if (!response.ok) {
                throw new Error("Unable to load registered cows.");
            }

            const cows = await response.json();

            [healthCow, milkCow, vetCaseCow].forEach(select => {

                if (!select) return;

                select.innerHTML =
                    '<option value="">Select a cow</option>';

                cows.forEach(cow => {

                    const option = document.createElement("option");

                    option.value = cow.cow_tag;
                    option.textContent =
                        `${cow.cow_tag} - ${cow.name}`;

                    select.appendChild(option);
                });
            });

        } catch (error) {

            console.error("Cow loading error:", error);

            [healthCow, milkCow, vetCaseCow].forEach(select => {
                if (select) {
                    select.innerHTML =
                        '<option value="">Unable to load cows</option>';
                }
            });
        }
    }


    // ---------------------------------
    // SAFE HTML DISPLAY
    // ---------------------------------

    function escapeHTML(value) {

        return String(value ?? "").replace(/[&<>"']/g, character => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[character]);
    }


    // ---------------------------------
    // LOAD HEALTH HISTORY
    // ---------------------------------

    async function loadHealthHistory() {

        if (!healthCow || !healthList || !healthCow.value) {
            if (healthList) {
                healthList.textContent = "Select a cow to view health history.";
            }
            return;
        }

        try {

            const response = await fetch(
                `${API}/health/cow/${encodeURIComponent(healthCow.value)}`
            );

            if (!response.ok) {
                throw new Error("Unable to load health history.");
            }

            const records = await response.json();

            if (records.length === 0) {
                healthList.textContent = "No health records found.";
                return;
            }

            healthList.innerHTML = records.map(record => `
                <div class="record-card">
    <h4>${escapeHTML(record.title)}</h4>
    <p><strong>Type:</strong> ${escapeHTML(record.record_type)}</p>
    <p><strong>Date:</strong> ${escapeHTML(record.record_date)}</p>
    <p><strong>Description:</strong> ${escapeHTML(record.description)}</p>
    <p><strong>Veterinarian:</strong> ${escapeHTML(record.veterinarian)}</p>
    <p><strong>Medication:</strong> ${escapeHTML(record.medication)}</p>
    <p><strong>Next Due:</strong> ${escapeHTML(record.next_due_date)}</p>

    <button type="button" class="edit-record-button"
            data-type="health" data-id="${record.id}">
        Edit
    </button>

    <button type="button" class="delete-record-button"
            data-type="health" data-id="${record.id}">
        Delete
    </button>
</div>
            `).join("");

        } catch (error) {
            healthList.textContent = error.message;
        }
    }


    // ---------------------------------
    // LOAD MILK HISTORY
    // ---------------------------------

    async function loadMilkHistory() {

        if (!milkCow || !milkList || !milkCow.value) {
            if (milkList) {
                milkList.textContent = "Select a cow to view milk history.";
            }
            return;
        }

        try {

            const response = await fetch(
                `${API}/milk/cow/${encodeURIComponent(milkCow.value)}`
            );

            if (!response.ok) {
                throw new Error("Unable to load milk history.");
            }

            const records = await response.json();

            if (records.length === 0) {
                milkList.textContent = "No milk records found.";
                return;
            }

            milkList.innerHTML = records.map(record => `
                <div class="record-card">
    <h4>${escapeHTML(record.production_date)}</h4>
    <p>Morning: ${escapeHTML(record.morning_litres)} L</p>
    <p>Afternoon: ${escapeHTML(record.afternoon_litres)} L</p>
    <p>Evening: ${escapeHTML(record.evening_litres)} L</p>
    <p><strong>Total: ${escapeHTML(record.total_litres)} L</strong></p>
    <p>Notes: ${escapeHTML(record.notes)}</p>

    <button type="button" class="edit-record-button"
            data-type="milk" data-id="${record.id}">
        Edit
    </button>

    <button type="button" class="delete-record-button"
            data-type="milk" data-id="${record.id}">
        Delete
    </button>
</div>
            `).join("");

        } catch (error) {
            milkList.textContent = error.message;
        }
    }


    // ---------------------------------
    // COW SELECTION EVENTS
    // ---------------------------------

    if (healthCow) {
        healthCow.addEventListener("change", loadHealthHistory);
    }

    if (milkCow) {
        milkCow.addEventListener("change", loadMilkHistory);
    }


    // ---------------------------------
    // SAVE HEALTH RECORD
    // ---------------------------------

    if (healthForm) {

        healthForm.addEventListener("submit", async function (event) {

            event.preventDefault();

            const payload = {
                cow_tag: healthCow.value,
                record_type: document.getElementById("healthRecordType").value,
                title: document.getElementById("healthTitle").value.trim(),
                description: document.getElementById("healthDescription").value.trim(),
                record_date: document.getElementById("healthRecordDate").value,
                veterinarian: document.getElementById("healthVeterinarian").value.trim(),
                medication: document.getElementById("healthMedication").value.trim(),
                next_due_date: document.getElementById("healthNextDueDate").value || null
            };

            try {

                const response = await fetch(`${API}/health/`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.detail || "Health record could not be saved.");
                }

                healthMessage.textContent =
                    "Health record saved successfully!";

                healthMessage.style.color = "#286b45";

                healthForm.reset();

                await loadHealthHistory();

            } catch (error) {

                healthMessage.textContent = error.message;
                healthMessage.style.color = "#c0392b";
            }
        });
    }


    const vetCaseForm = document.getElementById("vetCaseForm");
    if (vetCaseForm) {
        vetCaseForm.addEventListener("submit", async event => {
            event.preventDefault();
            const message = document.getElementById("vetCaseMessage");
            const button = vetCaseForm.querySelector("button[type=submit]");
            const temperature = document.getElementById("vetCaseTemperature").value;
            const payload = {
                cow_tag: vetCaseCow.value,
                severity: document.getElementById("vetCaseSeverity").value,
                symptoms: document.getElementById("vetCaseSymptoms").value.trim(),
                observed_since: document.getElementById("vetCaseSince").value.trim() || null,
                appetite_change: document.getElementById("vetCaseAppetite").value.trim() || null,
                milk_production_change: document.getElementById("vetCaseMilk").value.trim() || null,
                measured_temperature_c: temperature === "" ? null : Number(temperature),
                additional_notes: document.getElementById("vetCaseNotes").value.trim() || null
            };
            button.disabled = true;
            message.textContent = "Sending concern to veterinarian…";
            try {
                await apiRequest("/veterinary/cases", {
                    method: "POST", body: JSON.stringify(payload)
                });
                message.textContent = "Health concern sent to the farm's veterinary team.";
                vetCaseForm.reset();
                await loadFarmVetCases();
            } catch (error) {
                message.textContent = error.message;
            } finally {
                button.disabled = false;
            }
        });
    }

    async function loadFarmVetCases() {
        const box = document.getElementById("vetCaseList");
        if (!box) return;
        try {
            const result = await apiRequest("/veterinary/cases");
            if (!result.items.length) { box.innerHTML = "<p>No concerns reported yet.</p>"; return; }
            const cards = [];
            for (const item of result.items) {
                const history = await apiRequest("/veterinary/cases/" + item.id + "/consultations");
                cards.push('<article class="record-card"><h4>' + escapeHTML(item.cow_name) + ' · ' + escapeHTML(item.cow_tag) + '</h4><p><strong>' + escapeHTML(item.severity.toUpperCase()) + '</strong> · ' + escapeHTML(item.status) + '</p><p>' + escapeHTML(item.symptoms) + '</p>' +
                    history.items.map(note => '<div class="vet-prescription"><strong>Veterinarian:</strong> ' + escapeHTML(note.veterinarian_name) + '<p><strong>Assessment:</strong> ' + escapeHTML(note.assessment) + '</p><p><strong>Advice:</strong> ' + escapeHTML(note.advice) + '</p>' +
                    (note.prescription ? '<p><strong>Prescription (' + escapeHTML(note.prescription_status) + '):</strong> ' + escapeHTML(note.prescription) + ' · ' + escapeHTML(note.dosage || "") + '</p>' : '') +
                    (note.withdrawal_period_milk ? '<p><strong>Milk withdrawal:</strong> ' + escapeHTML(note.withdrawal_period_milk) + '</p>' : '') +
                    (note.follow_up_date ? '<p><strong>Follow-up:</strong> ' + escapeHTML(note.follow_up_date) + '</p>' : '') + '</div>').join("") +
                    '</article>');
            }
            box.innerHTML = cards.join("");
        } catch (error) { box.textContent = error.message; }
    }
    loadFarmVetCases();

    // ---------------------------------
    // MILK TOTAL PREVIEW
    // ---------------------------------

    function updateMilkTotal() {

        const total =
            Number(morning.value || 0) +
            Number(afternoon.value || 0) +
            Number(evening.value || 0);

        if (totalPreview) {
            totalPreview.textContent = `${total.toFixed(2)} Litres`;
        }
    }

    [morning, afternoon, evening].forEach(field => {
        if (field) {
            field.addEventListener("input", updateMilkTotal);
        }
    });


    // ---------------------------------
    // SAVE MILK RECORD
    // ---------------------------------

    if (milkForm) {

        milkForm.addEventListener("submit", async function (event) {

            event.preventDefault();

            const payload = {
                cow_tag: milkCow.value,
                production_date: document.getElementById("milkProductionDate").value,
                morning_litres: Number(morning.value),
                afternoon_litres: Number(afternoon.value),
                evening_litres: Number(evening.value),
                notes: document.getElementById("milkNotes").value.trim()
            };

            try {

                const response = await fetch(`${API}/milk/`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                });

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.detail || "Milk record could not be saved.");
                }

                milkMessage.textContent =
                    `Milk record saved! Total: ${data.total_litres} litres.`;

                milkMessage.style.color = "#286b45";

                milkForm.reset();

                updateMilkTotal();

                await loadMilkHistory();

            } catch (error) {

                milkMessage.textContent = error.message;
                milkMessage.style.color = "#c0392b";
            }
        });
    }


    // ---------------------------------
    // INITIALISE FARM RECORDS
    // ---------------------------------

    loadFarmCows();

    if (healthList) {
        healthList.textContent = "Select a cow to view health history.";
    }

    if (milkList) {
        milkList.textContent = "Select a cow to view milk history.";
    }

    updateMilkTotal();

});


// =====================================
// FARM RECORDS - EDIT AND DELETE
// =====================================

document.addEventListener("DOMContentLoaded", function () {

    const API = "http://127.0.0.1:8000";

    document.addEventListener("click", async function (event) {

        const editButton = event.target.closest(".edit-record-button");
        const deleteButton = event.target.closest(".delete-record-button");

        if (!editButton && !deleteButton) return;

        const button = editButton || deleteButton;
        const type = button.dataset.type;
        const id = button.dataset.id;

        const endpoint = type === "health" ? "health" : "milk";
        const isHealth = type === "health";

        try {

            if (deleteButton) {

                if (!confirm("Are you sure you want to delete this record?")) {
                    return;
                }

                const response = await fetch(
                    `${API}/${endpoint}/${id}`,
                    { method: "DELETE" }
                );

                const data = await response.json();

                if (!response.ok) {
                    throw new Error(data.detail || "Delete failed.");
                }

                alert("Record deleted successfully!");

                if (isHealth) {
                    document.getElementById("healthCowTag")
                        ?.dispatchEvent(new Event("change"));
                } else {
                    document.getElementById("milkCowTag")
                        ?.dispatchEvent(new Event("change"));
                }

                return;
            }

            const recordResponse = await fetch(
                `${API}/${endpoint}/${id}`
            );

            const record = await recordResponse.json();

            if (!recordResponse.ok) {
                throw new Error(record.detail || "Unable to retrieve record.");
            }

            let payload;

            if (isHealth) {

                const title = prompt("Enter title:", record.title);
                if (title === null) return;

                const description = prompt(
                    "Enter description:",
                    record.description || ""
                );
                if (description === null) return;

                payload = { title, description };

            } else {

                const morning = prompt(
                    "Morning litres:",
                    record.morning_litres
                );
                if (morning === null) return;

                const afternoon = prompt(
                    "Afternoon litres:",
                    record.afternoon_litres
                );
                if (afternoon === null) return;

                const evening = prompt(
                    "Evening litres:",
                    record.evening_litres
                );
                if (evening === null) return;

                payload = {
                    morning_litres: Number(morning),
                    afternoon_litres: Number(afternoon),
                    evening_litres: Number(evening)
                };

                if (
                    ![payload.morning_litres,
                      payload.afternoon_litres,
                      payload.evening_litres].every(
                        value => Number.isFinite(value) && value >= 0
                    )
                ) {
                    throw new Error("Enter valid non-negative milk quantities.");
                }
            }

            const response = await fetch(
                `${API}/${endpoint}/${id}`,
                {
                    method: "PUT",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Update failed.");
            }

            alert("Record updated successfully!");

            if (isHealth) {
                document.getElementById("healthCowTag")
                    ?.dispatchEvent(new Event("change"));
            } else {
                document.getElementById("milkCowTag")
                    ?.dispatchEvent(new Event("change"));
            }

        } catch (error) {
            alert(error.message);
            console.error("Record operation error:", error);
        }

    });

});

// ==========================================
// NAVDHARA SHARED WEBCAM CAPTURE
// ==========================================

document.addEventListener("DOMContentLoaded", function () {

    const modal = document.getElementById("webcamModal");
    const video = document.getElementById("webcamVideo");
    const preview = document.getElementById("webcamPreview");
    const canvas = document.getElementById("webcamCanvas");
    const message = document.getElementById("webcamMessage");
    const deviceSelect = document.getElementById("webcamDeviceSelect");

    const captureButton = document.getElementById("captureWebcamPhoto");
    const retakeButton = document.getElementById("retakeWebcamPhoto");
    const useButton = document.getElementById("useWebcamPhoto");
    const closeButton = document.getElementById("closeWebcam");

    const aiCameraButton = document.getElementById("openAICamera");
    const cowCameraButton = document.getElementById("openCowCamera");
    const registrationCowCameraButton =
    document.getElementById("openRegistrationCowCamera");

    if (
        !modal || !video || !preview || !canvas ||
        !captureButton || !retakeButton ||
        !useButton || !closeButton
    ) {
        console.error("Webcam elements are missing.");
        return;
    }

    let cameraStream = null;
    let capturedFile = null;
    let targetInput = null;

    async function stopCamera() {
        if (cameraStream) {
            cameraStream.getTracks().forEach(track => track.stop());
            cameraStream = null;
        }

        video.srcObject = null;
    }

    async function refreshCameraDevices() {
        if (!navigator.mediaDevices?.enumerateDevices || !deviceSelect) return;
        try {
            const devices = (await navigator.mediaDevices.enumerateDevices())
                .filter(device => device.kind === "videoinput");
            deviceSelect.innerHTML = "";
            if (!devices.length) {
                deviceSelect.add(new Option("No camera detected", ""));
                return;
            }
            devices.forEach((device, index) => {
                deviceSelect.add(new Option(device.label || `Camera ${index + 1}`, device.deviceId));
            });
            message.textContent = "Select your phone webcam (DroidCam, Camo or phone camera), then capture.";
        } catch (error) {
            console.warn("Could not list cameras:", error);
        }
    }

    if (deviceSelect) deviceSelect.addEventListener("change", async () => {
        if (targetInput) await openCamera(targetInput);
    });

    async function openCamera(input) {
        targetInput = input;
        capturedFile = null;

        if (!targetInput) return;

        if (!navigator.mediaDevices?.getUserMedia) {
            alert("Camera access requires HTTPS or localhost and a supported browser.");
            return;
        }

        try {
            await stopCamera();

            modal.hidden = false;
            modal.style.display = "flex";

            video.hidden = false;
            preview.hidden = true;

            captureButton.hidden = false;
            retakeButton.hidden = true;
            useButton.hidden = true;

            message.textContent = "Requesting camera access...";

            const selectedDeviceId = deviceSelect?.value;
            const videoConstraints = selectedDeviceId
                ? { deviceId: { exact: selectedDeviceId } }
                : { facingMode: "environment" };
            cameraStream = await navigator.mediaDevices.getUserMedia({
                video: videoConstraints,
                audio: false
            });
            await refreshCameraDevices();
            const activeTrack = cameraStream.getVideoTracks()[0];
            const activeSettings = activeTrack?.getSettings?.();
            if (activeSettings?.deviceId && deviceSelect) deviceSelect.value = activeSettings.deviceId;

            video.srcObject = cameraStream;
            await video.play();

            message.textContent =
                "Position the cow's muzzle clearly inside the frame.";

        } catch (error) {
            console.error("Webcam error:", error);

            await stopCamera();

            modal.hidden = true;
            modal.style.display = "none";

            alert(
                "Unable to access the camera. Please allow camera permission and try again."
            );
        }
    }

    captureButton.addEventListener("click", function () {

        if (!cameraStream || !video.videoWidth) {
            message.textContent = "Camera is not ready yet.";
            return;
        }

        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;

        const context = canvas.getContext("2d");

        context.drawImage(
            video,
            0,
            0,
            canvas.width,
            canvas.height
        );

        canvas.toBlob(function (blob) {

            if (!blob) {
                message.textContent = "Unable to capture photograph.";
                return;
            }

            capturedFile = new File(
                [blob],
                `navdhara_capture_${Date.now()}.jpg`,
                { type: "image/jpeg" }
            );

            preview.src = URL.createObjectURL(capturedFile);

            video.hidden = true;
            preview.hidden = false;

            captureButton.hidden = true;
            retakeButton.hidden = false;
            useButton.hidden = false;

            message.textContent = "Photo captured successfully!";

        }, "image/jpeg", 0.92);
    });

    retakeButton.addEventListener("click", function () {

        capturedFile = null;

        preview.removeAttribute("src");
        preview.hidden = true;

        video.hidden = false;

        captureButton.hidden = false;
        retakeButton.hidden = true;
        useButton.hidden = true;

        message.textContent = "Take another photograph.";
    });

    useButton.addEventListener("click", async function () {

        if (!capturedFile || !targetInput) return;

        const transfer = new DataTransfer();
        transfer.items.add(capturedFile);

        targetInput.files = transfer.files;

        targetInput.dispatchEvent(
            new Event("change", { bubbles: true })
        );

        await closeCamera();
    });

    async function closeCamera() {
        await stopCamera();

        modal.hidden = true;
        modal.style.display = "none";

        preview.removeAttribute("src");

        capturedFile = null;
        targetInput = null;
    }

    closeButton.addEventListener("click", closeCamera);

    if (aiCameraButton) {
        aiCameraButton.addEventListener("click", function () {
            openCamera(
                document.getElementById("identificationImage")
            );
        });
    }

    if (cowCameraButton) {
        cowCameraButton.addEventListener("click", function () {

            if (!activeProfileCowTag) {
                alert("Open a cow profile first.");
                return;
            }

            openCamera(
                document.getElementById("cowPhotoInput")
            );
        });
    }

    if (registrationCowCameraButton) {
    registrationCowCameraButton.addEventListener("click", function () {
        openCamera(
            document.getElementById("registrationCowPhoto")
        );
    });
}

    modal.addEventListener("click", function (event) {
        if (event.target === modal) {
            closeCamera();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && !modal.hidden) {
            closeCamera();
        }
    });

});

/* =========================================
   NAVDHARA SIDEBAR INTERACTION
========================================= */

document.addEventListener("DOMContentLoaded", () => {
    const sidebar = document.getElementById("mainSidebar");
    const toggle = document.getElementById("sidebarToggle");

    if (!sidebar || !toggle) return;

    const isMobile = () => window.matchMedia("(max-width: 768px)").matches;

    function setSidebar(open) {
        sidebar.classList.toggle("is-expanded", open);
        toggle.setAttribute("aria-expanded", String(open));
        toggle.setAttribute(
            "aria-label",
            open ? "Collapse sidebar" : "Expand sidebar"
        );
    }

    toggle.addEventListener("click", (event) => {
        event.stopPropagation();
        setSidebar(!sidebar.classList.contains("is-expanded"));
    });

    // Touch devices: close after selecting a navigation item.
    sidebar.querySelectorAll(".nav-link").forEach(link => {
        link.addEventListener("click", () => {
            if (isMobile()) {
                setSidebar(false);
            }
        });
    });

    // Close when tapping outside on mobile.
    document.addEventListener("click", (event) => {
        if (
            isMobile() &&
            sidebar.classList.contains("is-expanded") &&
            !sidebar.contains(event.target)
        ) {
            setSidebar(false);
        }
    });

    // Escape key closes expanded sidebar.
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            setSidebar(false);
        }
    });
});

// ==========================================
// COMPLETE COW PROFILE + AI MATCH SHORTCUTS
// ==========================================

let activeProfileMatchSimilarity = null;

function initializeCowProfileQuickLinks() {
    document.addEventListener("click", event => {
        const trigger = event.target.closest("[data-open-cow-profile]");
        if (!trigger) return;
        event.preventDefault();
        const rawSimilarity = trigger.dataset.matchSimilarity;
        openCowProfileFromTag(
            trigger.dataset.openCowProfile,
            rawSimilarity === undefined ? null : Number(rawSimilarity)
        );
    });
}

function openCowProfileFromTag(cowTag, similarity = null) {
    const cow = cows.find(item => item.cow_tag === cowTag);
    const modal = document.getElementById("cowProfileModal");
    if (!modal || !cowTag) return;

    activeProfileCowTag = cowTag;
    activeProfileMatchSimilarity = Number.isFinite(similarity) ? similarity : null;

    document.getElementById("profileCowName").textContent = cow?.name || "Cow Profile";
    document.getElementById("profileCowTag").textContent = cowTag;
    document.getElementById("profileId").textContent = cowTag;
    document.getElementById("profileBreed").textContent = cow?.breed || "Not specified";
    document.getElementById("profileAge").textContent =
        cow?.age == null ? "Not specified" : cow.age + " years";
    document.getElementById("profileGender").textContent = cow?.gender || "Not specified";

    modal.hidden = false;
    displayCowPhoto(cowTag);
    loadCowProfileOverview(cowTag);
}

function renderCowProfileMetric(label, value) {
    return '<div class="cow-overview-metric"><small>' + escapeHTML(label) +
        '</small><strong>' + escapeHTML(value ?? "—") + '</strong></div>';
}

async function loadCowProfileOverview(cowTag) {
    const container = document.getElementById("cowProfileOverview");
    if (!container) return;
    container.innerHTML = '<p class="sensor-history-empty">Loading cow records and linked sensor history…</p>';

    try {
        const data = await apiRequest("/cows/" + encodeURIComponent(cowTag) + "/overview");
        const cow = data.cow || {};
        const milk = data.milk_records || [];
        const health = data.health_records || [];
        const sessions = data.milking_sessions || [];
        const environment = data.environment || {};
        const latestEnvironment = environment.latest || {};
        const dairyEvents = data.dairy_sensor_events || [];
        const latestMilk = milk[0] || null;
        const heatStress = data.heat_stress || { status: "NO_DATA", label: "Waiting for environmental data" };
        const muzzlePhotoCount = data.muzzle_photo_count || 1;

        document.getElementById("profileCowName").textContent = cow.name || "Unnamed Cow";
        document.getElementById("profileCowTag").textContent = cow.cow_tag || cowTag;
        document.getElementById("profileId").textContent = cow.cow_tag || cowTag;
        document.getElementById("profileBreed").textContent = cow.breed || "Not specified";
        document.getElementById("profileAge").textContent =
            cow.age == null ? "Not specified" : cow.age + " years";
        document.getElementById("profileGender").textContent = cow.gender || "Not specified";

        const milkRows = milk.length ? milk.map(row =>
            '<tr><td>' + escapeHTML(row.production_date) + '</td><td>' +
            sensorReadingValue(row.morning_litres) + ' L</td><td>' +
            sensorReadingValue(row.afternoon_litres) + ' L</td><td>' +
            sensorReadingValue(row.evening_litres) + ' L</td><td><strong>' +
            sensorReadingValue(row.total_litres) + ' L</strong></td></tr>'
        ).join("") : '<tr><td colspan="5">No milk production records saved.</td></tr>';

        const healthMarkup = health.length ? health.map(row =>
            '<article class="cow-overview-record"><div><strong>' +
            escapeHTML(row.title || row.record_type || "Health record") +
            '</strong><small>' + escapeHTML(row.record_date || "Date not recorded") +
            ' · ' + escapeHTML(row.record_type || "General") + '</small></div><p>' +
            escapeHTML(row.description || "No description recorded.") +
            '</p><small>Veterinarian: ' + escapeHTML(row.veterinarian || "Not recorded") +
            ' · Medication: ' + escapeHTML(row.medication || "Not recorded") +
            ' · Next due: ' + escapeHTML(row.next_due_date || "Not scheduled") +
            '</small></article>'
        ).join("") : '<p class="sensor-history-empty">No health records saved for this cow.</p>';

        const sessionMarkup = sessions.length ? sessions.map(row =>
            '<article class="cow-overview-record"><div><strong>' +
            escapeHTML(String(row.milking_period || "").toUpperCase()) +
            ' · ' + sensorReadingValue(row.milk_weight_kg, 2) + ' kg</strong><small>' +
            escapeHTML(formatSensorTime(row.recorded_at)) + ' · ' +
            escapeHTML(row.device_id || "ESP32 #2") + '</small></div><div class="cow-overview-metrics">' +
            renderCowProfileMetric("Milk pH", row.milk_ph == null ? "Not recorded" : sensorReadingValue(row.milk_ph, 2)) +
            renderCowProfileMetric("Turbidity", row.turbidity_ntu == null ? "Not recorded" : sensorReadingValue(row.turbidity_ntu) + " NTU") +
            renderCowProfileMetric("pH calibration", row.ph_calibration_status) +
            renderCowProfileMetric("Turbidity calibration", row.turbidity_calibration_status) +
            renderCowProfileMetric("Load-cell calibration", row.load_cell_calibration_status) +
            '</div>' + (row.notes ? '<p>' + escapeHTML(row.notes) + '</p>' : '') +
            '</article>'
        ).join("") : '<p class="sensor-history-empty">No milking sessions are linked to this cow yet. Choose this cow in the Milking Station form when recording a session.</p>';

        const dairyTelemetryMarkup = dairyEvents.length ? dairyEvents.slice(0, 20).map(event => {
            const fields = Object.entries(event).filter(([key, value]) =>
                !["device_id", "received_at", "event_id", "data_source", "cow_tag", "session_id"].includes(key) &&
                value !== null && value !== undefined &&
                ["string", "number", "boolean"].includes(typeof value)
            );
            return '<article class="cow-overview-record"><div><strong>ESP32 #2 live telemetry</strong><small>' +
                escapeHTML(formatSensorTime(event.received_at)) + '</small></div><div class="cow-overview-metrics">' +
                fields.map(([key, value]) => renderCowProfileMetric(
                    key.replaceAll("_", " "),
                    typeof value === "number" ? sensorReadingValue(value, 3) : String(value)
                )).join("") + '</div></article>';
        }).join("") : '<p class="sensor-history-empty">No raw ESP32 #2 telemetry explicitly linked to this cow yet. The milking-session records above remain available separately.</p>';

        const envMarkup = latestEnvironment && Object.keys(latestEnvironment).length ? (
            '<div class="cow-overview-metrics">' +
            renderCowProfileMetric("Temperature", latestEnvironment.temperature_c == null ? "—" : sensorReadingValue(latestEnvironment.temperature_c, 2) + " °C") +
            renderCowProfileMetric("Humidity", latestEnvironment.humidity_percent == null ? "—" : sensorReadingValue(latestEnvironment.humidity_percent, 1) + " %") +
            renderCowProfileMetric("MQ135 resistance", latestEnvironment.mq135_corrected_resistance_ohms == null ? "—" : sensorReadingValue(latestEnvironment.mq135_corrected_resistance_ohms, 0) + " Ω") +
            renderCowProfileMetric("Device", latestEnvironment.device_id || "ESP32 #1") +
            renderCowProfileMetric("Updated", formatSensorTime(latestEnvironment.received_at)) +
            '</div>'
        ) : '<p class="sensor-history-empty">Waiting for ESP32 #1 environmental telemetry.</p>';

        const envHistoryMarkup = (environment.history || []).slice(-12).reverse().map(row =>
            '<tr><td>' + escapeHTML(formatSensorTime(row.received_at)) + '</td><td>' +
            sensorReadingValue(row.temperature_c, 2) + ' °C</td><td>' +
            sensorReadingValue(row.humidity_percent, 1) + ' %</td><td>' +
            (row.mq135_corrected_resistance_ohms == null ? "—" : sensorReadingValue(row.mq135_corrected_resistance_ohms, 0) + ' Ω') +
            '</td></tr>'
        ).join("");

        const matchMarkup = activeProfileMatchSimilarity !== null && activeProfileCowTag === cowTag
            ? '<span class="cow-match-score">AI candidate · ' +
              (activeProfileMatchSimilarity * 100).toFixed(2) + '% similarity</span>'
            : '';

        const heatStressMarkup = '<section class="cow-overview-section"><h3>Environmental Stress Level</h3>' +
            '<div class="cow-overview-metrics">' +
            renderCowProfileMetric("Heat-stress risk", heatStress.label || heatStress.status) +
            renderCowProfileMetric("THI", heatStress.thi == null ? "No data" : heatStress.thi) +
            renderCowProfileMetric("Temperature", heatStress.temperature_c == null ? "—" : heatStress.temperature_c + " °C") +
            renderCowProfileMetric("Humidity", heatStress.humidity_percent == null ? "—" : heatStress.humidity_percent + " %") +
            '</div><p class="cow-overview-notice">' + escapeHTML(heatStress.notice || "Environmental estimate only.") + '</p></section>';

        const muzzlePhotoMarkup = '<section class="cow-overview-section"><h3>Muzzle Reference Angles (' + muzzlePhotoCount + ')</h3>' +
            '<p class="cow-overview-notice">Add clear muzzle photos from different angles. Each saved angle becomes an additional AI reference. Minimum 1; no maximum.</p>' +
            '<input type="file" id="profileMuzzlePhotos" accept="image/jpeg,image/png" multiple>' +
            '<button type="button" class="primary-button" data-upload-muzzle-photos="' + escapeHTML(cowTag) + '">Add photos to AI recognition</button>' +
            '<p id="muzzlePhotoUploadMessage" class="cow-overview-notice"></p></section>';

        container.innerHTML =
            '<div class="cow-overview-heading"><div><h3>Complete Cow Record</h3><p>All saved records and sensor context for ' +
            escapeHTML(cow.name || cowTag) + '</p></div>' + matchMarkup + '</div>' +
            '<div class="cow-overview-metrics cow-overview-summary">' +
            renderCowProfileMetric("Registered", cow.registration_date || "—") +
            renderCowProfileMetric("Milk records", data.counts?.milk_records ?? milk.length) +
            renderCowProfileMetric("Health records", data.counts?.health_records ?? health.length) +
            renderCowProfileMetric("Milking sessions", data.counts?.milking_sessions ?? sessions.length) +
            renderCowProfileMetric("Latest milk total", latestMilk ? sensorReadingValue(latestMilk.total_litres) + " L" : "No record") +
            '</div>' +
            muzzlePhotoMarkup +
            heatStressMarkup +
            '<section class="cow-overview-section"><h3>🌡️ ESP32 #1 · Farm Environment</h3>' +
            '<p class="cow-overview-notice">' + escapeHTML(environment.notice || "Shared farm environment context; not an individual cow body measurement.") + '</p>' +
            envMarkup +
            '<div class="sensor-history-wrap"><table class="sensor-history-table"><thead><tr><th>Received</th><th>Temperature</th><th>Humidity</th><th>MQ135</th></tr></thead><tbody>' +
            (envHistoryMarkup || '<tr><td colspan="4">No environmental history available.</td></tr>') +
            '</tbody></table></div></section>' +
            '<section class="cow-overview-section"><h3>🥛 Milk Production History</h3>' +
            '<div class="sensor-history-wrap"><table class="sensor-history-table"><thead><tr><th>Date</th><th>Morning</th><th>Afternoon</th><th>Evening</th><th>Total</th></tr></thead><tbody>' +
            milkRows + '</tbody></table></div></section>' +
            '<section class="cow-overview-section"><h3>⚖️ ESP32 #2 · Milking Sessions & Milk Quality</h3>' +
            '<p class="cow-overview-notice">Weight, pH and turbidity are associated through the selected cow and milking session. Calibration labels reflect saved records, not automatic proof of physical calibration.</p>' +
            sessionMarkup + '<h4>Raw live telemetry explicitly linked to this cow</h4>' +
            dairyTelemetryMarkup + '<p class="cow-overview-notice">' +
            escapeHTML(data.dairy_sensor_notice || "") + '</p></section>' +
            '<section class="cow-overview-section"><h3>🩺 Health & Veterinary History</h3>' +
            healthMarkup + '</section>';
    } catch (error) {
        console.error("Complete cow profile load failed:", error);
        container.innerHTML = '<p class="sensor-history-empty">Could not load the complete cow record: ' +
            escapeHTML(error.message || "Please try again.") + '</p>';
    }
}


// Upload extra muzzle reference angles from any cow's full profile.
document.addEventListener("click", async event => {
    const button = event.target.closest("[data-upload-muzzle-photos]");
    if (!button) return;
    const cowTag = button.dataset.uploadMuzzlePhotos;
    const input = document.getElementById("profileMuzzlePhotos");
    const message = document.getElementById("muzzlePhotoUploadMessage");
    const files = Array.from(input?.files || []);
    if (!files.length) {
        if (message) message.textContent = "Select at least one JPG or PNG photo first.";
        return;
    }
    if (files.some(file => !["image/jpeg", "image/png"].includes(file.type) ||
        file.size === 0 || file.size > 5 * 1024 * 1024)) {
        if (message) message.textContent = "Each photo must be a valid JPG or PNG smaller than 5 MB.";
        return;
    }
    const formData = new FormData();
    files.forEach(file => formData.append("photos", file));
    button.disabled = true;
    if (message) message.textContent = "Processing additional muzzle angles…";
    try {
        const result = await apiRequest(
            "/cows/" + encodeURIComponent(cowTag) + "/muzzle-photos",
            { method: "POST", body: formData }
        );
        if (message) message.textContent =
            result.photos_added + " new angle(s) saved. Total AI references: " + result.total_reference_photos + ".";
        input.value = "";
        await loadCowProfileOverview(cowTag);
    } catch (error) {
        if (message) message.textContent = "Upload failed: " + error.message;
    } finally {
        button.disabled = false;
    }
});


// ==========================================
// NAVDHARA MILK QUALITY SCREENING (UI layer)
// Uses existing live sensor history; no new calibration claims.
// ==========================================
(function initMilkQualityScreening() {
    function mountMilkScreen() {
        const heading = Array.from(document.querySelectorAll("h2"))
            .find(el => el.textContent.trim() === "Sensor Calibration Log");
        if (!heading) return false;
        const panel = heading.closest(".content-card");
        if (!panel || panel.dataset.milkScreenMounted === "1") return true;
        panel.dataset.milkScreenMounted = "1";
        panel.classList.add("milk-quality-screen-panel");
        panel.innerHTML = `
          <div class="card-heading">
            <div><h2>🥛 Milk Quality Screening</h2><p>Compare measured milk parameters with screening references. This is not a food-safety certificate.</p></div>
            <span class="sensor-live-tag">LIVE SENSOR SCREENING</span>
          </div>
          <div class="milk-screen-controls">
            <label>Milk sample type
              <select id="milkScreenType"><option value="raw">Fresh raw milk</option><option value="pasteurized">Pasteurised milk</option></select>
            </label>
            <label>Milk category
              <select id="milkScreenCategory"><option value="mixed_cow_buffalo">Mixed cow + buffalo</option><option value="cow">Cow / Gir milk</option><option value="buffalo">Buffalo milk</option></select>
            </label>
            <button type="button" class="secondary-button" id="milkScreenRefresh">↻ Refresh readings</button>
          </div>
          <div id="milkScreenReadings" class="milk-screen-grid"><p class="sensor-history-empty">Waiting for live sensor readings…</p></div>
          <div id="milkScreenOverall" class="milk-screen-result milk-screen-pending">
            <strong>Sensor-based screening will appear here</strong><span>Assessment uses the existing milk sensors and is a provisional estimate.</span>
          </div>
          <div class="milk-screen-shelf">
            <div><strong>Estimated shelf life</strong><span class="milk-screen-shelf-value">Not yet estimable</span></div>
            <p>Current sensors do not measure microbial load or continuously monitor milk storage temperature. Navdhara will not invent a shelf-life probability or number of days. Laboratory and controlled storage validation are required.</p>
          </div>
          <p class="sensor-data-note">Uses milk temperature and any available pH reading for a provisional handling-condition score. TDS and turbidity are shown as trend indicators until calibrated. DHT11 and MQ135 remain farm-environment readings.</p>
          <p id="milkScreenUpdated" class="milk-screen-updated">No readings loaded yet.</p>
        `;
        const refresh = () => refreshMilkScreen();
        document.getElementById("milkScreenRefresh")?.addEventListener("click", refresh);
        document.getElementById("milkScreenType")?.addEventListener("change", refresh);
        document.getElementById("milkScreenCategory")?.addEventListener("change", refresh);
        refresh();
        return true;
    }

    function valueText(value, digits, unit) {
        const n = Number(value);
        return value === null || value === undefined || value === "" || !Number.isFinite(n)
            ? "—" : n.toFixed(digits) + (unit ? " " + unit : "");
    }

    function metricCard(title, value, detail, status, cls) {
        return '<article class="milk-screen-metric"><small>' + title + '</small><strong>' +
            value + '</strong><span class="milk-screen-status ' + cls + '">' + status +
            '</span><p>' + detail + '</p></article>';
    }

    async function refreshMilkScreen() {
        const grid = document.getElementById("milkScreenReadings");
        if (!grid) return;
        grid.innerHTML = '<p class="sensor-history-empty">Loading latest readings…</p>';
        try {
            const result = await apiRequest("/sensors/history?limit=200");
            const rows = result.items || [];
            const deviceRows = rows.filter(row =>
                row.milk_ph != null || row.ph_raw_adc != null ||
                row.turbidity_ntu != null || row.turbidity_raw_adc != null ||
                row.tds_ppm != null || row.milk_temperature_c != null || row.ds18b20_temperature_c != null ||
                row.milk_weight_kg != null || row.weight_kg != null || row.hx711_raw != null
            );
            const latest = deviceRows.sort((a,b) =>
                (parseSensorDate(b.received_at)?.getTime() || 0) -
                (parseSensorDate(a.received_at)?.getTime() || 0)
            )[0];

            if (!latest) {
                grid.innerHTML = '<p class="sensor-history-empty">No milk-sensor readings received yet. Once the unified ESP32 sends pH, turbidity and HX711 data, they will appear here automatically.</p>';
                document.getElementById("milkScreenOverall").className = "milk-screen-result milk-screen-pending";
                document.getElementById("milkScreenOverall").innerHTML = '<strong>Awaiting milk sensor data</strong><span>No valid milk readings were found in recent telemetry.</span>';
                document.getElementById("milkScreenUpdated").textContent = "Waiting for milk sensor telemetry.";
                return;
            }

            const ph = latest.milk_ph == null ? null : Number(latest.milk_ph);
            const turb = latest.turbidity_ntu ?? latest.turbidity_raw_adc ?? latest.turbidity_raw ?? null;
            const turbVoltage = Number(latest.turbidity_voltage_v ?? latest.turbidity_voltage ?? latest.turbidity_v);
            const phVoltage = Number(latest.milk_ph_voltage_v ?? latest.ph_voltage_v ?? latest.ph_voltage);
            const turbVoltageValid = Number.isFinite(turbVoltage) && turbVoltage >= 0 && turbVoltage <= 5;
            const phVoltageValid = Number.isFinite(phVoltage) && phVoltage >= 0 && phVoltage <= 5;
            const turbExcellent = turbVoltageValid && turbVoltage >= 1.608 && turbVoltage <= 2.101;
            const turbOff = turbVoltageValid && turbVoltage >= 3.23 && turbVoltage <= 3.29;
            const phVoltageGood = phVoltageValid && phVoltage >= 1.736 && phVoltage <= 1.862;
            const tds = latest.tds_ppm == null ? null : Number(latest.tds_ppm);
            const milkTempValue = latest.milk_temperature_c ?? latest.ds18b20_temperature_c ?? null;
            const milkTemp = milkTempValue == null ? null : Number(milkTempValue);
            const weight = latest.milk_weight_kg != null ? Number(latest.milk_weight_kg) :
                latest.weight_kg != null ? Number(latest.weight_kg) : null;
            const phValid = Number.isFinite(ph) && ph >= 0 && ph <= 14;
            const phInRange = phValid && ph >= 6.6 && ph <= 6.8;
            const turbValid = Number.isFinite(Number(turb)) && Number(turb) >= 0;
            const tdsValid = Number.isFinite(tds) && tds >= 0;
            const tempValid = Number.isFinite(milkTemp) && milkTemp >= -5 && milkTemp <= 60;
            const phStatus = !phValid ? (phVoltageGood ? "Voltage band matched; pH value unavailable" : "Not connected") : phInRange ? "Within configured pH range" : "Outside configured pH range";
            const phClass = !phValid ? "neutral" : phInRange ? "good" : "warn";
            const turbStatus = turbOff ? "SENSOR OFF / INVALID VOLTAGE" : turbExcellent ? "EXCELLENT · configured voltage band" : turbVoltageValid ? "Outside configured excellent band" : turbValid ? "Voltage unavailable; trend only" : "Not measured";
            const tdsStatus = tdsValid ? "Trend reading; not a purity measurement" : "Not measured";
            const tempStatus = !tempValid ? "Not measured" : milkTemp <= 4 ? "Chilled range" : milkTemp <= 10 ? "Cooling recommended" : "Cooling required";
            const weightStatus = Number.isFinite(weight) && weight >= 0 ? "Quantity only" : "Not measured";
            const voltageMatches = (turbExcellent ? 1 : 0) + (phVoltageGood ? 1 : 0);
            const score = Math.max(0, 100 - (tempValid && milkTemp > 4 ? (milkTemp <= 10 ? 15 : 35) : 0) - (phValid && !phInRange ? 25 : 0) - (turbVoltageValid && !turbExcellent && !turbOff ? 15 : 0));
            const resultLabel = turbOff ? "Turbidity sensor offline · partial screening" : score >= 85 ? "Favourable sensor indications" : score >= 65 ? "Attention recommended" : "High attention required";

            grid.innerHTML =
                metricCard("MILK TEMPERATURE", valueText(milkTemp,2,"°C"), "Chilled storage target: <=4°C", tempStatus, !tempValid ? "neutral" : milkTemp <= 4 ? "good" : "warn") +
                metricCard("MILK pH", valueText(ph,2," pH"), "Good pH: 6.60–6.80 | Sensor voltage: " + valueText(phVoltage,3," V") + " (configured band: 1.736–1.862 V)", phStatus, phClass) +
                metricCard("TDS", valueText(tds,0,"ppm"), "Dissolved-ion trend; not a direct purity test", tdsStatus, "neutral") +
                metricCard("TURBIDITY VOLTAGE", valueText(turbVoltage,3," V"), "Excellent: 1.608–2.101 V · OFF: 3.23–3.29 V", turbStatus, turbOff ? "warn" : turbExcellent ? "good" : "neutral") +
                metricCard("SAMPLE WEIGHT", valueText(weight,2,"kg"), "Quantity only; not a quality indicator", weightStatus, "neutral");

            const overall = document.getElementById("milkScreenOverall");
            const overallClass = score >= 85 ? "milk-screen-good" : score >= 65 ? "milk-screen-pending" : "milk-screen-warn";
            const category = document.getElementById("milkScreenCategory")?.value || "mixed_cow_buffalo";
            const categoryLabel = category === "cow" ? "Cow / Gir" : category === "buffalo" ? "Buffalo" : "Mixed cow + buffalo";
            overall.className = "milk-screen-result " + overallClass;
            const reasons = [];
            if (turbOff) reasons.push("Turbidity sensor voltage is in the configured OFF band.");
            else if (turbExcellent) reasons.push("Turbidity voltage is in your configured excellent band.");
            if (phVoltageGood) reasons.push("Milk pH sensor voltage is in your configured good band.");
            else if (phVoltageValid) reasons.push("Milk pH sensor voltage is outside your configured good band.");
            if (tempValid && milkTemp > 4) reasons.push(milkTemp <= 10 ? "Milk is above chilled-storage target; cool promptly." : "Milk is warm for storage; rapid cooling is recommended.");
            if (!tempValid && !phVoltageValid) reasons.push("Only optical/electrical trend readings are available; confidence is limited.");
            if (!reasons.length) reasons.push("No temperature or pH warning detected in the available readings.");
            overall.innerHTML = '<strong>' + resultLabel + ' · ' + score + '/100</strong><span>' + categoryLabel + ' screening. ' + reasons.join(" ") + ' This is a sensor-based estimate, not a laboratory purity or safety result.</span>';
            const sampleType = document.getElementById("milkScreenType")?.value === "raw" ? "Fresh raw" : "Pasteurised";
            document.getElementById("milkScreenUpdated").textContent =
                sampleType + " " + categoryLabel + " · Latest device reading: " + formatSensorTime(latest.received_at) +
                " · Device: " + (latest.device_id || "Unknown");
        } catch (error) {
            grid.innerHTML = '<p class="sensor-history-empty">Could not load live milk readings: ' + escapeHTML(error.message || "Please sign in and refresh.") + '</p>';
        }
    }

    const observer = new MutationObserver(() => {
        if (mountMilkScreen()) observer.disconnect();
    });
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", () => {
            mountMilkScreen();
            observer.observe(document.body, { childList: true, subtree: true });
        }, { once: true });
    } else {
        mountMilkScreen();
        observer.observe(document.body, { childList: true, subtree: true });
    }
})();


// ==========================================
// VETERINARY TEAM + FARM HEALTH CASES
// ==========================================
document.addEventListener("DOMContentLoaded", () => {
    const api = async (path, options={}) => {
        const response = await fetch("http://127.0.0.1:8000" + path, {
            ...options,
            headers: {"Content-Type":"application/json", ...(options.headers || {})}
        });
        const data = await response.json().catch(()=>({}));
        if (!response.ok) throw new Error(data.detail?.message || data.detail || "Request failed");
        return data;
    };
    const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"}[c]));
    const role = JSON.parse(sessionStorage.getItem("navdhara_farm") || "{}").role || "owner";

    const inviteCard = document.getElementById("veterinaryTeamCard");
    if (inviteCard && role !== "owner") inviteCard.hidden = true;

    async function loadVetTeam() {
        const box = document.getElementById("vetTeamList");
        if (!box || role !== "owner") return;
        try {
            const data = await api("/veterinary/team");
            box.innerHTML = data.items.length ? data.items.map(v =>
                '<div class="record-card"><strong>'+esc(v.full_name)+'</strong><p>'+esc(v.email)+'</p><small>'+esc(v.qualification)+' · Registration: '+esc(v.registration_number)+'</small><p><button type="button" class="delete-button" data-remove-vet="'+Number(v.id)+'">Revoke farm access</button></p></div>'
            ).join("") : '<p>No veterinarians assigned yet.</p>';
        } catch(e) { box.textContent = e.message; }
    }
    const inviteForm = document.getElementById("vetInviteForm");
    if (inviteForm) inviteForm.addEventListener("submit", async event => {
        event.preventDefault();
        const button = inviteForm.querySelector("button[type=submit]");
        const message = document.getElementById("vetInviteMessage");
        button.disabled = true; message.textContent = "Creating invitation…";
        try {
            const data = await api("/veterinary/invitations", {method:"POST", body:JSON.stringify({email:document.getElementById("vetInviteEmail").value.trim()})});
            document.getElementById("vetInviteCode").value = data.invitation_code;
            document.getElementById("vetInviteCodeBox").hidden = false;
            message.textContent = "Invitation created for "+data.email+". Expires: "+data.expires_at;
            inviteForm.reset();
            await loadVetTeam();
        } catch(e) { message.textContent = e.message; }
        finally { button.disabled = false; }
    });
    document.getElementById("copyVetInvite")?.addEventListener("click", async () => {
        await navigator.clipboard.writeText(document.getElementById("vetInviteCode").value);
        document.getElementById("vetInviteMessage").textContent = "Invitation code copied.";
    });
    loadVetTeam();

    document.getElementById("vetTeamList")?.addEventListener("click", async event => {
        const button = event.target.closest("[data-remove-vet]");
        if (!button) return;
        if (!confirm("Revoke this veterinarian's access to the farm? Existing clinical records will remain.")) return;
        button.disabled = true;
        try {
            await api("/veterinary/team/" + button.dataset.removeVet, {method:"DELETE"});
            await loadVetTeam();
        } catch(e) {
            document.getElementById("vetInviteMessage").textContent = e.message;
            button.disabled = false;
        }
    });
    const caseCow = document.getElementById("vetCaseCow");
    const caseForm = document.getElementById("vetCaseForm");
    const caseList = document.getElementById("vetCaseList");
    async function loadCaseCows() {
        if (!caseCow) return;
        const data = await api("/cows/");
        caseCow.innerHTML = '<option value="">Select a cow</option>' + data.map(c =>
            '<option value="'+esc(c.cow_tag)+'">'+esc(c.cow_tag+' - '+c.name)+'</option>'
        ).join("");
    }
    async function loadFarmVetCases() {
        if (!caseList) return;
        try {
            const data = await api("/veterinary/cases");
            if (!data.items.length) { caseList.innerHTML = "<p>No concerns reported yet.</p>"; return; }
            const fragments = [];
            for (const c of data.items) {
                const consults = await api("/veterinary/cases/"+c.id+"/consultations");
                fragments.push('<article class="record-card"><h4>'+esc(c.cow_name)+' · '+esc(c.cow_tag)+'</h4><p><strong>Status:</strong> '+esc(c.status)+' · <strong>Urgency:</strong> '+esc(c.severity)+'</p><p><strong>Symptoms:</strong> '+esc(c.symptoms)+'</p><p><strong>Reported:</strong> '+esc(c.created_at)+'</p>'+
                    consults.items.map(v=>'<div class="vet-prescription"><strong>Veterinarian:</strong> '+esc(v.veterinarian_name)+' · '+esc(v.created_at)+'<p><strong>Assessment:</strong> '+esc(v.assessment)+'</p><p><strong>Advice:</strong> '+esc(v.advice)+'</p>'+(v.prescription?'<p><strong>Prescription ('+esc(v.prescription_status)+'):</strong> '+esc(v.prescription)+' · '+esc(v.dosage||"")+'</p>':'')+(v.withdrawal_period_milk?'<p><strong>Milk withdrawal:</strong> '+esc(v.withdrawal_period_milk)+'</p>':'')+(v.follow_up_date?'<p><strong>Follow-up:</strong> '+esc(v.follow_up_date)+'</p>':'')+'</div>').join("")+
                    '</article>');
            }
            caseList.innerHTML = fragments.join("");
        } catch(e) { caseList.textContent = e.message; }
    }
    if (caseForm) {
        loadCaseCows().catch(e => { document.getElementById("vetCaseMessage").textContent=e.message; });
        loadFarmVetCases();
        caseForm.addEventListener("submit", async event => {
            event.preventDefault();
            const message = document.getElementById("vetCaseMessage");
            const button = caseForm.querySelector("button[type=submit]");
            const temp = document.getElementById("vetCaseTemperature").value;
            const payload = {
                cow_tag: caseCow.value,
                severity: document.getElementById("vetCaseSeverity").value,
                symptoms: document.getElementById("vetCaseSymptoms").value.trim(),
                observed_since: document.getElementById("vetCaseSince").value.trim() || null,
                appetite_change: document.getElementById("vetCaseAppetite").value.trim() || null,
                milk_production_change: document.getElementById("vetCaseMilk").value.trim() || null,
                measured_temperature_c: temp === "" ? null : Number(temp),
                additional_notes: document.getElementById("vetCaseNotes").value.trim() || null
            };
            button.disabled = true; message.textContent = "Sending health concern…";
            try {
                await api("/veterinary/cases", {method:"POST", body:JSON.stringify(payload)});
                message.textContent = "Health concern sent to the farm's veterinary team.";
                caseForm.reset();
                await loadFarmVetCases();
            } catch(e) { message.textContent = e.message; }
            finally { button.disabled=false; }
        });
    }
});
