import { createContext, useContext, useState } from "react";
import { apiRequest, DEFAULT_BASE_URL } from "../utils/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [baseUrl, setBaseUrl] = useState(DEFAULT_BASE_URL);
  const [session, setSession] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);
  const [statusMessage, setStatusMessage] = useState("");

  function clearAuthState() {
    setSession(null);
    setCurrentUser(null);
  }

  async function handleLogout(showMessage = true) {
    const token = session?.token;
    clearAuthState();

    if (token) {
      try {
        await apiRequest(baseUrl, "/auth/logout", {
          method: "POST",
          token,
          timeoutMs: 10_000,
        });
      } catch {
        // Best-effort token revocation. Local auth state is still cleared.
      }
    }

    if (showMessage) setStatusMessage("Signed out.");
  }

  const login = (newSession) => {
    setSession(newSession);
    setCurrentUser(newSession.user);
  };

  const value = {
    baseUrl, setBaseUrl,
    session, currentUser,
    statusMessage, setStatusMessage,
    login, handleLogout
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
