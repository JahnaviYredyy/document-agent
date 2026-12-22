
function formatDocumentType(type) {
    if (!type || type === "unknown") {
        return "Unknown";
    }

    return type
        .replaceAll("_", " ")
        .replace(/\b\w/g, (char) => char.toUpperCase());
}

function DocumentIntelligence({ document }) {
    const details = document.extracted_details || {};
    const extractedFields = details.fields || {};
    const missingFields = details.missing_expected_fields || [];

    const hasExtractedFields =
        Object.keys(extractedFields).length > 0;

    const hasMissingFields = missingFields.length > 0;

    return (
        <section className="intelligence-section">
            <h3>Document Intelligence</h3>

            <div className="intelligence-summary">
                <div className="intelligence-item">
                    <span>Document Type</span>
                    <strong>
                        {formatDocumentType(document.document_type)}
                    </strong>
                </div>
            </div>

            <div className="extracted-fields">
                <h4>Extracted Information</h4>

                {hasExtractedFields ? (
                    <div className="extracted-fields-list">
                        {Object.entries(extractedFields).map(
                            ([fieldName, fieldData]) => {
                                const value =
                                    fieldData &&
                                        typeof fieldData === "object" &&
                                        "value" in fieldData
                                        ? fieldData.value
                                        : fieldData;

                                const page = fieldData?.page;
                                const evidence = fieldData?.evidence;

                                return (
                                    <div
                                        className="extracted-field"
                                        key={fieldName}
                                    >
                                        <span className="extracted-field-name">
                                            {formatDocumentType(fieldName)}
                                        </span>

                                        <strong className="extracted-field-value">
                                            {value === null ||
                                                value === undefined ||
                                                value === ""
                                                ? "Not available"
                                                : typeof value === "object"
                                                    ? JSON.stringify(value)
                                                    : String(value)}
                                        </strong>

                                        {page && (
                                            <small>Page: {page}</small>
                                        )}

                                        {evidence && (
                                            <small>
                                                Evidence: {evidence}
                                            </small>
                                        )}
                                    </div>
                                );
                            }
                        )}
                    </div>
                ) : (
                    <p className="intelligence-message">
                        No structured information was extracted for this document.
                    </p>
                )}
            </div>

            <div className="missing-fields">
                <h4>Missing Expected Fields</h4>

                {hasMissingFields ? (
                    <ul>
                        {missingFields.map((field) => (
                            <li key={field}>
                                {formatDocumentType(field)}
                            </li>
                        ))}
                    </ul>
                ) : (
                    <p className="intelligence-message">
                        No missing expected fields.
                    </p>
                )}
            </div>
        </section>
    );
}

export default DocumentIntelligence;
