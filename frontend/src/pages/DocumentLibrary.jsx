
import { useEffect, useState, useRef } from "react";

import {
    getDocuments,
    uploadDocuments,
    getDocument,
    getDocumentFile,
    deleteDocument,
} from "../services/api";

import DocumentPreviewModel from "../components/DocumentPreviewModel";
import DocumentStats from "../components/DocumentStats";
import DocumentTable from "../components/DocumentTable";
import DocumentUpload from "../components/DocumentUpload";
import OCRSettings from "../components/OCRSettings";

import "./DocumentLibrary.css";

function DocumentLibrary() {
    const [documents, setDocuments] = useState([]);
    const [loading, setLoading] = useState(true);
    const [uploading, setUploading] = useState(false);
    const [error, setError] = useState("");
    const [notification, setNotification] = useState("");
    const [selectedDocument, setSelectedDocument] = useState(null);
    const [search, setSearch] = useState("");

    // OCR configuration.
    const [ocrSettings, setOcrSettings] = useState({
        engine: "tesseract",
        language: "eng",
        showConfidence: true,
    });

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

                    ocr_engine:
                        updatedDocument.ocr_engine ?? previous.ocr_engine,

                    ocr_confidence:
                        updatedDocument.ocr_confidence ?? previous.ocr_confidence,

                    show_ocr_confidence:
                        updatedDocument.show_ocr_confidence ??
                        previous.show_ocr_confidence,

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

    // Load documents when the component mounts.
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

    // Upload multiple documents with OCR settings.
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
            const results = await uploadDocuments(
                selectedFiles,
                ocrSettings
            );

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

    // Filter documents based on the search input.
    const filteredDocuments = documents.filter((doc) =>
        doc.original_name
            .toLowerCase()
            .includes(search.toLowerCase())
    );

    // Get CSS class based on ingestion status.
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

    // Format document type and status for display.
    function formatDocumentType(type) {
        if (!type || type === "unknown") {
            return "Unknown";
        }

        return type
            .replaceAll("_", " ")
            .replace(/\b\w/g, (char) => char.toUpperCase());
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

            {/* Page heading and upload button. */}
            <div className="library-heading">
                <div>
                    <h1>My Documents</h1>
                    <p>
                        Upload, search, preview and manage your documents.
                    </p>
                </div>

                <DocumentUpload
                    uploading={uploading}
                    onUpload={handleUpload}
                />
            </div>

            {/* OCR settings. */}
            <OCRSettings
                settings={ocrSettings}
                onSettingsChange={setOcrSettings}
            />

            {/* Error notification. */}
            {error && (
                <div className="library-error">
                    {error}
                    <button onClick={() => setError("")}>×</button>
                </div>
            )}

            {/* Success notification. */}
            {notification && (
                <div className="library-notification">
                    {notification}
                    <button onClick={() => setNotification("")}>×</button>
                </div>
            )}

            {/* Document statistics. */}
            <DocumentStats documents={documents} />

            {/* Document list and search. */}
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

                <DocumentTable
                    documents={filteredDocuments}
                    onPreview={handlePreview}
                    onDelete={handleDelete}
                    getStatusClass={getStatusClass}
                    formatDocumentType={formatDocumentType}
                />
            </div>

            {/* Separate document preview component. */}
            <DocumentPreviewModel
                document={selectedDocument}
                pdfPreviewUrl={pdfPreviewUrl}
                pdfLoading={pdfLoading}
                onClose={closePreview}
                isPdf={isPdf}
                getStatusClass={getStatusClass}
                formatDocumentType={formatDocumentType}
            />

        </div>
    );
}

export default DocumentLibrary;
