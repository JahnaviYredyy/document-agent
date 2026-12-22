
function OCRExtractedSection({ preview }) {
    return (
        <section className="ocr-extracted-section">
            <h3>OCR Extracted Information</h3>

            {typeof preview === "string" && preview.trim() !== "" ? (
                <pre>{preview}</pre>
            ) : (
                <p className="intelligence-message">
                    OCR was performed, but no extracted text is available in the preview.
                </p>
            )}
        </section>
    );
}

export default OCRExtractedSection;
