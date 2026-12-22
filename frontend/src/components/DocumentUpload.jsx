
function DocumentUpload({ uploading, onUpload }) {
    return (
        <label className="upload-button">
            {uploading ? "Uploading..." : "+ Upload Documents"}

            <input
                type="file"
                multiple
                accept=".pdf,.txt,.md,.csv"
                onChange={onUpload}
                disabled={uploading}
                hidden
            />
        </label>
    );
}

export default DocumentUpload;
