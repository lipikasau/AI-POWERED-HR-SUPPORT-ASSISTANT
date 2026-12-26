import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authAPI, systemAPI } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem("hr_assistant_user");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem("hr_assistant_token"));
  const [loading, setLoading] = useState(true);
  const [aiStatus, setAiStatus] = useState(null);

  const fetchHealth = useCallback(async () => {
    try {
      const { data } = await systemAPI.health();
      setAiStatus(data.ai_provider || null);
    } catch {
      setAiStatus(null);
    }
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("hr_assistant_token");
    localStorage.removeItem("hr_assistant_user");
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const onExpired = () => logout();
    window.addEventListener("hr-auth-expired", onExpired);
    return () => window.removeEventListener("hr-auth-expired", onExpired);
  }, [logout]);

  useEffect(() => {
    let active = true;
    async function init() {
      await fetchHealth();
      const storedToken = localStorage.getItem("hr_assistant_token");
      if (!storedToken) {
        if (active) setLoading(false);
        return;
      }
      try {
        const { data } = await authAPI.profile();
        if (active) {
          setUser(data.user);
          localStorage.setItem("hr_assistant_user", JSON.stringify(data.user));
        }
      } catch {
        if (active) logout();
      } finally {
        if (active) setLoading(false);
      }
    }
    init();
    return () => {
      active = false;
    };
  }, [fetchHealth, logout]);

  const login = async (email, password) => {
    const { data } = await authAPI.login({ email, password });
    localStorage.setItem("hr_assistant_token", data.token);
    localStorage.setItem("hr_assistant_user", JSON.stringify(data.user));
    setToken(data.token);
    setUser(data.user);
    return data.user;
  };

  const register = async (payload) => {
    const { data } = await authAPI.register(payload);
    localStorage.setItem("hr_assistant_token", data.token);
    localStorage.setItem("hr_assistant_user", JSON.stringify(data.user));
    setToken(data.token);
    setUser(data.user);
    return data.user;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(user && token),
        isAdmin: user?.role === "admin",
        aiStatus,
        refreshAiStatus: fetchHealth,
        setAiStatus,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
