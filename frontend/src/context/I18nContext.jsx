import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { strings } from "../i18n/strings";

const Ctx = createContext(null);

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(() => localStorage.getItem("ca_lang") || "en");
  const setLang = useCallback((l) => { localStorage.setItem("ca_lang", l); setLangState(l); }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  const t = useCallback((key) => strings[lang][key] ?? strings.en[key] ?? key, [lang]);
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
