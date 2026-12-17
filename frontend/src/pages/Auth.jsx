
import { useState } from "react";
import { loginUser, registerUser } from "../services/api";
import "./Auth.css";

function Auth({ onLogin }) {
    const [isLogin, setIsLogin] = useState(true);
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    async function handleSubmit(event) {
        event.preventDefault();

        setError("");

        if (!email.trim() || !password) {
            setError("Please enter your email and password.");
            return;
        }

        if (!isLogin && password !== confirmPassword) {
            setError("Passwords do not match.");
            return;
        }

        setLoading(true);

        try {
            if (isLogin) {
                const data = await loginUser(email, password);
                onLogin(data);
            } else {
                await registerUser(email, password);

                setIsLogin(true);
                setPassword("");
                setConfirmPassword("");
                setError("");
                alert("Registration successful. Please log in.");
            }
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="auth-page">
            <div className="auth-card">
                <div className="auth-logo">
                    <span className="auth-logo-icon">D</span>
                    <h2>DocuMind</h2>
                </div>

                <h1>{isLogin ? "Welcome back" : "Create your account"}</h1>

                <p className="auth-subtitle">
                    {isLogin
                        ? "Log in to access your documents."
                        : "Register to start managing your documents."}
                </p>

                <form onSubmit={handleSubmit}>
                    <label>Email address</label>

                    <input
                        type="email"
                        placeholder="Enter your email"
                        value={email}
                        onChange={(event) => setEmail(event.target.value)}
                        required
                    />

                    <label>Password</label>

                    <input
                        type="password"
                        placeholder="Enter your password"
                        value={password}
                        onChange={(event) => setPassword(event.target.value)}
                        required
                    />

                    {!isLogin && (
                        <>
                            <label>Confirm password</label>

                            <input
                                type="password"
                                placeholder="Confirm your password"
                                value={confirmPassword}
                                onChange={(event) =>
                                    setConfirmPassword(event.target.value)
                                }
                                required
                            />
                        </>
                    )}

                    {error && <div className="auth-error">{error}</div>}

                    <button
                        type="submit"
                        className="auth-submit"
                        disabled={loading}
                    >
                        {loading
                            ? "Please wait..."
                            : isLogin
                                ? "Log In"
                                : "Create Account"}
                    </button>
                </form>

                <div className="auth-switch">
                    {isLogin
                        ? "Don't have an account?"
                        : "Already have an account?"}

                    <button
                        type="button"
                        onClick={() => {
                            setIsLogin(!isLogin);
                            setError("");
                            setPassword("");
                            setConfirmPassword("");
                        }}
                    >
                        {isLogin ? "Register" : "Log In"}
                    </button>
                </div>
            </div>
        </div>
    );
}

export default Auth;
