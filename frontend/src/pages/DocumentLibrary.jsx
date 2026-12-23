
import { useEffect, useState, useRef } from "react";

import {
    getDocuments,
    inspectFilesForOcr,
    uploadDocuments,
    reprocessDocument,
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
    const [inspecting, setInspecting] = useState(false);
    const [uploadProgress, setUploadProgress] = useState(null);
    const [pendingFiles, setPendingFiles] = useState([]);
    const [ocrPromptFiles, setOcrPromptFiles] = useState([]);
    const [showOcrModal, setShowOcrModal] = useState(false);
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

                    processing_stage:
                        updatedDocument.processing_stage ??
                        previous.processing_stage,

                    processing_progress:
                        updatedDocument.processing_progress ??
                        previous.processing_progress,

                    processing_message:
                        updatedDocument.processing_message ??
                        previous.processing_message,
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
        }, 2000);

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

    // Perform the actual multipart upload with byte progress.
    async function startUpload(filesToUpload, selectedOcrSettings) {
        if (!filesToUpload || filesToUpload.length === 0) return;

        setShowOcrModal(false);
        setPendingFiles([]);
        setOcrPromptFiles([]);
        setUploading(true);
        setUploadProgress(0);
        setError("");
        setNotification("");

        try {
            const results = await uploadDocuments(
                filesToUpload,
                selectedOcrSettings,
                (percent) => setUploadProgress(percent)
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
            setUploadProgress(null);
        }
    }

    function cancelOcrPrompt() {
        setShowOcrModal(false);
        setPendingFiles([]);
        setOcrPromptFiles([]);
    }

    function formatOcrReason(fileInfo) {
        const parts = [];
        if (fileInfo.image_pages?.length > 0) {
            parts.push(`images on p.${fileInfo.image_pages.join(", ")}`);
        }
        if (fileInfo.scanned_pages?.length > 0) {
            parts.push(`scanned p.${fileInfo.scanned_pages.join(", ")}`);
        }
        return parts.join(" • ");
    }

    // Inspect selected files first; show OCR options only when a PDF needs OCR.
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

        const pdfFiles = selectedFiles.filter((file) =>
            isPdf(file.name.split(".").pop())
        );

        if (pdfFiles.length === 0) {
            await startUpload(selectedFiles, ocrSettings);
            return;
        }

        setInspecting(true);
        setError("");
        setNotification("");

        try {
            const inspection = await inspectFilesForOcr(pdfFiles);
            const detected = (inspection.files || []).filter(
                (file) => file.needs_ocr
            );

            if (inspection.needs_ocr && detected.length > 0) {
                setPendingFiles(selectedFiles);
                setOcrPromptFiles(detected);
                setShowOcrModal(true);
                return;
            }

            await startUpload(selectedFiles, ocrSettings);
        } catch (err) {
            setError(err.message || "Unable to inspect PDF files for OCR.");
        } finally {
            setInspecting(false);
        }
    }

    // Reprocess an existing document in place.
    async function handleReprocess(documentId) {
        setError("");
        setNotification("");

        try {
            const updatedDoc = await reprocessDocument(
                documentId,
                ocrSettings
            );

            setDocuments((previous) =>
                previous.map((doc) =>
                    doc.id === documentId ? { ...doc, ...updatedDoc } : doc
                )
            );

            if (selectedDocument?.id === documentId) {
                setSelectedDocument((previous) =>
                    previous ? { ...previous, ...updatedDoc } : previous
                );
            }

            setNotification(
                `${updatedDoc.original_name} queued for reprocessing.`
            );
        } catch (err) {
            setError(err.message || "Unable to reprocess document.");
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
                    inspecting={inspecting}
                    uploadProgress={uploadProgress}
                    onUpload={handleUpload}
                />
            </div>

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
                    onReprocess={handleReprocess}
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

            {/* Show OCR options only when an uploaded PDF contains images or scanned pages. */}
            {showOcrModal && (
                <div className="preview-overlay">
                    <div className="ocr-modal">
                        <div className="preview-header">
                            <div>
                                <h2>Images Detected — Choose OCR Settings</h2>
                                <p className="ocr-modal-subtitle">
                                    OCR options are shown because{" "}
                                    {ocrPromptFiles.length} selected PDF
                                    {ocrPromptFiles.length === 1 ? "" : "s"}{" "}
                                    contain images or scanned pages.
                                </p>
                            </div>
                            <button
                                className="preview-close"
                                onClick={cancelOcrPrompt}
                            >
                                ×
                            </button>
                        </div>

                        <div className="ocr-modal-body">
                            <ul className="ocr-detected-list">
                                {ocrPromptFiles.map((fileInfo) => (
                                    <li key={fileInfo.filename}>
                                        <strong>{fileInfo.filename}</strong>
                                        <span>{formatOcrReason(fileInfo)}</span>
                                    </li>
                                ))}
                            </ul>

                            <OCRSettings
                                settings={ocrSettings}
                                onSettingsChange={setOcrSettings}
                            />
                        </div>

                        <div className="ocr-modal-footer">
                            <button
                                type="button"
                                className="ocr-cancel-button"
                                onClick={cancelOcrPrompt}
                            >
                                Cancel
                            </button>
                            <button
                                type="button"
                                className="upload-button"
                                onClick={() =>
                                    startUpload(pendingFiles, ocrSettings)
                                }
                            >
                                Upload & Process →
                            </button>
                        </div>
                    </div>
                </div>
            )}

        </div>
    );
}

export default DocumentLibrary;
