import { useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import AuthPanel from "./components/AuthPanel";
import PolicyIndex from "./components/PolicyIndex";
import PolicyQA from "./components/PolicyQA";
import ClaimAudit from "./components/ClaimAudit";
import { FileQuestion, ReceiptText } from "lucide-react";

function DashboardLayout() {
  const { currentUser, statusMessage } = useAuth();
  const [activeTab, setActiveTab] = useState("qa");

  return (
    <div className="shell">
      <div className="backdrop backdrop-one" />
      <div className="backdrop backdrop-two" />

      <header className="hero hero-shell">
        <div className="hero-copy hero-title-panel">
          <h1 className="hero-title">Claims Audit Engine</h1>
        </div>
        <div className="hero-panel hero-auth-panel">
          <AuthPanel />
        </div>
      </header>

      {statusMessage ? <div className="status-banner">{statusMessage}</div> : null}
      {!currentUser ? (
        <div className="status-banner">Sign in or create an account to access the claims audit dashboard.</div>
      ) : null}

      {currentUser ? (
        <main className="dashboard">
          <PolicyIndex />

          <div className="panel-span">
            <hr className="dashboard-divider" />

            <div className="dashboard-tab-switcher">
              <button
                type="button"
                className={`dashboard-tab-button ${activeTab === "qa" ? "primary-button" : "ghost-button"}`}
                onClick={() => setActiveTab("qa")}
              >
                <FileQuestion size={20} className="dashboard-tab-icon" />
                <strong>Policy Q&A Emulator</strong>
              </button>

              <button
                type="button"
                className={`dashboard-tab-button ${activeTab === "audit" ? "primary-button" : "ghost-button"}`}
                onClick={() => setActiveTab("audit")}
              >
                <ReceiptText size={20} className="dashboard-tab-icon" />
                <strong>Autonomous Claim Audit</strong>
              </button>
            </div>

            <div className="dashboard-tab-panel">
              {activeTab === "qa" ? <PolicyQA /> : null}
              {activeTab === "audit" ? <ClaimAudit /> : null}
            </div>
          </div>
        </main>
      ) : null}
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <DashboardLayout />
    </AuthProvider>
  );
}
