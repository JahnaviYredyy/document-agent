
function OCRSettings({ settings, onSettingsChange }) {
    const selectedEngine = settings.engine || "tesseract";

    function updateSetting(name, value) {
        onSettingsChange({
            ...settings,
            [name]: value,
        });
    }

    const engines = [
        {
            value: "tesseract",
            title: "Tesseract",
            description:
                "Lightweight OCR engine, suitable for standard scanned documents.",
        },
        {
            value: "rapidocr",
            title: "RapidOCR",
            description:
                "ONNX Runtime-based OCR engine, suitable for scanned documents and printed text.",
        },
    ];

    return (
        <section className="ocr-settings">
            <div className="ocr-settings-header">
                <div>
                    <h3>OCR Settings</h3>
                    <p>
                        Configure how text is extracted from your PDF documents.
                    </p>
                </div>

                <span className="ocr-settings-badge">
                    PDF Processing
                </span>
            </div>

            <div className="ocr-engine-section">
                <label className="ocr-section-label">
                    Select OCR Engine
                </label>

                <div className="ocr-engine-options">
                    {engines.map((engine) => (
                        <button
                            type="button"
                            key={engine.value}
                            className={`ocr-engine-card ${selectedEngine === engine.value
                                    ? "selected"
                                    : ""
                                }`}
                            onClick={() =>
                                updateSetting("engine", engine.value)
                            }
                            aria-pressed={
                                selectedEngine === engine.value
                            }
                        >
                            <span className="ocr-engine-radio">
                                {selectedEngine === engine.value && (
                                    <span />
                                )}
                            </span>

                            <span className="ocr-engine-details">
                                <strong>{engine.title}</strong>
                                <small>{engine.description}</small>
                            </span>
                        </button>
                    ))}
                </div>
            </div>

            <div className="ocr-settings-bottom">
                <div className="ocr-language-section">
                    <label
                        htmlFor="ocr-language"
                        className="ocr-section-label"
                    >
                        Recognition Language
                    </label>

                    <select
                        id="ocr-language"
                        value={settings.language || "eng"}
                        onChange={(event) =>
                            updateSetting(
                                "language",
                                event.target.value
                            )
                        }
                    >
                        <option value="eng">English</option>
                        <option value="hin">Hindi</option>
                        <option value="ch">Chinese</option>
                        <option value="japan">Japanese</option>
                        <option value="korean">Korean</option>
                    </select>

                    <small className="ocr-help-text">
                        Language availability depends on the selected
                        engine and its installed language models.
                    </small>
                </div>

                <div className="ocr-confidence-section">
                    <div>
                        <strong>Display OCR Confidence</strong>
                        <small>
                            Show the recognition confidence percentage
                            in document details.
                        </small>
                    </div>

                    <label className="ocr-switch">
                        <input
                            type="checkbox"
                            checked={settings.showConfidence ?? true}
                            onChange={(event) =>
                                updateSetting(
                                    "showConfidence",
                                    event.target.checked
                                )
                            }
                        />

                        <span className="ocr-switch-slider" />
                    </label>
                </div>
            </div>
        </section>
    );
}

export default OCRSettings;
