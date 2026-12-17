
import { useState, useEffect } from "react";
import "./App.css";

import Auth from "./pages/Auth";
import DocumentLibrary from "./pages/DocumentLibrary";
import DocumentQA from "./pages/DocumentQA";

import {
  getAccessToken,
  logoutUser,
  getDocuments,
} from "./services/api";

// Dashboard component
function Dashboard({ userEmail, onLogout }) {
  const [activePage, setActivePage] = useState("Dashboard");

  const [documents, setDocuments] = useState([]);
  const [loadingDocuments, setLoadingDocuments] = useState(false);
  const [dashboardError, setDashboardError] = useState("");

  const menuItems = [
    { name: "Dashboard", icon: "⌂" },
    { name: "My Documents", icon: "▤" },
    { name: "Document Q&A", icon: "✧" },
  ];

  // Fetch documents when Dashboard is opened.
  useEffect(() => {
    if (activePage !== "Dashboard") return;

    async function loadDashboardDocuments() {
      setLoadingDocuments(true);
      setDashboardError("");

      try {
        const data = await getDocuments();
        setDocuments(Array.isArray(data) ? data : []);
      } catch (error) {
        setDashboardError(error.message);
      } finally {
        setLoadingDocuments(false);
      }
    }

    loadDashboardDocuments();
  }, [activePage]);

  // Calculate document statistics.
  const totalDocuments = documents.length;

  const completedDocuments = documents.filter(
    (doc) =>
      ["completed", "success"].includes(doc.status?.toLowerCase())
  ).length;

  const processingDocuments = documents.filter(
    (doc) => doc.status?.toLowerCase() === "processing"
  ).length;

  const failedDocuments = documents.filter(
    (doc) => doc.status?.toLowerCase() === "failed"
  ).length;

  // Get the five most recently uploaded documents.
  const recentDocuments = [...documents]
    .sort(
      (a, b) =>
        new Date(b.imported_at).getTime() -
        new Date(a.imported_at).getTime()
    )
    .slice(0, 5);

  return (
    <div className="app-container">

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="logo">
          <span className="logo-icon">D</span>
          <h2>DocuMind</h2>
        </div>

        <p className="menu-heading">WORKSPACE</p>

        <nav>
          {menuItems.map((item) => (
            <button
              key={item.name}
              className={`menu-item ${activePage === item.name ? "active" : ""
                }`}
              onClick={() => setActivePage(item.name)}
            >
              <span>{item.icon}</span>
              {item.name}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <p>Document Manager</p>
          <small>Powered by FastAPI</small>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-content">

        {/* Top Navigation */}
        <header className="topbar">
          <div>
            <h3>{activePage}</h3>
            <p>Manage and explore your documents</p>
          </div>

          <div className="profile">
            <span className="profile-avatar">
              {userEmail?.charAt(0).toUpperCase() || "U"}
            </span>

            <span>{userEmail}</span>

            <button
              className="secondary-button"
              onClick={onLogout}
            >
              Logout
            </button>
          </div>
        </header>

        {/* Page Content */}
        <section className="page-content">

          {/* Dashboard Page */}
          {activePage === "Dashboard" && (
            <>
              <div className="welcome-section">
                <div>
                  <h1>Your documents, one place.</h1>
                  <p>
                    Upload, organize and ask questions
                    across your documents.
                  </p>
                </div>

                <button
                  className="primary-button"
                  onClick={() => setActivePage("My Documents")}
                >
                  + Upload Document
                </button>
              </div>

              {/* Dashboard Error */}
              {dashboardError && (
                <div className="dashboard-error">
                  Unable to load dashboard data: {dashboardError}
                </div>
              )}

              {/* Statistics */}
              <div className="stats-grid">

                <div className="stat-card">
                  <p>Total Documents</p>
                  <h2>
                    {loadingDocuments ? "..." : totalDocuments}
                  </h2>
                </div>

                <div className="stat-card">
                  <p>Completed</p>
                  <h2 className="success-text">
                    {loadingDocuments ? "..." : completedDocuments}
                  </h2>
                </div>

                <div className="stat-card">
                  <p>Processing</p>
                  <h2 className="processing-text">
                    {loadingDocuments ? "..." : processingDocuments}
                  </h2>
                </div>

                <div className="stat-card">
                  <p>Failed</p>
                  <h2 className="error-text">
                    {loadingDocuments ? "..." : failedDocuments}
                  </h2>
                </div>

              </div>

              {/* Recent Documents */}
              <div className="content-card">

                <div className="card-header">
                  <div>
                    <h2>Recent Documents</h2>
                    <p>
                      Your five most recently uploaded documents.
                    </p>
                  </div>

                  <button
                    className="secondary-button"
                    onClick={() => setActivePage("My Documents")}
                  >
                    View All
                  </button>
                </div>

                {loadingDocuments ? (
                  <div className="empty-state">
                    <p>Loading recent documents...</p>
                  </div>
                ) : recentDocuments.length === 0 ? (
                  <div className="empty-state">
                    <div className="empty-icon">▤</div>
                    <h3>No documents yet</h3>
                    <p>
                      Upload your first document to get started.
                    </p>
                  </div>
                ) : (
                  <div className="recent-documents-list">
                    {recentDocuments.map((doc) => (
                      <div
                        className="recent-document-item"
                        key={doc.id}
                      >
                        <div>
                          <h3>{doc.original_name}</h3>
                          <p>
                            {doc.file_type.toUpperCase()} ·{" "}
                            {(doc.size_bytes / 1024).toFixed(1)} KB
                          </p>
                        </div>

                        <span
                          className={`recent-status ${doc.status?.toLowerCase() || ""
                            }`}
                        >
                          {doc.status}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

              </div>

              {/* Document Q&A */}
              <div className="content-card qa-card">
                <div>
                  <h2>Ask Your Documents</h2>
                  <p>
                    Get answers from the information
                    stored in your documents.
                  </p>
                </div>

                <button
                  className="primary-button"
                  onClick={() => setActivePage("Document Q&A")}
                >
                  Start Asking →
                </button>
              </div>
            </>
          )}

          {/* My Documents Page */}
          {activePage === "My Documents" && (
            <DocumentLibrary />
          )}

          {/* Document Q&A Page */}
          {activePage === "Document Q&A" && (
            <DocumentQA />
          )}

        </section>
      </main>
    </div>
  );
}


// Main Application Component
function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(
    Boolean(getAccessToken())
  );

  const [userEmail, setUserEmail] = useState(
    localStorage.getItem("user_email") || ""
  );

  function handleLogin(data) {
    setUserEmail(data.email);
    setIsAuthenticated(true);
  }

  function handleLogout() {
    logoutUser();
    setUserEmail("");
    setIsAuthenticated(false);
  }

  if (!isAuthenticated) {
    return <Auth onLogin={handleLogin} />;
  }

  return (
    <Dashboard
      userEmail={userEmail}
      onLogout={handleLogout}
    />
  );
}

export default App;
