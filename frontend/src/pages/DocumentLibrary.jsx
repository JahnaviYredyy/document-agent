
import { useEffect, useState } from "react";
import {
    getDocuments,
    uploadDocument,
    getDocument,
    deleteDocument,
} from "../services/api";
import "./DocumentLibrary.css";

function DocumentLibrary() {
    const [documents, setDocuments] = useState([]);
    const [loading, setLoading] = useState(true);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState("");
    const [notification, setNotification] = useState("");
    const [selectedDocument, setSelectedDocument] = useState(null);
    const [search, setSearch] = useState("");

    async function loadDocuments() {
        try {
            const data = await getDocuments();

            setDocuments((previous) => {
                // Detect when processing finishes.
                data.forEach((newDoc) => {
                    const oldDoc = previous.find(
                        (doc) => doc.id === newDoc.id
                    );

                    if (
                        oldDoc?.status?.toLowerCase() === "processing" &&
                        newDoc.status?.toLowerCase() === "completed"
                    ) {
                        setNotification(
                            `${newDoc.original_name} has been processed successfully.`
                        );
                    }

                    if (
                        oldDoc?.status?.toLowerCase() === "processing" &&
                        newDoc.status?.toLowerCase() === "failed"
                    ) {
                        setNotification(
                            `Processing failed for ${newDoc.original_name}.`
                        );
                    }
                });

                return data;
            });

            setError("");
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        loadDocuments();
    }, []);

    // Refresh documents while any file is processing.
    useEffect(() => {
        const hasProcessing = documents.some(
            (doc) => doc.status?.toLowerCase() === "processing"
        );

        if (!hasProcessing) return;

        const interval = setInterval(() => {
            loadDocuments();
        }, 3000);

        return () => clearInterval(interval);
    }, [documents]);

    async function handleUpload(event) {
        const file = event.target.files?.[0];

        if (!file) return;

        const allowedExtensions = [".pdf", ".txt", ".md", ".csv"];
        const extension = "." + file.name.split(".").pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            setError("Only PDF, TXT, MD and CSV files are supported.");
            event.target.value = "";
            return;
        }

        setUploading(true);
        setError("");
        setNotification("");

        try {
            const uploadedDocument = await uploadDocument(file);

            setDocuments((previous) => [
                uploadedDocument,
                ...previous.filter((doc) => doc.id !== uploadedDocument.id),
            ]);

            setNotification(
                `${file.name} uploaded successfully. Document processing has started.`
            );

            await loadDocuments();
        } catch (err) {
            setError(err.message);
        } finally {
            setUploading(false);
            event.target.value = "";
        }
    }

    async function handlePreview(documentId) {
        try {
            const document = await getDocument(documentId);
            setSelectedDocument(document);
        } catch (err) {
            setError(err.message);
        }
    }

    async function handleDelete(documentId) {
        const confirmed = window.confirm(
            "Are you sure you want to delete this document?"
        );

        if (!confirmed) return;

        try {
            await deleteDocument(documentId);

            setDocuments((previous) =>
                previous.filter((doc) => doc.id !== documentId)
            );

            if (selectedDocument?.id === documentId) {
                setSelectedDocument(null);
            }

            setNotification("Document deleted successfully.");
        } catch (err) {
            setError(err.message);
        }
    }

    const filteredDocuments = documents.filter((doc) =>
        doc.original_name.toLowerCase().includes(search.toLowerCase())
    );

    function getStatusClass(status) {
        switch (status?.toLowerCase()) {
            case "completed":
            case "success":
                return "status-completed";
            case "processing":
                return "status-processing";
            case "failed":
                return "status-failed";
            default:
                return "status-default";
        }
    }

    if (loading) {
        return <div className="library-message">Loading documents...</div>;
    }

    return (
        <div className="document-library">

            <div className="library-heading">
                <div>
                    <h1>My Documents</h1>
                    <p>Upload, search, preview and manage your documents.</p>
                </div>

                <label className="upload-button">
                    {uploading ? "Uploading..." : "+ Upload Document"}

                    <input
                        type="file"
                        accept=".pdf,.txt,.md,.csv"
                        onChange={handleUpload}
                        disabled={uploading}
                        hidden
                    />
                </label>
            </div>

            {error && (
                <div className="library-error">
                    {error}
                    <button onClick={() => setError("")}>×</button>
                </div>
            )}

            {notification && (
                <div className="library-notification">
                    {notification}
                    <button onClick={() => setNotification("")}>×</button>
                </div>
            )}

            <div className="library-stats">
                <div className="library-stat">
                    <span>Total Documents</span>
                    <strong>{documents.length}</strong>
                </div>

                <div className="library-stat">
                    <span>Completed</span>
                    <strong>
                        {documents.filter(
                            (doc) =>
                                ["completed", "success"].includes(
                                    doc.status?.toLowerCase()
                                )
                        ).length}
                    </strong>
                </div>

                <div className="library-stat">
                    <span>Processing</span>
                    <strong>
                        {documents.filter(
                            (doc) => doc.status?.toLowerCase() === "processing"
                        ).length}
                    </strong>
                </div>

                <div className="library-stat">
                    <span>Failed</span>
                    <strong>
                        {documents.filter(
                            (doc) => doc.status?.toLowerCase() === "failed"
                        ).length}
                    </strong>
                </div>
            </div>

            <div className="library-content">

                <div className="library-toolbar">
                    <h2>All Documents</h2>

                    <input
                        type="text"
                        placeholder="Search documents..."
                        value={search}
                        onChange={(event) => setSearch(event.target.value)}
                    />
                </div>

                {filteredDocuments.length === 0 ? (
                    <div className="library-empty">
                        <h3>No documents found</h3>
                        <p>Upload a document to get started.</p>
                    </div>
                ) : (
                    <div className="document-table-wrapper">
                        <table className="document-table">
                            <thead>
                                <tr>
                                    <th>Document</th>
                                    <th>Type</th>
                                    <th>Size</th>
                                    <th>Status</th>
                                    <th>Uploaded</th>
                                    <th>Actions</th>
                                </tr>
                            </thead>

                            <tbody>
                                {filteredDocuments.map((doc) => (
                                    <tr key={doc.id}>
                                        <td>{doc.original_name}</td>
                                        <td>{doc.file_type.toUpperCase()}</td>
                                        <td>
                                            {(doc.size_bytes / 1024).toFixed(1)} KB
                                        </td>
                                        <td>
                                            <span
                                                className={`document-status ${getStatusClass(
                                                    doc.status
                                                )}`}
                                            >
                                                {doc.status}
                                            </span>
                                        </td>
                                        <td>
                                            {new Date(doc.imported_at).toLocaleDateString()}
                                        </td>
                                        <td>
                                            <div className="document-actions">
                                                <button
                                                    onClick={() => handlePreview(doc.id)}
                                                >
                                                    Preview
                                                </button>

                                                <button
                                                    className="delete-action"
                                                    onClick={() => handleDelete(doc.id)}
                                                >
                                                    Delete
                                                </button>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}

            </div>

            {selectedDocument && (
                <div className="preview-overlay">
                    <div className="preview-modal">
                        <div className="preview-header">
                            <div>
                                <h2>{selectedDocument.original_name}</h2>
                                <span
                                    className={`document-status ${getStatusClass(
                                        selectedDocument.status
                                    )}`}
                                >
                                    {selectedDocument.status}
                                </span>
                            </div>

                            <button
                                className="preview-close"
                                onClick={() => setSelectedDocument(null)}
                            >
                                ×
                            </button>
                        </div>

                        <div className="preview-body">
                            {selectedDocument.status?.toLowerCase() === "processing" ? (
                                <p>Document is still being processed. Please try again shortly.</p>
                            ) : selectedDocument.status?.toLowerCase() === "failed" ? (
                                <p>Document processing failed. Preview is unavailable.</p>
                            ) : (
                                <pre>
                                    {selectedDocument.preview ||
                                        "Preview is not available."}
                                </pre>
                            )}
                        </div>
                    </div>
                </div>
            )}

        </div>
    );
}

export default DocumentLibrary;
