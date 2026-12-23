function DocumentTable({
    documents,
    onPreview,
    onReprocess,
    onDelete,
    getStatusClass,
    formatDocumentType,
}) {
    if (documents.length === 0) {
        return (
            <div className="library-empty">
                <h3>No documents found</h3>
                <p>Upload a document to get started.</p>
            </div>
        );
    }

    return (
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
                    {documents.map((doc) => {
                        const status = doc.status?.toLowerCase();
                        const isProcessing = status === "processing";
                        const isFailed = status === "failed";
                        const progress =
                            typeof doc.processing_progress === "number"
                                ? Math.max(0, Math.min(100, doc.processing_progress))
                                : null;

                        return (
                            <tr key={doc.id}>
                                <td>{doc.original_name}</td>

                                <td>
                                    {doc.file_type
                                        ?.replace(/^\./, "")
                                        .toUpperCase()}
                                </td>

                                <td>
                                    {formatDocumentType(doc.document_type)}
                                </td>

                                <td>
                                    {(doc.size_bytes / 1024).toFixed(1)} KB
                                </td>

                                <td>
                                    <div className="status-cell">
                                        <span
                                            className={`document-status ${getStatusClass(
                                                doc.status
                                            )}`}
                                        >
                                            {formatDocumentType(doc.status)}
                                        </span>

                                        {isProcessing && (
                                            <div className="processing-progress-wrap">
                                                <div className="processing-progress-bar">
                                                    <div
                                                        className="processing-progress-fill"
                                                        style={{
                                                            width: `${progress ?? 5}%`,
                                                        }}
                                                    />
                                                </div>
                                                <small className="processing-stage-text">
                                                    {doc.processing_message ||
                                                        "Processing..."}
                                                    {progress !== null
                                                        ? ` (${progress}%)`
                                                        : ""}
                                                </small>
                                            </div>
                                        )}

                                        {isFailed && doc.processing_message && (
                                            <small
                                                className="processing-error-text"
                                                title={doc.processing_message}
                                            >
                                                {doc.processing_message}
                                            </small>
                                        )}
                                    </div>
                                </td>

                                <td>
                                    {new Date(
                                        doc.imported_at
                                    ).toLocaleDateString()}
                                </td>

                                <td>
                                    <div className="document-actions">
                                        <button
                                            onClick={() => onPreview(doc.id)}
                                        >
                                            Preview
                                        </button>

                                        {onReprocess && (
                                            <button
                                                className="reprocess-action"
                                                onClick={() =>
                                                    onReprocess(doc.id)
                                                }
                                                disabled={isProcessing}
                                            >
                                                Reprocess
                                            </button>
                                        )}

                                        <button
                                            className="delete-action"
                                            onClick={() => onDelete(doc.id)}
                                            disabled={isProcessing}
                                        >
                                            Delete
                                        </button>
                                    </div>
                                </td>
                            </tr>
                        );
                    })}
                </tbody>
            </table>
        </div>
    );
}

export default DocumentTable;
