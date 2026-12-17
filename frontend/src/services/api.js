
const API_BASE_URL = "http://127.0.0.1:8000";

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

    const data = await response.json();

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

    // OAuth2PasswordRequestForm expects username, not email.
    formData.append("username", email);
    formData.append("password", password);

    const response = await fetch(`${API_BASE_URL}/auth/login`, {
        method: "POST",
        headers: {
            "Content-Type": "application/x-www-form-urlencoded",
        },
        body: formData,
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : JSON.stringify(data.detail || "Login failed.")
        );
    }

    // Save the JWT token for authenticated API requests.
    localStorage.setItem("access_token", data.access_token);
    localStorage.setItem("user_email", data.email);
    localStorage.setItem("user_id", data.user_id);

    return data;
}

// Get the JWT token
export function getAccessToken() {
    return localStorage.getItem("access_token");
}

// Logout
export function logoutUser() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user_email");
    localStorage.removeItem("user_id");
}

// Common function for authenticated API requests
export async function authenticatedFetch(endpoint, options = {}) {
    const token = getAccessToken();

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers: {
            ...options.headers,
            Authorization: `Bearer ${token}`,
        },
    });

    return response;
}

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

// Fetch all documents belonging to the logged-in user.
export async function getDocuments() {
    const response = await authenticatedFetch("/documents/");

    return handleApiResponse(response);
}

// Upload multiple documents.
export async function uploadDocuments(files) {
    const formData = new FormData();

    // IMPORTANT: Use "files" to match the FastAPI endpoint.
    files.forEach((file) => {
        formData.append("files", file);
    });

    const response = await authenticatedFetch("/documents/", {
        method: "POST",
        body: formData,
    });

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

// Ask a question about uploaded documents.
export async function askDocumentQuestion(question, limit = 5) {
    const response = await authenticatedFetch("/documents/ask", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            question: question,
            limit: limit,
        }),
    });

    return handleApiResponse(response);
}
export async function getDocumentFile(documentId) {
    const response = await authenticatedFetch(
        `/documents/${documentId}/file`
    );

    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const detail = data.detail;

        let message = "Unable to load PDF preview.";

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