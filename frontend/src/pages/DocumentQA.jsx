
import { useEffect, useRef, useState } from "react";
import DocumentPreviewModel from "../components/DocumentPreviewModel";
import {
    askDocumentQuestion,
    getDocument,
    getDocumentFile,
} from "../services/api";
import "./DocumentQA.css";

function isPdf(fileType) {
    return fileType?.toLowerCase().replace(/^\./, "") === "pdf";
}

function formatDocumentType(type) {
    if (!type || type === "unknown") return "Unknown";
    return type
        .replaceAll("_", " ")
        .replace(/\b\w/g, (char) => char.toUpperCase());
}

function getStatusClass(status) {
    switch (status?.toLowerCase()) {
        case "completed":
        case "success":
            return "status-completed";
        case "processing":
        case "pending":
            return "status-processing";
        case "failed":
            return "status-failed";
        default:
            return "status-default";
    }
}

function DocumentQA() {
    const [question, setQuestion] = useState("");
    const [limit, setLimit] = useState(5);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [response, setResponse] = useState(null);
    const [showSources, setShowSources] = useState(false);

    const [previewDoc, setPreviewDoc] = useState(null);
    const [previewPage, setPreviewPage] = useState(null);
    const [pdfPreviewUrl, setPdfPreviewUrl] = useState("");
    const [pdfLoading, setPdfLoading] = useState(false);
    const pdfUrlRef = useRef(null);

    useEffect(() => {
        return () => {
            if (pdfUrlRef.current) {
                URL.revokeObjectURL(pdfUrlRef.current);
            }
        };
    }, []);

    function closeCitationPreview() {
        if (pdfUrlRef.current) {
            URL.revokeObjectURL(pdfUrlRef.current);
            pdfUrlRef.current = null;
        }
        setPdfPreviewUrl("");
        setPreviewDoc(null);
        setPreviewPage(null);
        setPdfLoading(false);
    }

    async function handleOpenCitation(documentId, pageNumber = null) {
        closeCitationPreview();
        setError("");

        try {
            const doc = await getDocument(documentId);
            setPreviewDoc(doc);
            setPreviewPage(pageNumber);

            if (
                isPdf(doc.file_type) &&
                doc.status?.toLowerCase() === "completed"
            ) {
                setPdfLoading(true);
                const blob = await getDocumentFile(documentId);
                if (blob.type !== "application/pdf" || blob.size === 0) {
                    throw new Error("The server did not return a valid PDF file.");
                }
                const url = URL.createObjectURL(blob);
                pdfUrlRef.current = url;
                setPdfPreviewUrl(url);
            }
        } catch (err) {
            setError(err.message || "Unable to open source document.");
        } finally {
            setPdfLoading(false);
        }
    }

    async function handleSubmit(event) {
        event.preventDefault();

        const trimmedQuestion = question.trim();

        if (!trimmedQuestion) {
            setError("Please enter a question.");
            return;
        }

        setLoading(true);
        setError("");
        setResponse(null);
        setShowSources(false);

        try {
            const result = await askDocumentQuestion(
                trimmedQuestion,
                limit
            );

            setResponse(result);
        } catch (err) {
            setError(err.message || "Unable to get an answer.");
        } finally {
            setLoading(false);
        }
    }

    function handleNewQuestion() {
        setQuestion("");
        setResponse(null);
        setError("");
        setShowSources(false);
    }

    const textSources = response?.sources || [];
    const structuredSources = response?.structured_sources || [];
    const checkedDocNames = Array.from(
        new Set([
            ...structuredSources.map((s) => s.document_name),
            ...textSources.map((s) => s.document_name),
        ].filter(Boolean))
    );

    return (
        <div className="document-qa">
            <div className="qa-heading">
                <h1>Document Q&A</h1>
                <p>
                    Ask questions and get answers from your uploaded documents.
                </p>
            </div>

            <div className="qa-question-card">
                <form onSubmit={handleSubmit}>
                    <label htmlFor="question">
                        Enter your question
                    </label>

                    <textarea
                        id="question"
                        value={question}
                        onChange={(event) =>
                            setQuestion(event.target.value)
                        }
                        placeholder="Example: What is the invoice number and total amount?"
                        rows={4}
                        disabled={loading}
                    />

                    <div className="qa-form-footer">
                        <div className="qa-limit">
                            <label htmlFor="limit">
                                Search result limit:
                            </label>

                            <select
                                id="limit"
                                value={limit}
                                onChange={(event) =>
                                    setLimit(Number(event.target.value))
                                }
                                disabled={loading}
                            >
                                <option value={3}>3</option>
                                <option value={5}>5</option>
                                <option value={10}>10</option>
                                <option value={15}>15</option>
                                <option value={20}>20</option>
                            </select>
                        </div>

                        <button
                            type="submit"
                            className="qa-submit-button"
                            disabled={loading}
                        >
                            {loading
                                ? "Generating Answer..."
                                : "Ask Question →"}
                        </button>
                    </div>
                </form>
            </div>

            {error && (
                <div className="qa-error" role="alert">
                    {error}
                </div>
            )}

            {loading && (
                <div
                    className="qa-loading"
                    role="status"
                    aria-live="polite"
                >
                    <div className="qa-spinner"></div>
                    <p>
                        Searching your documents and generating an answer...
                    </p>
                </div>
            )}

            {response && !loading && (
                <div className="qa-result">
                    <div className="qa-answer-card">
                        <div className="qa-answer-heading">
                            <div>
                                <span className="qa-answer-icon">✧</span>
                                <h2>Generated Answer</h2>
                            </div>
                        </div>

                        <div className="qa-original-question">
                            <strong>Your question</strong>
                            <p>{response.question || question}</p>
                        </div>

                        <div className="qa-answer-text">
                            {response.answer?.trim()
                                ? response.answer
                                : "No answer could be generated from your uploaded documents. Try rephrasing your question."}
                        </div>
                    </div>

                    <div className="qa-sources-card">
                        <div className="qa-sources-heading">
                            <div>
                                <h2>Sources Checked</h2>
                                <p>
                                    {checkedDocNames.length > 0
                                        ? `${checkedDocNames.length} document${checkedDocNames.length === 1 ? "" : "s"}: ${checkedDocNames.join(", ")}`
                                        : "No matching sources were retrieved."}
                                </p>
                            </div>

                            {(textSources.length > 0 || structuredSources.length > 0) && (
                                <button
                                    type="button"
                                    className="qa-toggle-button"
                                    onClick={() => setShowSources((prev) => !prev)}
                                >
                                    {showSources ? "Hide Sources" : "Show Sources"}
                                </button>
                            )}
                        </div>

                        {showSources && (
                            <div className="qa-source-list">
                                {structuredSources.map((doc) => (
                                    <div
                                        className="qa-source-item"
                                        key={`struct-${doc.document_id}`}
                                    >
                                        <div className="qa-source-item-heading">
                                            <h3>{doc.document_name}</h3>
                                            <div className="qa-source-meta">
                                                <span>Structured • {formatDocumentType(doc.document_type)}</span>
                                                <button
                                                    type="button"
                                                    className="qa-open-source-button"
                                                    onClick={() => handleOpenCitation(doc.document_id, null)}
                                                >
                                                    Open Document →
                                                </button>
                                            </div>
                                        </div>
                                        {Object.entries(doc.fields || {}).map(
                                            ([fieldName, fieldData]) => (
                                                <p key={fieldName}>
                                                    <strong>{fieldName}:</strong>{" "}
                                                    {typeof fieldData?.value === "object"
                                                        ? JSON.stringify(fieldData.value)
                                                        : String(fieldData?.value ?? "")}
                                                    {fieldData?.page ? (
                                                        <button
                                                            type="button"
                                                            className="qa-page-link"
                                                            onClick={() =>
                                                                handleOpenCitation(
                                                                    doc.document_id,
                                                                    fieldData.page
                                                                )
                                                            }
                                                        >
                                                            p.{fieldData.page} →
                                                        </button>
                                                    ) : null}
                                                </p>
                                            )
                                        )}
                                    </div>
                                ))}

                                {textSources.map((source, idx) => (
                                    <div
                                        className="qa-source-item"
                                        key={`text-${source.document_id}-${source.page_number}-${source.chunk_index}-${idx}`}
                                    >
                                        <div className="qa-source-item-heading">
                                            <h3>{source.document_name}</h3>
                                            <div className="qa-source-meta">
                                                <span>
                                                    Text • Page {source.page_number ?? "N/A"}
                                                    {source.topic ? ` • ${source.topic}` : ""}
                                                </span>
                                                <button
                                                    type="button"
                                                    className="qa-open-source-button"
                                                    onClick={() =>
                                                        handleOpenCitation(
                                                            source.document_id,
                                                            source.page_number
                                                        )
                                                    }
                                                >
                                                    {source.page_number
                                                        ? `Open Page ${source.page_number} →`
                                                        : "Open Document →"}
                                                </button>
                                            </div>
                                        </div>
                                        <div className="qa-source-text">
                                            {source.text}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    <button
                        type="button"
                        className="qa-new-question-button"
                        onClick={handleNewQuestion}
                    >
                        + Ask Another Question
                    </button>
                </div>
            )}

            <DocumentPreviewModel
                document={previewDoc}
                pdfPreviewUrl={pdfPreviewUrl}
                pdfLoading={pdfLoading}
                pageNumber={previewPage}
                onClose={closeCitationPreview}
                isPdf={isPdf}
                getStatusClass={getStatusClass}
                formatDocumentType={formatDocumentType}
            />
        </div>
    );
}

export default DocumentQA;
