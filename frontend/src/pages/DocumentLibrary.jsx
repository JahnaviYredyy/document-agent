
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

    function isPdf(fileType) {
        return fileType?.toLowerCase().replace(/^\./, "") === "pdf";
    }

    // Load all documents and refresh selected document information.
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

            // Keep the selected document updated after background processing.
            setSelectedDocument((previous) => {
                if (!previous) return previous;

                const updatedDocument = data.find(
                    (doc) => doc.id === previous.id
                );

                if (!updatedDocument) return previous;

                return {
                    ...previous,
                    ...updatedDocument,
                    preview:
                        updatedDocument.preview ?? previous.preview,
                    has_ocr:
                        updatedDocument.has_ocr ?? previous.has_ocr,
                    extracted_details:
                        updatedDocument.extracted_details ??
                        previous.extracted_details,
                    document_type:
                        updatedDocument.document_type ??
                        previous.document_type,
                };
            });

            setError("");
        } catch (err) {
            setError(err.message || "Unable to load documents.");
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

    // Clean up PDF URL when component unmounts.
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
            const extension =
                "." + file.name.split(".").pop().toLowerCase();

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

    // Release currently displayed PDF URL.
    function clearPdfPreview() {
        if (pdfUrlRef.current) {
            URL.revokeObjectURL(pdfUrlRef.current);
            pdfUrlRef.current = null;
        }

        setPdfPreviewUrl("");
    }

    // Close preview modal.
    function closePreview() {
        clearPdfPreview();
        setSelectedDocument(null);
        setPdfLoading(false);
    }

    // Load document metadata and original PDF.
    async function handlePreview(documentId) {
        clearPdfPreview();
        setSelectedDocument(null);
        setPdfLoading(false);
        setError("");

        try {
            const document = await getDocument(documentId);

            console.log("Complete preview document:", document);
            console.log("OCR preview value:", document.preview);
            console.log("Has OCR:", document.has_ocr);
            console.log(
                "Extracted details:",
                document.extracted_details
            );

            setSelectedDocument(document);

            if (
                isPdf(document.file_type) &&
                document.status?.toLowerCase() === "completed"
            ) {
                setPdfLoading(true);

                const pdfBlob = await getDocumentFile(documentId);

                if (
                    pdfBlob.type !== "application/pdf" ||
                    pdfBlob.size === 0
                ) {
                    throw new Error(
                        "The server did not return a valid PDF file."
                    );
                }

                const url = URL.createObjectURL(pdfBlob);

                pdfUrlRef.current = url;
                setPdfPreviewUrl(url);
            }
        } catch (err) {
            console.error("Document preview error:", err);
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
            setError(err.message || "Unable to delete document.");
        }
    }

    const filteredDocuments = documents.filter((doc) =>
        doc.original_name
            .toLowerCase()
            .includes(search.toLowerCase())
    );

    function getStatusClass(status) {
        switch (status?.toLowerCase()) {
            case "completed":
            case "success":
                return "status-completed";

            case "processing":
            case "pending":
                return "status-processing";

            case "partially_completed":
                return "status-partial";

            case "failed":
                return "status-failed";

            default:
                return "status-default";
        }
    }

    function formatDocumentType(type) {
        if (!type || type === "unknown") {
            return "Unknown";
        }

        return type
            .replaceAll("_", " ")
            .replace(/\b\w/g, (char) => char.toUpperCase());
    }

    // Display document intelligence without extraction_status.
    function renderDocumentIntelligence(document) {
        const details = document.extracted_details || {};
        const extractedFields = details.fields || {};
        const missingFields = details.missing_expected_fields || [];

        const hasExtractedFields =
            Object.keys(extractedFields).length > 0;

        const hasMissingFields = missingFields.length > 0;

        return (
            <section className="intelligence-section">
                <h3>Document Intelligence</h3>

                <div className="intelligence-summary">
                    <div className="intelligence-item">
                        <span>Document Type</span>
                        <strong>
                            {formatDocumentType(document.document_type)}
                        </strong>
                    </div>
                </div>

                {/* Display extracted information. */}
                <div className="extracted-fields">
                    <h4>Extracted Information</h4>

                    {hasExtractedFields ? (
                        <div className="extracted-fields-list">
                            {Object.entries(extractedFields).map(
                                ([fieldName, fieldData]) => {
                                    const value =
                                        fieldData &&
                                            typeof fieldData === "object" &&
                                            "value" in fieldData
                                            ? fieldData.value
                                            : fieldData;

                                    const page = fieldData?.page;
                                    const evidence = fieldData?.evidence;

                                    return (
                                        <div
                                            className="extracted-field"
                                            key={fieldName}
                                        >
                                            <span className="extracted-field-name">
                                                {formatDocumentType(fieldName)}
                                            </span>

                                            <strong className="extracted-field-value">
                                                {value === null ||
                                                    value === undefined ||
                                                    value === ""
                                                    ? "Not available"
                                                    : typeof value === "object"
                                                        ? JSON.stringify(value)
                                                        : String(value)}
                                            </strong>

                                            {page && (
                                                <small>
                                                    Page: {page}
                                                </small>
                                            )}

                                            {evidence && (
                                                <small>
                                                    Evidence: {evidence}
                                                </small>
                                            )}
                                        </div>
                                    );
                                }
                            )}
                        </div>
                    ) : (
                        <p className="intelligence-message">
                            No structured information was extracted for this document.
                        </p>
                    )}
                </div>

                {/* Display missing expected fields. */}
                <div className="missing-fields">
                    <h4>Missing Expected Fields</h4>

                    {hasMissingFields ? (
                        <ul>
                            {missingFields.map((field) => (
                                <li key={field}>
                                    {formatDocumentType(field)}
                                </li>
                            ))}
                        </ul>
                    ) : (
                        <p className="intelligence-message">
                            No missing expected fields.
                        </p>
                    )}
                </div>
            </section>
        );
    }

    if (loading) {
        return (
            <div className="library-message">
                Loading documents...
            </div>
        );
    }

    return (
        <div className="document-library">
            <div className="library-heading">
                <div>
                    <h1>My Documents</h1>
                    <p>
                        Upload, search, preview and manage your documents.
                    </p>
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
                        {
                            documents.filter((doc) =>
                                ["completed", "success"].includes(
                                    doc.status?.toLowerCase()
                                )
                            ).length
                        }
                    </strong>
                </div>

                <div className="library-stat">
                    <span>Processing</span>
                    <strong>
                        {
                            documents.filter(
                                (doc) =>
                                    doc.status?.toLowerCase() === "processing"
                            ).length
                        }
                    </strong>
                </div>

                <div className="library-stat">
                    <span>Failed</span>
                    <strong>
                        {
                            documents.filter(
                                (doc) =>
                                    doc.status?.toLowerCase() === "failed"
                            ).length
                        }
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
                                    <th>File Type</th>
                                    <th>Document Type</th>
                                    <th>Size</th>
                                    <th>Ingestion Status</th>
                                    <th>Uploaded</th>
                                    <th>Actions</th>
                                </tr>
                            </thead>

                            <tbody>
                                {filteredDocuments.map((doc) => (
                                    <tr key={doc.id}>
                                        <td>{doc.original_name}</td>

                                        <td>
                                            {doc.file_type
                                                ?.replace(/^\./, "")
                                                .toUpperCase()}
                                        </td>

                                        <td>
                                            {formatDocumentType(
                                                doc.document_type
                                            )}
                                        </td>

                                        <td>
                                            {(doc.size_bytes / 1024).toFixed(1)} KB
                                        </td>

                                        <td>
                                            <span
                                                className={`document-status ${getStatusClass(
                                                    doc.status
                                                )}`}
                                            >
                                                {formatDocumentType(doc.status)}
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

            {/* Document preview modal. */}
            {selectedDocument && (
                <div className="preview-overlay">
                    <div className="preview-modal">
                        <div className="preview-header">
                            <div>
                                <h2>
                                    {selectedDocument.original_name}
                                </h2>

                                <span
                                    className={`document-status ${getStatusClass(
                                        selectedDocument.status
                                    )}`}
                                >
                                    {formatDocumentType(
                                        selectedDocument.status
                                    )}
                                </span>
                            </div>

                            <button
                                className="preview-close"
                                onClick={closePreview}
                            >
                                ×
                            </button>
                        </div>

                        {/* All preview content uses one scrollable area. */}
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
                                        <iframe
                                            className="pdf-preview-frame"
                                            src={pdfPreviewUrl}
                                            title="Original PDF Preview"
                                        />
                                    ) : (
                                        <p>
                                            Unable to display the original PDF.
                                        </p>
                                    )}
                                </>
                            ) : null}

                            {/* OCR extracted text. */}
                            {selectedDocument.has_ocr === true && (
                                <section className="ocr-extracted-section">
                                    <h3>OCR Extracted Information</h3>

                                    {typeof selectedDocument.preview === "string" &&
                                        selectedDocument.preview.trim() !== "" ? (
                                        <pre>
                                            {selectedDocument.preview}
                                        </pre>
                                    ) : (
                                        <p className="intelligence-message">
                                            OCR was performed, but no extracted
                                            text is available in the preview.
                                        </p>
                                    )}
                                </section>
                            )}

                            {/* Document intelligence. */}
                            {renderDocumentIntelligence(selectedDocument)}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}

export default DocumentLibrary;
