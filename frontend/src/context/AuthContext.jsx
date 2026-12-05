import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getToken, setToken } from "../services/api";
import { useI18n } from "./I18nContext";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const { setLang } = useI18n();
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const expire = () => setUser(null);
    window.addEventListener("ca-auth-expired", expire);
    if (!getToken()) { setReady(true); return () => window.removeEventListener("ca-auth-expired", expire); }
    api.me().then((u) => { setUser(u); }).catch(() => setToken(null)).finally(() => setReady(true));
    return () => window.removeEventListener("ca-auth-expired", expire);
  }, []);

  const login = useCallback((tokenResponse) => {
    setToken(tokenResponse.access_token);
    setUser(tokenResponse.user);
    if (tokenResponse.user.role === "citizen") setLang(tokenResponse.user.preferred_language);
  }, [setLang]);

  const logout = useCallback(() => { setToken(null); setUser(null); }, []);
  return <Ctx.Provider value={{ user, ready, login, logout }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
