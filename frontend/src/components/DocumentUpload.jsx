function DocumentUpload({
    uploading,
    inspecting = false,
    uploadProgress = null,
    onUpload,
}) {
    const busy = uploading || inspecting;

    let label = "+ Upload Documents";
    if (inspecting) {
        label = "Checking files...";
    } else if (uploading) {
        label =
            uploadProgress !== null
                ? `Uploading... ${uploadProgress}%`
                : "Uploading...";
    }

    return (
        <label className={`upload-button ${busy ? "disabled" : ""}`}>
            {label}

            <input
                type="file"
                multiple
                accept=".pdf,.txt,.md,.csv"
                onChange={onUpload}
                disabled={busy}
                hidden
            />
        </label>
    );
}

export default DocumentUpload;
