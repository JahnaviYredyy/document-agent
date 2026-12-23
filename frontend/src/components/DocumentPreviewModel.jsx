
import DocumentIntelligence from "./DocumentIntelligence";
import OCRExtractedSection from "./OCRExtractedSection";

function DocumentPreviewModel({
    document,
    pdfPreviewUrl,
    pdfLoading,
    pageNumber = null,
    onClose,
    isPdf,
    getStatusClass,
    formatDocumentType,
}) {
    if (!document) return null;

    const showConfidence =
        document.show_ocr_confidence !== false;

    const hasConfidence =
        typeof document.ocr_confidence === "number";

    const iframeSrc = pdfPreviewUrl
        ? pageNumber && Number(pageNumber) > 0
            ? `${pdfPreviewUrl}#page=${Number(pageNumber)}`
            : pdfPreviewUrl
        : "";

    return (
        <div className="preview-overlay">
            <div className="preview-modal">
                <div className="preview-header">
                    <div>
                        <h2>{document.original_name}</h2>

                        <span
                            className={`document-status ${getStatusClass(
                                document.status
                            )}`}
                        >
                            {formatDocumentType(document.status)}
                        </span>
                    </div>

                    <button
                        className="preview-close"
                        onClick={onClose}
                    >
                        ×
                    </button>
                </div>

                <div className="preview-body">
                    {document.status?.toLowerCase() === "processing" ? (
                        <p>
                            Document is still being processed.
                            Please try again shortly.
                        </p>
                    ) : document.status?.toLowerCase() === "failed" ? (
                        <p>
                            Document processing failed.
                            Preview is unavailable.
                        </p>
                    ) : isPdf(document.file_type) ? (
                        <>
                            {pdfLoading ? (
                                <p>Loading original PDF...</p>
                            ) : pdfPreviewUrl ? (
                                <iframe
                                    key={iframeSrc}
                                    className="pdf-preview-frame"
                                    src={iframeSrc}
                                    title="Original PDF Preview"
                                />
                            ) : (
                                <p>
                                    Unable to display the original PDF.
                                </p>
                            )}
                        </>
                    ) : null}

                    {document.has_ocr === true && (
                        <>
                            <div className="ocr-processing-info">
                                <h3>OCR Processing Information</h3>

                                <p>
                                    <strong>OCR Engine:</strong>{" "}
                                    {document.ocr_engine || "Not available"}
                                </p>

                                {showConfidence && (
                                    <p>
                                        <strong>OCR Confidence:</strong>{" "}
                                        {hasConfidence
                                            ? `${document.ocr_confidence.toFixed(2)}%`
                                            : "Not available"}
                                    </p>
                                )}

                                <p>
                                    <strong>OCR Status:</strong>{" "}
                                    OCR was used during document processing.
                                </p>
                            </div>

                            <OCRExtractedSection
                                preview={document.preview}
                            />
                        </>
                    )}

                    <DocumentIntelligence document={document} />
                </div>
            </div>
        </div>
    );
}

export default DocumentPreviewModel;
