
function DocumentStats({ documents }) {
    const completedCount = documents.filter((doc) =>
        ["completed", "success"].includes(
            doc.status?.toLowerCase()
        )
    ).length;

    const processingCount = documents.filter(
        (doc) => doc.status?.toLowerCase() === "processing"
    ).length;

    const failedCount = documents.filter(
        (doc) => doc.status?.toLowerCase() === "failed"
    ).length;

    return (
        <div className="library-stats">
            <div className="library-stat">
                <span>Total Documents</span>
                <strong>{documents.length}</strong>
            </div>

            <div className="library-stat">
                <span>Completed</span>
                <strong>{completedCount}</strong>
            </div>

            <div className="library-stat">
                <span>Processing</span>
                <strong>{processingCount}</strong>
            </div>

            <div className="library-stat">
                <span>Failed</span>
                <strong>{failedCount}</strong>
            </div>
        </div>
    );
}

export default DocumentStats;
