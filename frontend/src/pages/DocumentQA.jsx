
import { useState } from "react";
import { askDocumentQuestion } from "../services/api";
import "./DocumentQA.css";

function DocumentQA() {
    const [question, setQuestion] = useState("");
    const [limit, setLimit] = useState(5);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [response, setResponse] = useState(null);

    async function handleSubmit(event) {
        event.preventDefault();

        if (!question.trim()) {
            setError("Please enter a question.");
            return;
        }

        setLoading(true);
        setError("");
        setResponse(null);

        try {
            const result = await askDocumentQuestion(question.trim(), limit);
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
    }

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
                        onChange={(event) => setQuestion(event.target.value)}
                        placeholder="Example: What are the main topics discussed in my documents?"
                        rows={4}
                        disabled={loading}
                    />

                    <div className="qa-form-footer">

                        <div className="qa-limit">
                            <label htmlFor="limit">
                                Number of sources:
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
                            {loading ? "Generating Answer..." : "Ask Question →"}
                        </button>

                    </div>
                </form>
            </div>

            {error && (
                <div className="qa-error">
                    {error}
                </div>
            )}

            {loading && (
                <div className="qa-loading">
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
                            <p>{response.question}</p>
                        </div>

                        <div className="qa-answer-text">
                            {response.answer}
                        </div>

                    </div>

                    <button
                        className="qa-new-question-button"
                        onClick={handleNewQuestion}
                    >
                        + Ask Another Question
                    </button>

                </div>
            )}

        </div>
    );
}

export default DocumentQA;
