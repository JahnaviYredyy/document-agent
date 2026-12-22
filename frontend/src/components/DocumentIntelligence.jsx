
function formatDocumentType(type) {
    if (!type || type === "unknown") {
        return "Unknown";
    }

    return type
        .replaceAll("_", " ")
        .replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatValue(value) {
    if (value === null || value === undefined || value === "") {
        return "Not available";
    }

    if (typeof value === "boolean") {
        return value ? "Yes" : "No";
    }

    if (Array.isArray(value)) {
        return value.length > 0
            ? value.map((item) =>
                typeof item === "object"
                    ? JSON.stringify(item)
                    : String(item)
            ).join(", ")
            : "Not available";
    }

    if (typeof value === "object") {
        return Object.entries(value)
            .map(([key, item]) =>
                `${formatDocumentType(key)}: ${formatValue(item)}`
            )
            .join(" | ");
    }

    return String(value);
}

function DocumentIntelligence({ document }) {
    const details = document?.extracted_details || {};

    const extractedFields = details.fields || {};

    const missingFields = Array.isArray(details.missing_expected_fields)
        ? details.missing_expected_fields
        : [];

    const fieldEntries = Object.entries(extractedFields);

    const hasExtractedFields = fieldEntries.length > 0;

    const verifiedCount = fieldEntries.filter(
        ([, fieldData]) =>
            typeof fieldData?.evidence === "string" &&
            fieldData.evidence.trim().length > 0
    ).length;

    const unverifiedCount = fieldEntries.length - verifiedCount;

    const hasMissingFields = missingFields.length > 0;

    return (
        <section className="intelligence-section">
            <h3>Document Intelligence</h3>

            {/* Document summary */}
            <div className="intelligence-summary">
                <div className="intelligence-item">
                    <span>Document Type</span>
                    <strong>
                        {formatDocumentType(document?.document_type)}
                    </strong>
                </div>

                <div className="intelligence-item">
                    <span>Extracted Fields</span>
                    <strong>{fieldEntries.length}</strong>
                </div>

                <div className="intelligence-item">
                    <span>Verified Fields</span>
                    <strong>{verifiedCount}</strong>
                </div>

                <div className="intelligence-item">
                    <span>Unverified Fields</span>
                    <strong>{unverifiedCount}</strong>
                </div>
            </div>

            {/* Extracted information */}
            <div className="extracted-fields">
                <h4>Extracted Information</h4>

                {hasExtractedFields ? (
                    <div className="extracted-fields-list">
                        {fieldEntries.map(([fieldName, fieldData]) => {
                            const isStructuredField =
                                fieldData !== null &&
                                typeof fieldData === "object" &&
                                !Array.isArray(fieldData) &&
                                Object.prototype.hasOwnProperty.call(
                                    fieldData,
                                    "value"
                                );

                            const value = isStructuredField
                                ? fieldData.value
                                : fieldData;

                            const page = isStructuredField
                                ? fieldData.page
                                : null;

                            const evidence = isStructuredField
                                ? fieldData.evidence
                                : null;

                            const isVerified =
                                typeof evidence === "string" &&
                                evidence.trim().length > 0;

                            return (
                                <div
                                    className="extracted-field"
                                    key={fieldName}
                                >
                                    <div className="extracted-field-header">
                                        <span className="extracted-field-name">
                                            {formatDocumentType(fieldName)}
                                        </span>

                                        <span
                                            className={
                                                isVerified
                                                    ? "evidence-status verified"
                                                    : "evidence-status unverified"
                                            }
                                        >
                                            {isVerified
                                                ? "Verified"
                                                : "Unverified"}
                                        </span>
                                    </div>

                                    <strong className="extracted-field-value">
                                        {formatValue(value)}
                                    </strong>

                                    {page && (
                                        <small className="extracted-field-page">
                                            Page: {page}
                                        </small>
                                    )}

                                    {isVerified ? (
                                        <small className="extracted-field-evidence">
                                            Evidence: {evidence}
                                        </small>
                                    ) : (
                                        <small className="extracted-field-warning">
                                            Supporting evidence could not be
                                            verified against the extracted
                                            document text.
                                        </small>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                ) : (
                    <p className="intelligence-message">
                        No structured information was extracted for this
                        document.
                    </p>
                )}
            </div>

            {/* Missing expected fields */}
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
