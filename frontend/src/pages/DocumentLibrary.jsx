
import { useEffect, useState, useRef } from "react";
import {
    getDocuments,
    uploadDocuments,
    getDocument,
    getDocumentFile,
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

    const [pdfPreviewUrl, setPdfPreviewUrl] = useState("");
    const [pdfLoading, setPdfLoading] = useState(false);
    const pdfUrlRef = useRef(null);

    // Normalize file type so both ".pdf" and "pdf" are recognized.
    function isPdf(fileType) {
        return fileType?.toLowerCase().replace(/^\./, "") === "pdf";
    }

    // Load all documents.
    async function loadDocuments() {
        try {
            const data = await getDocuments();

            setDocuments((previous) => {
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

    // Clean up the PDF object URL when the component unmounts.
    useEffect(() => {
        return () => {
            if (pdfUrlRef.current) {
                URL.revokeObjectURL(pdfUrlRef.current);
            }
        };
    }, []);

    // Upload multiple documents.
    async function handleUpload(event) {
        const selectedFiles = Array.from(event.target.files || []);

        if (selectedFiles.length === 0) return;

        event.target.value = "";

        const allowedExtensions = [".pdf", ".txt", ".md", ".csv"];

        const invalidFiles = selectedFiles.filter((file) => {
            const extension = "." + file.name.split(".").pop().toLowerCase();
            return !allowedExtensions.includes(extension);
        });

        if (invalidFiles.length > 0) {
            setError(
                `Unsupported file(s): ${invalidFiles
                    .map((file) => file.name)
                    .join(", ")}. Only PDF, TXT, MD and CSV files are supported.`
            );
            return;
        }

        setUploading(true);
        setError("");
        setNotification("");

        try {
            const results = await uploadDocuments(selectedFiles);

            const successfulDocuments = results
                .filter((result) => result.success && result.document)
                .map((result) => result.document);

            if (successfulDocuments.length > 0) {
                setDocuments((previous) => [
                    ...successfulDocuments,
                    ...previous.filter(
                        (doc) =>
                            !successfulDocuments.some(
                                (newDoc) => newDoc.id === doc.id
                            )
                    ),
                ]);
            }

            const successCount = results.filter(
                (result) => result.success
            ).length;

            const failedCount = results.length - successCount;

            setNotification(
                `${successCount} file(s) uploaded successfully. ` +
                `${failedCount} file(s) failed.`
            );

            await loadDocuments();
        } catch (err) {
            setError(err.message || "Unable to upload documents.");
        } finally {
            setUploading(false);
        }
    }

    // Release the currently displayed PDF URL.
    function clearPdfPreview() {
        if (pdfUrlRef.current) {
            URL.revokeObjectURL(pdfUrlRef.current);
            pdfUrlRef.current = null;
        }

        setPdfPreviewUrl("");
    }

    // Close the preview modal.
    function closePreview() {
        clearPdfPreview();
        setSelectedDocument(null);
        setPdfLoading(false);
    }

    // Load document metadata and original PDF file.
    async function handlePreview(documentId) {
        clearPdfPreview();
        setSelectedDocument(null);
        setPdfLoading(false);
        setError("");

        try {
            const document = await getDocument(documentId);

            console.log("Document details:", document);
            console.log("Normalized PDF check:", isPdf(document.file_type));

            setSelectedDocument(document);

            if (
                isPdf(document.file_type) &&
                document.status?.toLowerCase() === "completed"
            ) {
                setPdfLoading(true);

                const pdfBlob = await getDocumentFile(documentId);

                console.log("PDF response type:", pdfBlob.type);
                console.log("PDF response size:", pdfBlob.size);

                if (pdfBlob.type !== "application/pdf" || pdfBlob.size === 0) {
                    throw new Error(
                        "The server did not return a valid PDF file."
                    );
                }

                const url = URL.createObjectURL(pdfBlob);

                pdfUrlRef.current = url;
                setPdfPreviewUrl(url);
            }
        } catch (err) {
            console.error("PDF preview error:", err);
            setError(err.message || "Unable to load document preview.");
        } finally {
            setPdfLoading(false);
        }
    }

    // Delete a document.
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
                closePreview();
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
                    {uploading ? "Uploading..." : "+ Upload Documents"}

                    <input
                        type="file"
                        multiple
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
                        {documents.filter((doc) =>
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
                            (doc) =>
                                doc.status?.toLowerCase() === "processing"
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
                                            {new Date(
                                                doc.imported_at
                                            ).toLocaleDateString()}
                                        </td>
                                        <td>
                                            <div className="document-actions">
                                                <button
                                                    onClick={() =>
                                                        handlePreview(doc.id)
                                                    }
                                                >
                                                    Preview
                                                </button>

                                                <button
                                                    className="delete-action"
                                                    onClick={() =>
                                                        handleDelete(doc.id)
                                                    }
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
                                onClick={closePreview}
                            >
                                ×
                            </button>
                        </div>

                        <div className="preview-body">
                            {selectedDocument.status?.toLowerCase() ===
                                "processing" ? (
                                <p>
                                    Document is still being processed.
                                    Please try again shortly.
                                </p>
                            ) : selectedDocument.status?.toLowerCase() ===
                                "failed" ? (
                                <p>
                                    Document processing failed.
                                    Preview is unavailable.
                                </p>
                            ) : isPdf(selectedDocument.file_type) ? (
                                <>
                                    {pdfLoading ? (
                                        <p>Loading original PDF...</p>
                                    ) : pdfPreviewUrl ? (
                                        <>
                                            <iframe
                                                className="pdf-preview-frame"
                                                src={pdfPreviewUrl}
                                                title="Original PDF Preview"
                                            />

                                            <details className="ocr-preview">
                                                <summary>
                                                    View extracted OCR text
                                                </summary>

                                                <pre>
                                                    {selectedDocument.preview ||
                                                        "OCR text is not available."}
                                                </pre>
                                            </details>
                                        </>
                                    ) : (
                                        <p>
                                            Unable to display the original PDF.
                                        </p>
                                    )}
                                </>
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
