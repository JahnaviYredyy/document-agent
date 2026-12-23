
const API_BASE_URL = "http://127.0.0.1:8000";

// ========================================
// USER AUTHENTICATION
// ========================================

// Register a new user
export async function registerUser(email, password) {
    const response = await fetch(`${API_BASE_URL}/auth/register`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            email,
            password,
        }),
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : JSON.stringify(data.detail || "Registration failed.")
        );
    }

    return data;
}

// Login an existing user
export async function loginUser(email, password) {
    const formData = new URLSearchParams();

    formData.append("username", email);
    formData.append("password", password);

    const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: "POST",
        headers: {
            "Content-Type": "application/x-www-form-urlencoded",
        },
        body: formData,
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : JSON.stringify(data.detail || "Login failed.")
        );
    }

    if (!data.access_token) {
        throw new Error("Login succeeded but no access token was returned.");
    }

    localStorage.setItem("access_token", data.access_token);
    localStorage.setItem("user_email", data.email);
    localStorage.setItem("user_id", data.user_id);

    return data;
}

// Get JWT token
export function getAccessToken() {
    return localStorage.getItem("access_token");
}

// Logout
export function logoutUser() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user_email");
    localStorage.removeItem("user_id");
}

// ========================================
// COMMON API FUNCTIONS
// ========================================

// Handle API responses and errors
async function handleApiResponse(response) {
    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        const detail = data.detail;

        let message = "Something went wrong.";

        if (typeof detail === "string") {
            message = detail;
        } else if (Array.isArray(detail)) {
            message = detail
                .map((item) => item.msg || JSON.stringify(item))
                .join(", ");
        } else if (detail && typeof detail === "object") {
            message = JSON.stringify(detail);
        }

        throw new Error(message);
    }

    return data;
}

// Common function for authenticated API requests
export async function authenticatedFetch(endpoint, options = {}) {
    const token = getAccessToken();

    // Prevent requests without a JWT token.
    if (!token) {
        throw new Error(
            "Your session has expired or you are not logged in. Please log in again."
        );
    }

    const headers = new Headers(options.headers || {});

    headers.set("Authorization", `Bearer ${token}`);

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers,
    });

    // Handle invalid or expired JWT tokens.
    if (response.status === 401) {
        logoutUser();

        throw new Error(
            "Your session has expired or your authentication token is invalid. Please log in again."
        );
    }

    return response;
}

// ========================================
// DOCUMENT OPERATIONS
// ========================================

// Fetch all documents belonging to the logged-in user.
export async function getDocuments() {
    const response = await authenticatedFetch("/documents/");

    return handleApiResponse(response);
}

// Quickly inspect selected files to see if any PDF contains images or scanned pages.
export async function inspectFilesForOcr(files) {
    const formData = new FormData();
    files.forEach((file) => {
        formData.append("files", file);
    });

    const response = await authenticatedFetch("/documents/inspect-ocr", {
        method: "POST",
        body: formData,
    });

    return handleApiResponse(response);
}

// Upload multiple documents with OCR settings and real-time byte progress.
export async function uploadDocuments(files, ocrSettings = {}, onProgress) {
    const token = getAccessToken();
    if (!token) {
        throw new Error(
            "Your session has expired or you are not logged in. Please log in again."
        );
    }

    const formData = new FormData();

    // Add all selected documents.
    files.forEach((file) => {
        formData.append("files", file);
    });

    // Add OCR configuration.
    formData.append(
        "ocr_engine",
        ocrSettings.engine || "tesseract"
    );

    formData.append(
        "ocr_language",
        ocrSettings.language || "eng"
    );

    formData.append(
        "show_confidence",
        String(ocrSettings.showConfidence ?? true)
    );

    return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${API_BASE_URL}/documents/`);
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);

        xhr.upload.onprogress = (event) => {
            if (event.lengthComputable && typeof onProgress === "function") {
                const percent = Math.round((event.loaded / event.total) * 100);
                onProgress(percent);
            }
        };

        xhr.onload = () => {
            let data = {};
            try {
                data = JSON.parse(xhr.responseText || "{}");
            } catch {
                data = {};
            }

            if (xhr.status === 401) {
                logoutUser();
                reject(
                    new Error(
                        "Your session has expired or your authentication token is invalid. Please log in again."
                    )
                );
                return;
            }

            if (xhr.status < 200 || xhr.status >= 300) {
                const detail = data.detail;
                let message = "Something went wrong.";
                if (typeof detail === "string") {
                    message = detail;
                } else if (Array.isArray(detail)) {
                    message = detail
                        .map((item) => item.msg || JSON.stringify(item))
                        .join(", ");
                } else if (detail && typeof detail === "object") {
                    message = JSON.stringify(detail);
                }
                reject(new Error(message));
                return;
            }

            resolve(data);
        };

        xhr.onerror = () => {
            reject(new Error("Network error while uploading documents."));
        };

        xhr.send(formData);
    });
}

// Reprocess an existing document in place.
export async function reprocessDocument(documentId, ocrSettings = {}) {
    const response = await authenticatedFetch(
        `/documents/${documentId}/reprocess`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                ocr_engine: ocrSettings.engine || null,
                ocr_language: ocrSettings.language || "eng",
                show_confidence: ocrSettings.showConfidence ?? null,
            }),
        }
    );

    return handleApiResponse(response);
}
// Fetch an individual document and its preview.
export async function getDocument(documentId) {
    const response = await authenticatedFetch(
        `/documents/${documentId}`
    );

    return handleApiResponse(response);
}

// Delete a document.
export async function deleteDocument(documentId) {
    const response = await authenticatedFetch(
        `/documents/${documentId}`,
        {
            method: "DELETE",
        }
    );

    return handleApiResponse(response);
}

// ========================================
// DOCUMENT QUESTION ANSWERING
// ========================================

export async function askDocumentQuestion(question, limit = 5) {
    const response = await authenticatedFetch("/documents/ask", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            question,
            limit,
        }),
    });

    return handleApiResponse(response);
}

// ========================================
// ORIGINAL DOCUMENT FILE
// ========================================

export async function getDocumentFile(documentId) {
    const response = await authenticatedFetch(
        `/documents/${documentId}/file`
    );

    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const detail = data.detail;

        let message = "Unable to load document preview.";

        if (typeof detail === "string") {
            message = detail;
        } else if (Array.isArray(detail)) {
            message = detail
                .map((item) => item.msg || JSON.stringify(item))
                .join(", ");
        } else if (detail && typeof detail === "object") {
            message = JSON.stringify(detail);
        }

        throw new Error(message);
    }

    return response.blob();
}
