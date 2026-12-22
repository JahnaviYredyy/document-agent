
function DocumentTable({
    documents,
    onPreview,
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
                    {documents.map((doc) => (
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
                                        onClick={() => onPreview(doc.id)}
                                    >
                                        Preview
                                    </button>

                                    <button
                                        className="delete-action"
                                        onClick={() => onDelete(doc.id)}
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
    );
}

export default DocumentTable;