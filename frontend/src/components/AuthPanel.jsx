import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../utils/api";
import { useMutation } from "@tanstack/react-query";
import { LogOut, LogIn, UserPlus, User } from "lucide-react";

const initialAuthForm = {
  email: "",
  password: "",
  fullName: "",
};

export default function AuthPanel() {
  const { baseUrl, currentUser, login, handleLogout, setStatusMessage } = useAuth();
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState(initialAuthForm);

  const authMutation = useMutation({
    mutationFn: async ({ mode, form }) => {
      const endpoint = mode === "register" ? "/auth/register" : "/auth/login";
      const body = mode === "register" 
        ? { email: form.email, password: form.password, full_name: form.fullName }
        : { email: form.email, password: form.password };
      
      return apiRequest(baseUrl, endpoint, { method: "POST", body, timeoutMs: 20_000 });
    },
    onSuccess: (authResponse, { mode }) => {
      const nextSession = {
        token: authResponse.access_token,
        user: {
          user_id: authResponse.user_id,
          email: authResponse.email,
          full_name: authResponse.full_name,
        },
      };
      login(nextSession);
      setAuthForm(initialAuthForm);
      setStatusMessage(mode === "register" ? "Account created and signed in." : "Signed in successfully.");
    }
  });

  function handleAuthFieldChange(event) {
    const { name, value } = event.target;
    setAuthForm((current) => ({
      ...current,
      [name]: value,
    }));
  }

  function handleAuthSubmit(event) {
    event.preventDefault();
    setStatusMessage("");
    authMutation.mutate({ mode: authMode, form: authForm });
  }

  if (currentUser) {
    return (
      <div className="session-card">
        <div>
          <p className="mini-label" style={{ display: 'flex', alignItems: 'center', gap: '4px'}}><User size={12}/> Signed in as</p>
          <strong>{currentUser.full_name || currentUser.email}</strong>
          <p>{currentUser.email}</p>
        </div>
        <button className="ghost-button" type="button" onClick={() => handleLogout()}>
          <LogOut size={16} style={{ marginRight: '4px' }} /> Sign out
        </button>
      </div>
    );
  }

  return (
    <form className="auth-card" onSubmit={handleAuthSubmit}>
      <div className="auth-switch">
        <button type="button" className={authMode === "login" ? "active" : ""} onClick={() => { setAuthMode("login"); authMutation.reset(); }}>
          Login
        </button>
        <button type="button" className={authMode === "register" ? "active" : ""} onClick={() => { setAuthMode("register"); authMutation.reset(); }}>
          Register
        </button>
      </div>

      <label className="field">
        <span>Email</span>
        <input name="email" type="email" value={authForm.email} onChange={handleAuthFieldChange} required />
      </label>

      {authMode === "register" ? (
        <label className="field">
          <span>Full Name</span>
          <input name="fullName" value={authForm.fullName} onChange={handleAuthFieldChange} />
        </label>
      ) : null}

      <label className="field">
        <span>Password</span>
        <input name="password" type="password" minLength={8} value={authForm.password} onChange={handleAuthFieldChange} required />
      </label>

      {authMutation.error ? <p className="error-text">{authMutation.error.message}</p> : null}

      <button className="primary-button" disabled={authMutation.isPending} type="submit">
        {authMutation.isPending ? "Working..." : authMode === "register" ? <><UserPlus size={16} /> Create Account</> : <><LogIn size={16} /> Sign In</>}
      </button>
    </form>
  );
}
